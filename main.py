import os
import json
import datetime
import pytz
import gspread
from google.oauth2 import service_account
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

creds_dict = json.loads(os.environ["GOOGLE_APPLICATION_CREDENTIALS_JSON"])
creds = service_account.Credentials.from_service_account_info(creds_dict)
gc = gspread.authorize(creds)
SHEET_NAME = os.getenv("SPREADSHEET_NAME", "Catatan Keuangan")
sheet = gc.open(SHEET_NAME).sheet1

TZ = pytz.timezone("Asia/Jakarta")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hai! Aku bot pencatat keuangan kamu.\n\n"
        "Ketik aja pengeluaran kayak gini:\n"
        "`nasi goreng 15000`\n\n"
        "Perintah lain:\n"
        "/harian - lihat rekap hari ini\n"
        "/mingguan - rekap 7 hari terakhir\n"
        "/bulanan - rekap 30 hari terakhir",
        parse_mode="Markdown"
    )

async def catat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    parts = text.rsplit(" ", 1)
    if len(parts) != 2 or not parts[1].isdigit():
        await update.message.reply_text("Format salah. Contoh: `nasi goreng 15000`", parse_mode="Markdown")
        return

    deskripsi, nominal = parts[0], int(parts[1])
    tanggal = datetime.datetime.now(TZ).strftime("%Y-%m-%d")

    sheet.append_row([tanggal, deskripsi, nominal])
    await update.message.reply_text(f"✅ Dicatat: {deskripsi} - Rp{nominal:,}")

async def harian(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tanggal = datetime.datetime.now(TZ).strftime("%Y-%m-%d")
    data = sheet.get_all_records()
    hari_ini = [d for d in data if d["Tanggal"] == tanggal]

    if not hari_ini:
        await update.message.reply_text("Belum ada pengeluaran hari ini.")
        return

    total = sum(int(d["Nominal"]) for d in hari_ini)
    detail = "\n".join([f"- {d['Deskripsi']}: Rp{int(d['Nominal']):,}" for d in hari_ini])
    rata = total / len(hari_ini)
    await update.message.reply_text(
        f"📅 *Rekap Harian ({tanggal})*\n\n{detail}\n\nTotal: Rp{total:,}\nRata-rata: Rp{rata:,.0f}",
        parse_mode="Markdown"
    )

async def mingguan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = sheet.get_all_records()
    now = datetime.datetime.now(TZ)
    batas = now - datetime.timedelta(days=7)

    filtered = [d for d in data if datetime.datetime.strptime(d["Tanggal"], "%Y-%m-%d") >= batas]
    if not filtered:
        await update.message.reply_text("Belum ada pengeluaran minggu ini.")
        return

    total_per_hari = {}
    for d in filtered:
        total_per_hari.setdefault(d["Tanggal"], 0)
        total_per_hari[d["Tanggal"]] += int(d["Nominal"])

    teks = "\n".join([f"- {datetime.datetime.strptime(t, '%Y-%m-%d').strftime('%a, %d %b')}: Rp{n:,}" for t, n in total_per_hari.items()])
    total = sum(total_per_hari.values())
    await update.message.reply_text(
        f"🗓 *Rekap Mingguan*\n\n{teks}\n\nTotal: Rp{total:,}",
        parse_mode="Markdown"
    )

async def bulanan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = sheet.get_all_records()
    now = datetime.datetime.now(TZ)
    batas = now - datetime.timedelta(days=30)

    filtered = [d for d in data if datetime.datetime.strptime(d["Tanggal"], "%Y-%m-%d") >= batas]
    if not filtered:
        await update.message.reply_text("Belum ada pengeluaran bulan ini.")
        return

    total_per_minggu = {}
    for d in filtered:
        tanggal = datetime.datetime.strptime(d["Tanggal"], "%Y-%m-%d")
        minggu_ke = tanggal.isocalendar()[1]
        total_per_minggu.setdefault(minggu_ke, 0)
        total_per_minggu[minggu_ke] += int(d["Nominal"])

    teks = "\n".join([f"- Minggu ke-{w}: Rp{n:,}" for w, n in total_per_minggu.items()])
    total = sum(total_per_minggu.values())
    await update.message.reply_text(
        f"📆 *Rekap Bulanan*\n\n{teks}\n\nTotal: Rp{total:,}",
        parse_mode="Markdown"
    )

def main():
    app = ApplicationBuilder().token(os.environ["TELEGRAM_TOKEN"]).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("harian", harian))
    app.add_handler(CommandHandler("mingguan", mingguan))
    app.add_handler(CommandHandler("bulanan", bulanan))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, catat))
    app.run_polling()

if __name__ == "__main__":
    main()
