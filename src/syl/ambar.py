"""Portable, standard-library-only SYLAMBAR document store."""

from __future__ import annotations

import json
import os
import copy
import threading
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


AMBAR_SIGNATURE = b"SYLAMBAR01\n"
MAX_AMBAR_COMPRESSED = 32 * 1024 * 1024
MAX_AMBAR_UNCOMPRESSED = 128 * 1024 * 1024
_LOCKS_GUARD = threading.Lock()
_FILE_LOCKS: dict[str, threading.Lock] = {}


class AmbarError(Exception):
    """Raised when an ambar file or requested operation is invalid."""


def sanitize_html(value: Any, *, depth: int = 0) -> Any:
    """Recursively escape strings before values enter or leave the HTTP API."""
    import html

    if depth > 32:
        raise AmbarError("JSON nesting exceeds 32 levels")
    if isinstance(value, str):
        return html.escape(html.unescape(value), quote=True)
    if isinstance(value, list):
        return [sanitize_html(item, depth=depth + 1) for item in value]
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise AmbarError("JSON object keys must be strings")
        return {
            html.escape(key, quote=True): sanitize_html(item, depth=depth + 1)
            for key, item in value.items()
        }
    if value is None or isinstance(value, (bool, int, float)):
        return value
    raise AmbarError(f"Unsupported JSON value: {type(value).__name__}")


