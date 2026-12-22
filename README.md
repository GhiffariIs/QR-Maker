# QR Maker

Aplikasi desktop Python untuk menghasilkan QR secara batch dari CSV, menggabungkan beberapa kolom, menghapus data duplikat, memverifikasi hasil scan, dan membaca QR dari CSV atau gambar.

## Menjalankan

```powershell
& '.\.venv\Scripts\python.exe' app.py
```

Jika environment belum dibuat:

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' app.py
```

## Format CSV Generate

CSV harus memiliki header. Contoh:

```csv
nama,departemen,kode
Budi Santoso,Produksi,001
Siti Aminah,QC,002
```

Pilih satu atau beberapa kolom. Nilai yang dipilih akan digabung menjadi `nama,departemen,kode`.

## Output

- Satu gambar PNG QR per baris, bernama `qr_00001.png` dan seterusnya.
- `qr_batch_sheet.png` berisi seluruh QR dalam satu lembar.
- `qr_payloads.csv` berisi nomor urut dan data setiap QR.

## Membaca QR

- **Baca Gambar QR**: memilih satu file PNG/JPG/BMP.
- **Baca CSV**: setiap nilai pada CSV akan diproses. Jika nilai adalah jalur file gambar, aplikasinya akan mencoba mendekode QR; jika bukan, nilai itu sendiri akan dianggap isi QR.
