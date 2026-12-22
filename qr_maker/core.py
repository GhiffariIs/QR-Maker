from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, Sequence

import cv2
import qrcode
from PIL import Image, ImageDraw, ImageFont


def read_csv(path: str | Path, encoding: str = "utf-8-sig") -> tuple[list[str], list[dict[str, str]]]:
    csv_path = Path(path)
    with csv_path.open("r", newline="", encoding=encoding) as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV tidak memiliki header kolom.")
        headers = [header.strip() for header in reader.fieldnames]
        rows: list[dict[str, str]] = []
        for source_row in reader:
            row = {headers[index]: (source_row.get(source_row_key) or "").strip() for index, source_row_key in enumerate(reader.fieldnames)}
            rows.append(row)
    return headers, rows


def combine_row(row: dict[str, str], columns: Sequence[str]) -> str:
    return ",".join(str(row.get(column, "")).strip() for column in columns)


def deduplicate_rows(rows: Iterable[dict[str, str]], columns: Sequence[str]) -> tuple[list[dict[str, str]], int]:
    unique: list[dict[str, str]] = []
    seen: set[str] = set()
    removed = 0
    for row in rows:
        payload = combine_row(row, columns)
        if payload in seen:
            removed += 1
            continue
        seen.add(payload)
        unique.append(row)
    return unique, removed


def make_qr_image(
    payload: str,
    box_size: int = 10,
    border: int = 4,
    mask_pattern: int | None = None,
) -> Image.Image:
    if not payload:
        raise ValueError("Data QR tidak boleh kosong.")
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
        mask_pattern=mask_pattern,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def verify_qr(image: Image.Image, expected_payload: str) -> bool:
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        temp_path = handle.name
    try:
        image.save(temp_path)
        try:
            return decode_qr_image(temp_path) == expected_payload
        except ValueError:
            return False
    finally:
        Path(temp_path).unlink(missing_ok=True)


def generate_qr_batch(
    csv_path: str | Path,
    output_dir: str | Path,
    columns: Sequence[str],
    deduplicate: bool = True,
    sheet_columns: int = 4,
) -> dict[str, object]:
    if not columns:
        raise ValueError("Pilih minimal satu kolom.")

    _, rows = read_csv(csv_path)
    removed = 0
    if deduplicate:
        rows, removed = deduplicate_rows(rows, columns)

    payload_rows = [(index, combine_row(row, columns)) for index, row in enumerate(rows, start=1)]
    payload_rows = [(index, payload) for index, payload in payload_rows if payload]

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    images: list[tuple[int, str, Image.Image]] = []
    for index, payload in payload_rows:
        qr_image = make_qr_image(payload)
        if not verify_qr(qr_image, payload):
            for mask_pattern in range(8):
                candidate = make_qr_image(payload, mask_pattern=mask_pattern)
                if verify_qr(candidate, payload):
                    qr_image = candidate
                    break
            else:
                raise RuntimeError(f"QR untuk baris {index} gagal verifikasi scan.")

        individual = destination / f"qr_{index:05d}.png"
        qr_image.save(individual)
        images.append((index, payload, qr_image))

    sheet_path = create_qr_sheet(images, destination / "qr_batch_sheet.png", sheet_columns)
    export_payload_csv(destination / "qr_payloads.csv", images)

    return {
        "total": len(images),
        "removed": removed,
        "sheet": str(sheet_path),
        "output_dir": str(destination),
    }


def create_qr_sheet(
    images: Sequence[tuple[int, str, Image.Image]],
    output_path: str | Path,
    columns: int = 4,
    cell_width: int = 280,
    cell_height: int = 330,
) -> Path:
    if not images:
        raise ValueError("Tidak ada QR untuk digabungkan.")

    columns = max(1, columns)
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_width, rows * cell_height), "white")
    draw = ImageDraw.Draw(sheet)

    try:
        font = ImageFont.truetype("arial.ttf", 18)
        small_font = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    for position, (index, payload, qr_image) in enumerate(images):
        row, column = divmod(position, columns)
        left = column * cell_width
        top = row * cell_height
        qr_size = min(cell_width - 30, cell_height - 70)
        resized = qr_image.resize((qr_size, qr_size), Image.Resampling.LANCZOS)
        qr_left = left + (cell_width - qr_size) // 2
        qr_top = top + 12
        sheet.paste(resized, (qr_left, qr_top))
        draw.text((left + 12, top + qr_size + 20), f"#{index}", fill="black", font=font)
        draw.text((left + 12, top + qr_size + 46), payload[:38], fill="black", font=small_font)

    path = Path(output_path)
    sheet.save(path)
    return path


def export_payload_csv(output_path: str | Path, images: Sequence[tuple[int, str, Image.Image]]) -> Path:
    path = Path(output_path)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["nomor", "qr_data"])
        for index, payload, _ in images:
            writer.writerow([index, payload])
    return path


def decode_qr_image(path: str | Path) -> str:
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError(f"Gambar tidak dapat dibaca: {path}")
    detector = cv2.QRCodeDetector()
    payload, points, _ = detector.detectAndDecode(image)
    if not payload:
        raise ValueError(f"Tidak ada QR yang terdeteksi dalam gambar: {path}")
    return payload


def read_qr_csv(path: str | Path) -> list[str]:
    _, rows = read_csv(path)
    results: list[str] = []
    for row in rows:
        values = [value.strip() for value in row.values() if value.strip()]
        if not values:
            continue

        for value in values:
            source = Path(value)
            if source.is_file():
                try:
                    results.append(decode_qr_image(source))
                except ValueError:
                    continue
            else:
                results.append(value)
    return results
