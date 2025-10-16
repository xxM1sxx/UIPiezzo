# Serial Data Reader - Arduino/ESP32

Aplikasi GUI sederhana untuk membaca data serial dari Arduino atau ESP32 dan menyimpannya dalam format CSV.

## Fitur

- **Koneksi Serial**: Pilih port dan baud rate untuk koneksi ke Arduino/ESP32
- **Pembacaan Data Real-time**: Membaca dan menampilkan data serial secara real-time
- **Penyimpanan CSV**: Simpan data yang diterima dalam format CSV
- **Interface Modern**: Menggunakan tema dark modern dengan sv-ttk
- **Statistik Data**: Menampilkan jumlah data yang diterima dan status pembacaan

## Persyaratan

- Python 3.7+
- Library yang diperlukan (lihat requirements.txt):
  - pyserial
  - pandas
  - sv-ttk
  - pillow

## Instalasi

1. Clone atau download repository ini
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Cara Penggunaan

1. Jalankan aplikasi:
   ```bash
   python App.py
   ```

2. **Koneksi ke Device**:
   - Pilih port serial dari dropdown
   - Pilih baud rate yang sesuai (default: 9600)
   - Klik "Connect" untuk terhubung ke device

3. **Membaca Data**:
   - Klik "Start Reading" untuk mulai membaca data
   - Data akan ditampilkan secara real-time di tabel
   - Klik "Stop Reading" untuk menghentikan pembacaan

4. **Menyimpan Data**:
   - Klik "Save as CSV" untuk menyimpan data ke file CSV
   - Pilih lokasi dan nama file yang diinginkan

5. **Mengelola Data**:
   - Klik "Clear Data" untuk menghapus semua data yang tersimpan
   - Gunakan "Refresh" untuk memperbarui daftar port yang tersedia

## Format Data

Data yang diterima akan disimpan dengan format:
- **Timestamp**: Waktu penerimaan data (HH:MM:SS.mmm)
- **Raw Data**: Data mentah yang diterima dari serial port

## Baud Rate yang Didukung

- 9600 (default)
- 19200
- 38400
- 57600
- 115200
- 230400
- 460800
- 921600

## Catatan

- Aplikasi akan otomatis menutup koneksi serial saat ditutup
- Data ditampilkan maksimal 1000 baris untuk mencegah masalah memori
- Semua data tetap tersimpan dalam memori dan dapat disimpan ke CSV

## Troubleshooting

1. **Port tidak terdeteksi**: Pastikan device terhubung dan driver terinstal
2. **Gagal koneksi**: Periksa apakah port sedang digunakan aplikasi lain
3. **Data tidak terbaca**: Pastikan baud rate sesuai dengan setting device
4. **Error saat save**: Pastikan memiliki permission write di lokasi yang dipilih