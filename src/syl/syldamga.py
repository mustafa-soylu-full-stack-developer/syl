"""SYLDAMGA QR-code and visual-seal utilities."""

from __future__ import annotations

from io import BytesIO
from urllib.parse import urlsplit

try:
    import qrcode
except ImportError as error:  # pragma: no cover - dependency setup is tested separately
    qrcode = None
    _IMPORT_ERROR = error
else:
    _IMPORT_ERROR = None


class SyldamgaError(Exception):
    pass


def validate_web_link(url: str) -> str:
    if not isinstance(url, str) or not url or len(url.encode("utf-8")) > 2048:
        raise SyldamgaError("Link must contain 1–2048 UTF-8 bytes")
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or any(character.isspace() for character in hostname)
            or any(ord(character) < 32 for character in url)
        ):
            raise SyldamgaError("Only valid http:// or https:// links can be encoded")
        hostname.encode("idna")
    except (UnicodeError, ValueError) as error:
        raise SyldamgaError("Link contains an invalid host or port") from error
    return url


def transliterate_old_turkic(text: str) -> str:
    """Return a modern visual transliteration, not a historically exact spelling."""
    mapping = {
        "a": "𐰀", "e": "𐰅", "ı": "𐰃", "i": "𐰃", "o": "𐰆",
        "ö": "𐰇", "u": "𐰆", "ü": "𐰇",
        "b": "𐰉", "c": "𐰲", "ç": "𐰲", "d": "𐰑", "f": "𐰯",
        "g": "𐰍", "ğ": "𐰍", "h": "𐰴", "j": "𐰖", "k": "𐰚",
        "l": "𐰞", "m": "𐰢", "n": "𐰣", "p": "𐰯", "r": "𐰺",
        "s": "𐰽", "ş": "𐰿", "t": "𐱃", "v": "𐰉", "y": "𐰖",
        "z": "𐰔",
    }
    return "".join(mapping.get(character.lower(), character) for character in text)


def generate_qr_png(text: str, *, box_size: int = 10, border: int = 4) -> bytes:
    if qrcode is None:
        raise SyldamgaError("SYLDAMGA requires the qrcode package")
    if not isinstance(text, str) or not text:
        raise SyldamgaError("QR text must be a non-empty string")
    if len(text.encode("utf-8")) > 2953:
        raise SyldamgaError("QR text exceeds the supported byte limit")
    if not 1 <= box_size <= 20 or not 1 <= border <= 10:
        raise SyldamgaError("QR box_size and border are outside supported limits")
    image = qrcode.make(text, box_size=box_size, border=border)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def generate_syldamga_qr_png(text: str) -> bytes:
    """Generate a Göktürk/Kilim visual seal with a compact scan core."""
    if qrcode is None:
        raise SyldamgaError("SYLDAMGA requires the qrcode package")

    validate_web_link(text)

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as error:  # pragma: no cover
        raise SyldamgaError("SYLDAMGA visual QR requires Pillow") from error

    canvas_width = 1000
    canvas_height = 1000
    image = Image.new("RGB", (canvas_width, canvas_height), "#f7f1df")
    draw = ImageDraw.Draw(image)
    dark = "#251516"
    teal = "#0b5f5a"
    gold = "#c49a54"

    transliteration = transliterate_old_turkic(text)
    font = None
    for font_path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansOldTurkic-Regular.ttf",
    ):
        try:
            font = ImageFont.truetype(font_path, 30)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    compact_qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=5,
        border=4,
    )
    compact_qr.add_data(text)
    compact_qr.make(fit=True)
    qr_image = compact_qr.make_image(
        fill_color=dark,
        back_color="#f7f1df",
    ).convert("RGB")
    qr_width, qr_height = qr_image.size
    qr_x = canvas_width - qr_width - 70
    qr_y = canvas_height - qr_height - 145

    rune_font = None
    for font_path in (
        "/usr/share/fonts/truetype/noto/NotoSansOldTurkic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            rune_font = ImageFont.truetype(font_path, 52)
            break
        except OSError:
            continue
    if rune_font is None:
        rune_font = ImageFont.load_default()

    draw.rectangle((48, 48, 952, 952), fill="#f7f1df", outline=dark, width=12)
    draw.rectangle((78, 78, 922, 922), outline=teal, width=4)

    runes = "𐰆𐰆𐰚𐰃𐰽𐰴-𐰲𐰴𐰀𐰃𐰣𐰽𐰀-" + transliteration
    cells = list(runes)
    cell_size = 78
    start_x = 112
    start_y = 112
    for row in range(10):
        for column in range(10):
            left = start_x + column * cell_size
            top = start_y + row * cell_size
            center_x = left + cell_size // 2
            center_y = top + cell_size // 2
            if (
                qr_x - 34 <= center_x <= qr_x + qr_width + 34
                and qr_y - 34 <= center_y <= qr_y + qr_height + 34
            ):
                continue
            draw.polygon(
                (
                    (center_x, top + 8),
                    (left + cell_size - 8, center_y),
                    (center_x, top + cell_size - 8),
                    (left + 8, center_y),
                ),
                outline=teal if (row + column) % 3 else dark,
                fill=None,
                width=3,
            )
            index = (row * 10 + column) % len(cells)
            glyph = cells[index]
            draw.text(
                (center_x, center_y),
                glyph,
                font=rune_font,
                fill=dark,
                anchor="mm",
            )

    draw.rectangle((qr_x - 24, qr_y - 24, qr_x + qr_width + 24, qr_y + qr_height + 24), fill="#f7f1df")
    draw.rectangle((qr_x - 24, qr_y - 24, qr_x + qr_width + 24, qr_y + qr_height + 24), outline=gold, width=5)
    image.paste(qr_image, (qr_x, qr_y))

    label = "SYLDAMGA  𐰽𐰖𐰞  " + transliteration
    bbox = draw.textbbox((0, 0), label, font=font)
    text_width = bbox[2] - bbox[0]
    text_x = max(32, (canvas_width - text_width) // 2)
    text_y = 930
    draw.rounded_rectangle(
        (24, 900, canvas_width - 24, 975),
        radius=12,
        fill=dark,
    )
    draw.text((text_x, text_y), label, font=font, fill="#f7f1df", anchor="mm")

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
