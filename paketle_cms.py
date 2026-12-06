import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "ornek_site" / "syl-cms-demo.zip"
INCLUDED_FILES = (
    ".dockerignore",
    "LICENSE",
    "README.md",
    "CHANGELOG.md",
    "Dockerfile",
    "requirements.txt",
    "syl_motor.py",
)
INCLUDED_DIRECTORIES = (
    "src",
    "ornek_cms",
    "docs",
)
REQUIRED_PACKAGE_FILES = (
    "Dockerfile",
    ".dockerignore",
    "syl_motor.py",
    "src/syl/engine.py",
    "ornek_cms/anasayfa.syl",
    "ornek_cms/kurulum.sh",
    "ornek_cms/kurulum.ps1",
)


def package_sources() -> list[tuple[str, Path]]:
    sources: list[tuple[str, Path]] = []
    for relative in INCLUDED_FILES:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(relative)
        sources.append((relative, path))

    for directory_name in INCLUDED_DIRECTORIES:
        directory = ROOT / directory_name
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                sources.append((path.relative_to(ROOT).as_posix(), path))

    manifest = {
        "name": "SYL CMS demo package",
        "format": "syl-cms-demo",
        "version": "2.655",
        "required_files": list(REQUIRED_PACKAGE_FILES),
        "excluded": ["__pycache__", "syl-cms-demo.zip"],
    }
    manifest_name = "PAKET_BILGISI.json"
    manifest_path = ROOT / ".paket_bilgisi.tmp.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    sources.append((manifest_name, manifest_path))
    return sources


def build() -> Path:
    sources = package_sources()
    names = {name for name, _ in sources}
    missing = [name for name in REQUIRED_PACKAGE_FILES if name not in names]
    if missing:
        raise RuntimeError("Required package files missing: " + ", ".join(missing))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sources:
            archive.write(path, name)
    (ROOT / ".paket_bilgisi.tmp.json").unlink(missing_ok=True)
    return OUTPUT


if __name__ == "__main__":
    print(build())
