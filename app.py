from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from qr_maker.core import generate_qr_batch, read_csv, read_qr_csv, decode_qr_image


class QRMakerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("QR Maker")
        self.geometry("820x620")
        self.minsize(720, 560)

        self.csv_path = tk.StringVar()
        self.output_dir = tk.StringVar(value=str(Path.cwd() / "output"))
        self.deduplicate = tk.BooleanVar(value=True)
        self.sheet_columns = tk.IntVar(value=4)

        self._build_ui()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        generate_tab = ttk.Frame(notebook, padding=12)
        reader_tab = ttk.Frame(notebook, padding=12)
        notebook.add(generate_tab, text="Generate QR")
        notebook.add(reader_tab, text="Baca QR")

        self._build_generate_tab(generate_tab)
        self._build_reader_tab(reader_tab)

        status = ttk.Frame(container)
        status.pack(fill="x", pady=(10, 0))
        self.status_text = tk.StringVar(value="Siap")
        ttk.Label(status, textvariable=self.status_text).pack(anchor="w")

    def _build_generate_tab(self, tab: ttk.Frame) -> None:
        source = ttk.LabelFrame(tab, text="Sumber CSV", padding=10)
        source.pack(fill="x")
        ttk.Entry(source, textvariable=self.csv_path).pack(side="left", fill="x", expand=True)
        ttk.Button(source, text="Pilih CSV", command=self.choose_csv).pack(side="left", padx=(8, 0))

        content = ttk.Frame(tab)
        content.pack(fill="both", expand=True, pady=10)

        left = ttk.LabelFrame(content, text="Kolom QR (pilih satu atau lebih)", padding=8)
        left.pack(side="left", fill="both", expand=True)
        self.column_list = tk.Listbox(left, selectmode="multiple", exportselection=False, height=12)
        self.column_list.pack(fill="both", expand=True)

        right = ttk.LabelFrame(content, text="Pengaturan", padding=10)
        right.pack(side="left", fill="y", padx=(10, 0), ipadx=8)
        ttk.Checkbutton(right, text="Hilangkan data redundan", variable=self.deduplicate).pack(anchor="w")

        ttk.Label(right, text="Kolom lembar gabungan").pack(anchor="w", pady=(14, 4))
        spin = ttk.Spinbox(right, from_=1, to=10, textvariable=self.sheet_columns, width=8)
        spin.pack(anchor="w")

        ttk.Label(right, text="Folder output").pack(anchor="w", pady=(14, 4))
        ttk.Entry(right, textvariable=self.output_dir, width=30).pack(anchor="w")
        ttk.Button(right, text="Pilih Folder", command=self.choose_output).pack(anchor="w", pady=(6, 0))

        ttk.Button(tab, text="Generate QR", command=self.start_generation).pack(pady=(4, 0), ipadx=12)

    def _build_reader_tab(self, tab: ttk.Frame) -> None:
        source = ttk.Frame(tab)
        source.pack(fill="x")
        ttk.Button(source, text="Baca CSV", command=self.read_csv_qrs).pack(side="left")
        ttk.Button(source, text="Baca Gambar QR", command=self.read_qr_image).pack(side="left", padx=8)
        ttk.Button(source, text="Ekspor Hasil ke CSV", command=self.export_read_results).pack(side="right")

        self.reader_output = scrolledtext.ScrolledText(tab, wrap="word", height=24)
        self.reader_output.pack(fill="both", expand=True, pady=(10, 0))
        self.read_results: list[str] = []

    def choose_csv(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        self.csv_path.set(path)
        try:
            headers, _ = read_csv(path)
        except Exception as exc:
            messagebox.showerror("CSV", str(exc))
            return

        self.column_list.delete(0, "end")
        for header in headers:
            self.column_list.insert("end", header)
        self.status_text.set(f"CSV dimuat: {len(headers)} kolom")

    def choose_output(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.output_dir.set(path)

    def start_generation(self) -> None:
        csv_path = self.csv_path.get().strip()
        if not csv_path:
            messagebox.showwarning("QR Maker", "Pilih file CSV terlebih dahulu.")
            return

        selected = self.column_list.curselection()
        if not selected:
            messagebox.showwarning("QR Maker", "Pilih minimal satu kolom.")
            return

        columns = [self.column_list.get(index) for index in selected]
        output_dir = self.output_dir.get().strip()
        if not output_dir:
            messagebox.showwarning("QR Maker", "Pilih folder output.")
            return

        self.status_text.set("Memproses QR...")
        thread = threading.Thread(
            target=self._generate_worker,
            args=(csv_path, output_dir, columns),
            daemon=True,
        )
        thread.start()

    def _generate_worker(self, csv_path: str, output_dir: str, columns: list[str]) -> None:
        try:
            result = generate_qr_batch(
                csv_path,
                output_dir,
                columns,
                deduplicate=self.deduplicate.get(),
                sheet_columns=self.sheet_columns.get(),
            )
            message = (
                f"Selesai: {result['total']} QR dibuat, "
                f"{result['removed']} data redundan dihapus."
            )
            self.after(0, lambda: self.status_text.set(message))
            self.after(0, lambda: messagebox.showinfo("QR Maker", f"{message}\n\nFolder: {output_dir}"))
        except Exception as exc:
            self.after(0, lambda: self.status_text.set("Gagal memproses"))
            self.after(0, lambda: messagebox.showerror("QR Maker", str(exc)))

    def read_csv_qrs(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.read_results = read_qr_csv(path)
            self._show_read_results()
        except Exception as exc:
            messagebox.showerror("Baca QR", str(exc))

    def read_qr_image(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Gambar", "*.png *.jpg *.jpeg *.bmp")])
        if not path:
            return
        try:
            value = decode_qr_image(path)
            self.read_results = [value]
            self._show_read_results()
        except Exception as exc:
            messagebox.showerror("Baca QR", str(exc))

    def _show_read_results(self) -> None:
        self.reader_output.delete("1.0", "end")
        for index, value in enumerate(self.read_results, start=1):
            self.reader_output.insert("end", f"{index}. {value}\n")
        self.status_text.set(f"Dibaca {len(self.read_results)} nilai QR")

    def export_read_results(self) -> None:
        if not self.read_results:
            messagebox.showwarning("QR Maker", "Belum ada hasil pembacaan.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        import csv

        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["nomor", "qr_data"])
            for index, value in enumerate(self.read_results, start=1):
                writer.writerow([index, value])
        messagebox.showinfo("QR Maker", f"Hasil disimpan ke:\n{path}")


if __name__ == "__main__":
    QRMakerApp().mainloop()
