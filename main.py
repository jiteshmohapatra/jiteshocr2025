
import os
import time
import re
import logging
import requests
import uuid
import base64
import threading
from io import BytesIO
from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from word2number import w2n

# Flask apps
from flask import Flask
from voucher import voucher_app, run_voucher_app, get_last_24h_status

# DB operations
from database import init_db, insert_extracted_receipt, insert_or_update_brochure

from apscheduler.schedulers.background import BackgroundScheduler

# Load environment
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AZURE_ENDPOINT = os.getenv("AZURE_VISION_ENDPOINT")
AZURE_KEY = os.getenv("AZURE_VISION_KEY")
API_URL = AZURE_ENDPOINT + 'vision/v3.2/read/analyze'

# Logging
logging.basicConfig(level=logging.INFO)

# State management
user_images = {}
user_state = {}
CHAT_IDS = [-1002550870686]


# ---------- Keyboards ----------
def main_category_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 UPI", callback_data="upi")],
        [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
        [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
    ])


def upi_subtype_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
         InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
         InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
         InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
    ])


def retry_keyboard(callback_data):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
    ])


# ---------- Handlers ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["start"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
        user_id = update.message.from_user.id
        photo = update.message.photo[-1]
        file_id = photo.file_id
        context.user_data["last_file_id"] = file_id
        file = await context.bot.get_file(file_id)
        file_bytes = await file.download_as_bytearray()
        user_images[user_id] = file_bytes
        user_state[user_id] = {"stage": "main_category"}
        await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
    except Exception as e:
        logging.error(f"Image error: {e}")
        await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# ---------- OCR & Parsing ----------
def extract_text_from_image(image_stream):
    headers = {'Ocp-Apim-Subscription-Key': AZURE_KEY, 'Content-Type': 'application/octet-stream'}
    response = requests.post(API_URL, headers=headers, data=image_stream.getvalue())
    if response.status_code != 202:
        return None
    operation_url = response.headers['Operation-Location']
    while True:
        result = requests.get(operation_url, headers=headers).json()
        if result.get('status') == 'succeeded':
            break
        elif result.get('status') == 'failed':
            return None
        time.sleep(1)
    lines = []
    for read_result in result['analyzeResult']['readResults']:
        for line in read_result['lines']:
            lines.append(line['text'])
    logging.info("OCR Output:\n%s", '\n'.join(lines))
    return "\n".join(lines)


def extract_limited_fields(text, category):
    return "\n".join([
        f"• Amount: {extract_amount(text)}",
        f"• Date & Time: {extract_datetime(text)}",
        f"• Transaction ID: {extract_transaction_id(text)}",
        f"• Person Name: {extract_person_name(text)}",
        f"• UPI ID: {extract_upi_id(text)}"
    ])


def extract_amount(text):
    match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
    return match.group(0).strip() if match else "Not Found"


def extract_datetime(text):
    match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
    if match:
        return f"{match.group(1)} on {match.group(2)}"
    match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
    if match:
        return f"{match.group(2)} on {match.group(1)}"
    match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
    return match.group(0).strip() if match else "Not Found"


def extract_transaction_id(text):
    match = re.search(r'Transaction\s*ID\s*[:\s]*([A-Z0-9]{12,})', text, re.IGNORECASE)
    return match.group(1) if match else "Not Found"


def extract_person_name(text):
    match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    match = re.search(r'Banking Name\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    match = re.search(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,})+)\b', text)
    if match:
        return match.group(1).strip()
    return "Not Found"


def extract_upi_id(text):
    match = re.search(r'\b[\w.\-]+@[\w]+\b', text)
    return match.group(0).strip() if match else "Not Found"


# ---------- Callback handler ----------
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    stage = user_state.get(user_id, {}).get("stage")

    if data == "retry_image_upload":
        file_id = context.user_data.get("last_file_id")
        if file_id:
            try:
                file = await context.bot.get_file(file_id)
                file_bytes = await file.download_as_bytearray()
                user_images[user_id] = file_bytes
                user_state[user_id] = {"stage": "main_category"}
                await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
                return
            except Exception as e:
                logging.error(f"Retry image download failed: {e}")
        await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
        return

    if data == "retry_upi_menu":
        if user_id in user_images:
            user_state[user_id] = {"stage": "upi_subtype"}
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
        else:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
        return

    if data.startswith("retry_process_"):
        category = data.replace("retry_process_", "")
        await process_receipt(query, user_id, category)
        return

    # ----- Normal flow -----
    if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
        if user_id not in user_images:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
            return

    if stage == "main_category":
        if data == "upi":
            user_state[user_id]["stage"] = "upi_subtype"
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
            return
        elif data == "gstbill":
            user_state[user_id]["stage"] = "upi_subtype"
            user_state[user_id]["category"] = "gstbill"
            await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
            return
        elif data == "voucher":
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
            return
        else:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
            return

    if stage == "upi_subtype":
        if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
            context.user_data["last_category"] = data
            user_state[user_id]["stage"] = "final"

            if user_state[user_id].get("category") == "gstbill":
                await process_receipt(query, user_id, category="gstbill_" + data)
            else:
                await process_receipt(query, user_id, category=data)
            return
        else:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
            return

    await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


async def process_receipt(query, user_id, category):
    try:
        image_stream = BytesIO(user_images[user_id])
        text = extract_text_from_image(image_stream)
        if not text or len(text.strip()) < 10:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
            return

        formatted = extract_limited_fields(text, category)
        fields = {}
        for line in formatted.splitlines():
            if line.startswith("• "):
                try:
                    key, val = line[2:].split(":", 1)
                    fields[key.strip()] = val.strip()
                except ValueError:
                    continue

        record_id = insert_extracted_receipt(user_id, category, fields)
        if record_id:
            transaction_id = fields.get('Transaction ID', 'unknown')
            # GST Bill type should allow PDF upload only
            type_param = category if not category.startswith("gstbill") else "gstbill"
            link = f"http://192.168.1.26:5000/voucher?transaction_id={transaction_id}&type={type_param}"
            await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
            if user_id in user_images:
                del user_images[user_id]
        else:
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
    except Exception as e:
        logging.error(f"❌ Processing error: {e}")
        await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# ---------- Telegram Daily Status ----------
def send_daily_status():
    status_text = get_last_24h_status()
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for chat_id in CHAT_IDS:
        payload = {"chat_id": chat_id, "text": status_text}
        try:
            requests.post(url, json=payload)
            logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
        except Exception as e:
            logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# ---------- Voucher Server ----------
def start_voucher_server():
    thread = threading.Thread(
        target=run_voucher_app,
        kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
        daemon=True
    )
    thread.start()


# ---------- Main ----------
if __name__ == "__main__":
    init_db()
    start_voucher_server()

    scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
    scheduler.start()

    app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
    app_telegram.add_handler(CommandHandler("start", start))
    app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
    app_telegram.add_handler(CallbackQueryHandler(handle_callback))
    app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
    app_telegram.run_polling()