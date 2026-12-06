# syl — Bilingual Language Engine

> Python 3.11+ · MIT License · Offline · Open Source

An experimental bilingual programming language runtime that executes
programs written in Turkish and English keywords.

## Quick Start

```sh
git clone https://github.com/mustafa-soylu-full-stack-developer/syl
cd syl
python -m pip install -r requirements.txt
python syl_motor.py ornekler/merhaba.syl        # Terminal program
python syl_motor.py ornek_site/anasayfa.syl     # Local web server
```

## Run Tests

```sh
python -m unittest discover -s tests -v
```

CI runs on Python 3.11, 3.12, and 3.13.

## Language Overview

SYL supports Turkish and English keywords simultaneously:

```syl
# merhaba.syl
TANIMLA isim <- "Mustafa";     # or: LET isim <- "Mustafa";
YAZDIR("Merhaba,", isim);      # or: PRINT("Hello,", isim);

DONGU i ICIN range(1, 4) BASLA # or: FOR i IN range(1, 4) BEGIN
    YAZDIR(i);
BITIR                           # or: END
```

For the complete syntax specification see [`docs/GRAMER.md`](docs/GRAMER.md).

## Runtime Limits

| Limit | Value |
|-------|-------|
| Source file | 64 KB |
| Output | 64 KB |
| Loop iterations | 10,000 |
| Call stack depth | 100 |

## Ecosystem

| Component | Description |
|-----------|-------------|
| **syl** | Language engine, parser, .bezeme translator, local HTTP server |
| **sylambar** | Zlib-compressed JSON datastore with atomic writes |
| **sylsir** | AES-256-GCM encryption adapter |
| **syldamga** | QR/PNG visual identity, dHash similarity search |

## Security

- `eval` and `exec` are not used. The engine interprets a controlled AST.
- Module access is whitelist-restricted.
- Threat model: [`docs/SYLSIR_TEHDIT_MODELI.md`](docs/SYLSIR_TEHDIT_MODELI.md)
- The local HTTP server is for development only.

## Documentation

| Document | Description |
|----------|-------------|
| [`docs/GRAMER.md`](docs/GRAMER.md) | EBNF grammar spec |
| [`docs/mimari.md`](docs/mimari.md) | Architecture and flow diagrams |
| [`docs/PROJE_DURUMU.md`](docs/PROJE_DURUMU.md) | Capability map, honest limits |
| [`docs/KURULUM.md`](docs/KURULUM.md) | Installation guide |
| [`docs/SYLSIR_TEHDIT_MODELI.md`](docs/SYLSIR_TEHDIT_MODELI.md) | Security threat model |
| [`CHANGELOG.md`](CHANGELOG.md) | Verified change history |

## Live Site

**[mustafa-soylu-full-stack-developer.github.io/syl](https://mustafa-soylu-full-stack-developer.github.io/syl/)**

## Developer

**Mustafa SOYLU**

[![GitHub](https://img.shields.io/badge/GitHub-mustafa-soylu-full-stack-developer-black?style=flat&logo=github)](https://github.com/mustafa-soylu-full-stack-developer)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Mustafa%20SOYLU-0077B5?style=flat&logo=linkedin)](https://www.linkedin.com/in/mustafa-soylu-full-stack-developer/)
[![X](https://img.shields.io/badge/X-mustafasoylu-000?style=flat&logo=x)](https://x.com/mustafasoylu)

## Contribute

[Submit a contribution proposal](https://github.com/mustafa-soylu-full-stack-developer/syl/issues/new?labels=contribution&title=%5BCONTRIBUTION%5D+&assignees=mustafa-soylu-full-stack-developer)

All proposals are reviewed by Mustafa SOYLU before any changes go live.

---

> Technology should serve people, not exploit them. Free forever. MIT License.