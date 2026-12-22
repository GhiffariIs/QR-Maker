import csv
import tempfile
from pathlib import Path

import qr_maker.core as core
from qr_maker.core import (
    combine_row,
    deduplicate_rows,
    generate_qr_batch,
    read_csv,
    read_qr_csv,
)


def test_read_csv_and_deduplicate():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "data.csv"
        path.write_text("nama,kode\nA,001\nA,001\nB,002\n", encoding="utf-8")

        headers, rows = read_csv(path)
        unique, removed = deduplicate_rows(rows, ["nama", "kode"])

        assert headers == ["nama", "kode"]
        assert combine_row(rows[0], ["nama", "kode"]) == "A,001"
        assert len(unique) == 2
        assert removed == 1


def test_generate_batch_verifies_qr_and_exports_outputs():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        csv_path = root / "data.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["nama", "kode"])
            writer.writerow(["A", "001"])
            writer.writerow(["B", "002"])

        result = generate_qr_batch(csv_path, root / "output", ["nama", "kode"])

        assert result["total"] == 2
        assert (root / "output" / "qr_00001.png").exists()
        assert (root / "output" / "qr_batch_sheet.png").exists()
        assert (root / "output" / "qr_payloads.csv").exists()


def test_generate_batch_retries_another_mask_after_verification_failure(monkeypatch):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        csv_path = root / "data.csv"
        csv_path.write_text("nama\nLukman\n", encoding="utf-8")
        verify = core.verify_qr
        attempts = 0

        def fail_first_verification(image, payload):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return False
            return verify(image, payload)

        monkeypatch.setattr(core, "verify_qr", fail_first_verification)
        result = generate_qr_batch(csv_path, root / "output", ["nama"], deduplicate=False)

        assert result["total"] == 1
        assert attempts >= 2
        assert (root / "output" / "qr_00001.png").exists()


def test_read_qr_csv_accepts_payload_rows():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "payloads.csv"
        path.write_text("qr_data\nALPHA\nBETA\n", encoding="utf-8")

        values = read_qr_csv(path)

        assert values == ["ALPHA", "BETA"]