class SylAmbarMotoru:
    """A single-file JSON document store with atomic saves and thread locks."""

    def __init__(
        self,
        file_name: str | os.PathLike[str],
        root: str | os.PathLike[str] | None = None,
        *,
        encrypt_hook: Callable[[bytes], bytes] | None = None,
        decrypt_hook: Callable[[bytes], bytes] | None = None,
    ):
        base = Path(root or Path.cwd()).resolve()
        supplied_name = os.fspath(file_name)
        safe_name = os.path.basename(supplied_name)
        if not safe_name or safe_name in {".", ".."} or "\\" in safe_name:
            raise AmbarError("Invalid ambar filename")
        if Path(safe_name).suffix.lower() != ".ambar":
            raise AmbarError("Database filename must use the .ambar extension")
        self.path = (base / safe_name).resolve()
        try:
            self.path.relative_to(base)
        except ValueError as error:
            raise AmbarError("Database path must remain inside the project directory") from error
        self._temporary_path = self.path.with_name(self.path.name + ".tmp")
        self.encrypt_hook = encrypt_hook
        self.decrypt_hook = decrypt_hook
        if (encrypt_hook is None) != (decrypt_hook is None):
            raise AmbarError("Encryption requires both encrypt and decrypt hooks")
        with _LOCKS_GUARD:
            self.lock = _FILE_LOCKS.setdefault(str(self.path), threading.Lock())
        self._tables: dict[str, list[dict[str, Any]]] = {}
        with self.lock:
            if self.path.exists():
                self._load_unlocked()
            else:
                self._save_unlocked()

    def set_encryption_hooks(
        self,
        encrypt_hook: Callable[[bytes], bytes],
        decrypt_hook: Callable[[bytes], bytes],
    ) -> None:
        if not callable(encrypt_hook) or not callable(decrypt_hook):
            raise TypeError("SYLSIR encryption hooks must be callable")
        with self.lock:
            previous_encrypt = self.encrypt_hook
            previous_decrypt = self.decrypt_hook
            self.encrypt_hook = encrypt_hook
            self.decrypt_hook = decrypt_hook
            try:
                self._save_unlocked()
            except AmbarError:
                self.encrypt_hook = previous_encrypt
                self.decrypt_hook = previous_decrypt
                raise

    def insert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        table_name = self._validate_table(table)
        if not isinstance(record, dict):
            raise AmbarError("Inserted record must be a JSON object")
        saved = dict(record)
        saved["_id"] = uuid.uuid4().hex
        saved["_zaman"] = datetime.now(timezone.utc).isoformat()
        with self.lock:
            previous = self._tables
            self._tables = copy.deepcopy(previous)
            self._tables.setdefault(table_name, []).append(saved)
            try:
                self._save_unlocked()
            except AmbarError:
                self._tables = previous
                raise
            return dict(saved)

    def find(
        self, table: str, filters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        table_name = self._validate_table(table)
        criteria = filters or {}
        if not isinstance(criteria, dict):
            raise AmbarError("Find filter must be a JSON object")
        with self.lock:
            return [
                copy.deepcopy(record)
                for record in self._tables.get(table_name, [])
                if all(record.get(key) == value for key, value in criteria.items())
            ]

    def update(
        self, table: str, filters: dict[str, Any], changes: dict[str, Any]
    ) -> int:
        table_name = self._validate_table(table)
        if not isinstance(filters, dict) or not filters:
            raise AmbarError("Update requires a non-empty filter")
        if not isinstance(changes, dict) or not changes:
            raise AmbarError("Update changes must be a non-empty JSON object")
        if "_id" in changes or "_zaman" in changes:
            raise AmbarError("System fields _id and _zaman cannot be updated")
        updated = 0
        with self.lock:
            previous = self._tables
            candidate = copy.deepcopy(previous)
            for record in candidate.get(table_name, []):
                if all(record.get(key) == value for key, value in filters.items()):
                    record.update(changes)
                    updated += 1
            if updated:
                self._tables = candidate
                try:
                    self._save_unlocked()
                except AmbarError:
                    self._tables = previous
                    raise
        return updated

    def delete(self, table: str, filters: dict[str, Any]) -> int:
        table_name = self._validate_table(table)
        if not isinstance(filters, dict) or not filters:
            raise AmbarError("Delete requires a non-empty filter")
        with self.lock:
            previous = self._tables
            candidate = copy.deepcopy(previous)
            records = candidate.get(table_name, [])
            remaining = [
                record for record in records
                if not all(record.get(key) == value for key, value in filters.items())
            ]
            removed = len(records) - len(remaining)
            if removed:
                candidate[table_name] = remaining
                self._tables = candidate
                try:
                    self._save_unlocked()
                except AmbarError:
                    self._tables = previous
                    raise
            return removed

    def clear(self) -> int:
        with self.lock:
            previous = self._tables
            removed = sum(len(records) for records in previous.values())
            if not removed:
                return 0
            self._tables = {}
            try:
                self._save_unlocked()
            except AmbarError:
                self._tables = previous
                raise
            return removed

    @staticmethod
    def _validate_table(table: str) -> str:
        if not isinstance(table, str) or not table.strip() or len(table) > 128:
            raise AmbarError("Table name must contain 1–128 characters")
        return table

    def _load_unlocked(self) -> None:
        try:
            raw = self.path.read_bytes()
        except OSError as error:
            raise AmbarError(f"Cannot read {self.path.name}: {error}") from error
        if len(raw) > MAX_AMBAR_COMPRESSED + len(AMBAR_SIGNATURE):
            raise AmbarError("Ambar file exceeds the 32 MiB compressed limit")
        if not raw.startswith(AMBAR_SIGNATURE):
            raise AmbarError("Invalid SYLAMBAR signature")
        payload = raw[len(AMBAR_SIGNATURE):]
        if self.decrypt_hook is not None:
            payload = self.decrypt_hook(payload)
        try:
            decoder = zlib.decompressobj()
            json_bytes = decoder.decompress(payload, MAX_AMBAR_UNCOMPRESSED + 1)
            if len(json_bytes) > MAX_AMBAR_UNCOMPRESSED or decoder.unconsumed_tail:
                raise AmbarError("Ambar data exceeds the 128 MiB expanded limit")
            json_bytes += decoder.flush(MAX_AMBAR_UNCOMPRESSED + 1 - len(json_bytes))
            if not decoder.eof or decoder.unused_data:
                raise AmbarError("Invalid compressed ambar payload")
            data = json.loads(json_bytes.decode("utf-8"))
        except (zlib.error, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise AmbarError(f"Invalid ambar payload: {error}") from error
        if not isinstance(data, dict) or any(
            not isinstance(table, str)
            or not isinstance(records, list)
            or any(not isinstance(record, dict) for record in records)
            for table, records in data.items()
        ):
            raise AmbarError("Ambar payload has an invalid table structure")
        self._tables = data

    def _save_unlocked(self) -> None:
        try:
            json_bytes = json.dumps(
                self._tables,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
            if len(json_bytes) > MAX_AMBAR_UNCOMPRESSED:
                raise AmbarError("Ambar data exceeds the 128 MiB expanded limit")
            payload = zlib.compress(json_bytes)
            if self.encrypt_hook is not None:
                payload = self.encrypt_hook(payload)
            if len(payload) > MAX_AMBAR_COMPRESSED:
                raise AmbarError("Ambar data exceeds the 32 MiB compressed limit")
            with self._temporary_path.open("wb") as file:
                file.write(AMBAR_SIGNATURE)
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
            os.replace(self._temporary_path, self.path)
            self._fsync_directory()
        except (OSError, TypeError, ValueError, zlib.error) as error:
            try:
                self._temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise AmbarError(f"Cannot save ambar file: {error}") from error

    def _fsync_directory(self) -> None:
        if not hasattr(os, "O_DIRECTORY"):
            return
        descriptor = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
