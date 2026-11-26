# Telegram Finance Bot

Bot Telegram untuk mencatat pengeluaran harian. Data tersimpan di SQLite
dan otomatis disalin ke Google Sheets.

## Fitur

- `/catat 15000 makan siang` - catat pengeluaran
- `/riwayat` - 5 catatan terakhir
- `/total` - total semua pengeluaran
- `/hapus` - hapus catatan terakhir
- `/hitung 5 + 3` - kalkulator sederhana
- Sinkronisasi otomatis ke Google Sheets

## Teknologi

Python, python-telegram-bot, SQLite, gspread (Google Sheets API)

## Cara Menjalankan

1. Clone repo dan masuk ke foldernya
2. Buat virtual environment lalu `pip install -r requirements.txt`
3. Buat bot lewat @BotFather, salin `.env.example` jadi `.env`, isi token
4. (Opsional) Siapkan Google Sheets:
   - Buat service account di Google Cloud, aktifkan Sheets API dan Drive API
   - Simpan kunci JSON sebagai `credentials.json`
   - Buat spreadsheet bernama `Catatan Keuangan` dengan header
     `Waktu | User ID | Jumlah | Keterangan`, lalu share ke email service account
5. Jalankan `python bot.py`

## Screenshot

(taruh screenshot di sini)

## Rencana Pengembangan

- Rekap harian dan bulanan
- Deploy 24 jam
