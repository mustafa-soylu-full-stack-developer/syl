#!/usr/bin/env python3
"""Compatibility launcher for the SYL source package."""

from pathlib import Path
import sys

SOURCE_ROOT = Path(__file__).resolve().parent / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from syl.ambar import AmbarError, SylAmbarMotoru
from syl.engine import (
    SYL_VERSION,
    Runtime,
    SylError,
    SylWebSunucusu,
    compile_bezeme,
    main,
)
from syl.security import SylGuvenlikKalkani
from syl.auth import SessionStore, hash_password, verify_password
from syl.sylsir import SylsirMotoru, SylsirError
from syl.syldamga import (
    generate_qr_png,
    SyldamgaError,
    transliterate_old_turkic,
    validate_web_link,
)

__version__ = SYL_VERSION
SylYorumlayici = Runtime

__all__ = [
    "SYL_VERSION",
    "Runtime",
    "SylYorumlayici",
    "SylAmbarMotoru",
    "AmbarError",
    "SylGuvenlikKalkani",
    "SylWebSunucusu",
    "SylError",
    "SessionStore",
    "hash_password",
    "verify_password",
    "SylsirMotoru",
    "SylsirError",
    "generate_qr_png",
    "SyldamgaError",
    "transliterate_old_turkic",
    "validate_web_link",
    "compile_bezeme",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())
