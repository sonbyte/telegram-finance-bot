import gspread
import logging
import os
import sqlite3
from datetime import datetime

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise SystemExit("BOT_TOKEN belum diset. Isi dulu di file .env")

DB_FILE = "data.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# httpx nulis URL request (isinya token) ke log, jadi dimatiin
logging.getLogger("httpx").setLevel(logging.WARNING)


SHEET_NAME = "Catatan Keuangan"

try:
    gc = gspread.service_account(filename="credentials.json")
    sheet = gc.open(SHEET_NAME).sheet1
except Exception as e:
    sheet = None
    print(f"Google Sheets belum tersambung: {e}")


def rupiah(angka: int) -> str:
    return f"Rp{angka:,}".replace(",", ".")


def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pengeluaran (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                jumlah INTEGER NOT NULL,
                keterangan TEXT,
                waktu TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    nama = update.effective_user.first_name
    await update.message.reply_text(
        f"Halo {nama}! Gue bot pertama lu. Ketik /help buat liat perintah."
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Perintah yang tersedia:\n"
        "/start - mulai bot\n"
        "/help - bantuan\n"
        "/waktu - tanggal dan jam sekarang\n"
        "/hitung 5 + 3 - kalkulator sederhana\n"
        "/catat 15000 makan siang - catat pengeluaran\n"
        "/riwayat - 5 catatan terakhir\n"
        "/total - total semua pengeluaran\n"
        "/hapus - hapus catatan terakhir\n"
        "Kirim teks apa aja, nanti gue ulangin."
    )


async def waktu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    sekarang = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    await update.message.reply_text(f"Sekarang {sekarang}")


async def hitung(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 3:
        await update.message.reply_text("Format: /hitung 5 + 3\nOperator: + - * /")
        return

    try:
        a = float(context.args[0])
        op = context.args[1]
        b = float(context.args[2])
    except ValueError:
        await update.message.reply_text("Angkanya gak valid. Contoh: /hitung 5 + 3")
        return

    if op == "+":
        hasil = a + b
    elif op == "-":
        hasil = a - b
    elif op == "*":
        hasil = a * b
    elif op == "/":
        if b == 0:
            await update.message.reply_text("Gak bisa dibagi nol.")
            return
        hasil = a / b
    else:
        await update.message.reply_text("Operator gak dikenal. Pakai + - * /")
        return

    await update.message.reply_text(f"Hasil: {hasil:g}")


async def catat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 1:
        await update.message.reply_text("Format: /catat 15000 makan siang")
        return

    try:
        jumlah = int(context.args[0])
    except ValueError:
        await update.message.reply_text(
            "Jumlahnya harus angka. Contoh: /catat 15000 makan siang"
        )
        return

    if jumlah <= 0:
        await update.message.reply_text("Jumlahnya harus lebih dari 0.")
        return

    keterangan = " ".join(context.args[1:]) or "-"
    user_id = update.effective_user.id

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "INSERT INTO pengeluaran (user_id, jumlah, keterangan) VALUES (?, ?, ?)",
            (user_id, jumlah, keterangan),
        )

    if sheet is not None:
        try:
            sheet.append_row(
                [
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    user_id,
                    jumlah,
                    keterangan,
                ]
            )
        except Exception as e:
            logging.error("Gagal nulis ke Sheets: %s", e)

    await update.message.reply_text(f"Tercatat: {rupiah(jumlah)} ({keterangan})")


async def riwayat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            "SELECT jumlah, keterangan, datetime(waktu, 'localtime') "
            "FROM pengeluaran WHERE user_id = ? ORDER BY id DESC LIMIT 5",
            (user_id,),
        ).fetchall()

    if not rows:
        await update.message.reply_text("Belum ada catatan.")
        return

    baris = [f"{rupiah(jumlah)} - {ket} ({waktu})" for jumlah,
             ket, waktu in rows]
    await update.message.reply_text("5 catatan terakhir:\n" + "\n".join(baris))


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Lu bilang: {update.message.text}")


async def total(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    with sqlite3.connect(DB_FILE) as conn:
        hasil = conn.execute(
            "SELECT COALESCE(SUM(jumlah), 0), COUNT(*) "
            "FROM pengeluaran WHERE user_id = ?",
            (user_id,),
        ).fetchone()

    jumlah_total, banyak = hasil
    await update.message.reply_text(
        f"Total pengeluaran: {rupiah(jumlah_total)}\nDari {banyak} catatan."
    )


async def hapus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    with sqlite3.connect(DB_FILE) as conn:
        baris = conn.execute(
            "SELECT id, jumlah, keterangan FROM pengeluaran "
            "WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()

        if baris is None:
            await update.message.reply_text("Belum ada catatan buat dihapus.")
            return

        id_catatan, jumlah, keterangan = baris
        conn.execute(
            "DELETE FROM pengeluaran WHERE id = ? AND user_id = ?",
            (id_catatan, user_id),
        )

    await update.message.reply_text(
        f"Dihapus: {rupiah(jumlah)} ({keterangan})"
    )


def main():
    init_db()
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("waktu", waktu))
    app.add_handler(CommandHandler("hitung", hitung))
    app.add_handler(CommandHandler("catat", catat))
    app.add_handler(CommandHandler("riwayat", riwayat))
    app.add_handler(CommandHandler("total", total))
    app.add_handler(CommandHandler("hapus", hapus))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    print("Bot jalan...")
    app.run_polling()


if __name__ == "__main__":
    main()
