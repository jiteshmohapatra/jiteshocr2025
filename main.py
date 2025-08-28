# # main.py

# import os
# import time
# import re
# import logging
# import requests
# import uuid
# import base64
# import threading
# from io import BytesIO
# from dotenv import load_dotenv
# from telegram import InlineKeyboardMarkup, InlineKeyboardButton


# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove
# )
# from telegram.ext import (
#     ApplicationBuilder,
#     CommandHandler,
#     MessageHandler,
#     CallbackQueryHandler,
#     ContextTypes,
#     filters,
# )

# from word2number import w2n

# # Flask apps
# from flask import Flask

# from voucher import voucher_app, run_voucher_app

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# # 🆕 Add these
# from voucher import get_last_24h_status
# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
# AZURE_ENDPOINT = os.getenv("AZURE_VISION_ENDPOINT")
# AZURE_KEY = os.getenv("AZURE_VISION_KEY")
# API_URL = AZURE_ENDPOINT + 'vision/v3.2/read/analyze'

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1002550870686]

# # Handlers
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI or Voucher):", reply_markup=reply_markup)

# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         photo = update.message.photo[-1]
#         file = await context.bot.get_file(photo.file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_id = update.message.from_user.id
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         keyboard = InlineKeyboardMarkup([
#             [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#             [InlineKeyboardButton("📄 Voucher", callback_data="voucher")]
#         ])
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=keyboard)
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("❌ Failed to process image.")

# def extract_text_from_image(image_stream):
#     headers = {
#         'Ocp-Apim-Subscription-Key': AZURE_KEY,
#         'Content-Type': 'application/octet-stream'
#     }
#     response = requests.post(API_URL, headers=headers, data=image_stream.getvalue())
#     if response.status_code != 202:
#         return None
#     operation_url = response.headers['Operation-Location']
#     while True:
#         result = requests.get(operation_url, headers=headers).json()
#         if result.get('status') == 'succeeded':
#             break
#         elif result.get('status') == 'failed':
#             return None
#         time.sleep(1)
#     lines = []
#     for read_result in result['analyzeResult']['readResults']:
#         for line in read_result['lines']:
#             lines.append(line['text'])
#     logging.info("OCR Output:\n%s", '\n'.join(lines))
#     return "\n".join(lines)


# # Extract limited fields based on category
# def extract_limited_fields(text, category):
#     return "\n".join([
#         f"• Amount: {extract_amount(text)}",
#         f"• Date & Time: {extract_datetime(text)}",
#         f"• Transaction ID: {extract_transaction_id(text)}",
#         f"• Person Name: {extract_person_name(text)}",
#         f"• UPI ID: {extract_upi_id(text)}"
#     ])

# # Extract amount like ₹1,234.56
# def extract_amount(text):
#     match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
#     return match.group(0).strip() if match else "Not Found"

# # Extract datetime from formats like "28 Feb 2025, 21:39" or "21:39 on 28 Feb 2025"
# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     # Pattern 1: 21:39 on 28 Feb 2025
#     match = re.search(r'(\d{1,2}:\d{2})\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
    
#     # Pattern 2: 28 Feb 2025, 21:39
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"

#     # Fallback: DD/MM/YYYY HH:MM
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"

# def extract_transaction_id(text):
#     # Key concept: Look for "Transaction ID" label first, then extract the ID after it
#     match = re.search(r'Transaction\s*ID\s*[:\s]*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     return match.group(1) if match else "Not Found"

# # # Extract transaction ID (12+ alphanumeric characters, often UPI format)
# # def extract_transaction_id(text):
# #     match = re.search(r'\b([A-Z0-9]{12,})\b', text)
# #     return match.group(1) if match else "Not Found"

# # Extract person name from lines like "Paid to\nNAME" or "Banking Name: NAME"
# def extract_person_name(text):
#     # Try 1: "Paid to\nRITIKESH MALIK"
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()

#     # Try 2: "Banking Name : RITIKESH MALIK"
#     match = re.search(r'Banking Name\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()

#     # Try 3: Any standalone uppercase full name (fallback for OCR receipts)
#     match = re.search(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,})+)\b', text)
#     if match:
#         return match.group(1).strip()

#     return "Not Found"

# # Extract UPI ID like xyz@upi
# def extract_upi_id(text):
#     match = re.search(r'\b[\w.\-]+@[\w]+\b', text)
#     return match.group(0).strip() if match else "Not Found"

# # Callback handler for inline buttons
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()   
#     user_id = query.from_user.id
#     data = query.data

#     if user_id not in user_images:
#         await query.edit_message_text("❌ Please send a receipt image first.")
#         return

#     stage = user_state.get(user_id, {}).get("stage")

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             keyboard = InlineKeyboardMarkup([
#                 [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#                 InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#                 InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#                 InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#             ])
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=keyboard)
#         else:
#             user_state[user_id]["stage"] = "final"
#             await process_receipt(query, user_id, category=data)

#     elif stage == "upi_subtype":
#         user_state[user_id]["stage"] = "final"
#         await process_receipt(query, user_id, category=data)

# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images.pop(user_id))
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("⚠️ Image is unclear or unreadable.")
#             return
            
#         if category in ["PhonePe", "Paytm", "GooglePay","Others"]:
#             formatted = extract_limited_fields(text, category)
#             fields = {}
#             for line in formatted.splitlines():
#                 if line.startswith("• "):
#                     try:
#                         key, val = line[2:].split(":", 1)
#                         fields[key.strip()] = val.strip()
#                     except ValueError:
#                         continue
            
#             # ✅ CHANGED: Get the record ID from database insertion
#             record_id = insert_extracted_receipt(user_id, category, fields)
            
#             if record_id:
#                 # ✅ CHANGED: Create specific link with transaction_id parameter
#                 transaction_id = fields.get('Transaction ID', 'unknown')
#                 link = f"http://accounts.bc-pl.com/voucher?transaction_id={transaction_id}"
                
#                 await query.edit_message_text(f"✅ Data saved and waiting for voucher....\n\n🌐 Fill voucher: {link}")
#             else:
#                 await query.edit_message_text("❌ Failed to save receipt data.")
#         else:
#             await query.edit_message_text("⚠️ Unsupported category.")
            
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("❌ Error while processing receipt.")



# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {
#             "chat_id": chat_id,
#             "text": status_text
#         }
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")



# # 👇 Add this at the end of main.py (before `if __name__ == "__main__"`):
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()

# # Main
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()  # ✅ Start the Flask voucher server

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)  
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()

    


# main.py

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

from voucher import voucher_app, run_voucher_app

# DB operations
from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# 🆕 Add these
from voucher import get_last_24h_status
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
user_images = {}   # user_id -> bytes (kept until success)
user_state = {}    # user_id -> {"stage": "..."}
CHAT_IDS = [-1002550870686]


# ---------- Keyboards ----------
def main_category_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 UPI", callback_data="upi")],
        [InlineKeyboardButton("📄 Voucher", callback_data="voucher")]
    ])

def upi_subtype_keyboard():
    # ⬇️ Your exact emoji style preserved
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
         InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
         InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
         InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
    ])

def retry_keyboard(callback_data):
    # Minimal text-only retry button
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
    ])


# ---------- Handlers ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["start"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    await update.message.reply_text("📸 Send a receipt image (UPI or Voucher):", reply_markup=reply_markup)


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Receives image and shows main category.
    On any failure: show ONLY a Retry button (no error text).
    """
    try:
        await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())

        user_id = update.message.from_user.id
        photo = update.message.photo[-1]
        file_id = photo.file_id

        # Save last file_id for retrying a failed download
        context.user_data["last_file_id"] = file_id

        # Download bytes
        file = await context.bot.get_file(file_id)
        file_bytes = await file.download_as_bytearray()

        # Save the image in memory and stage
        user_images[user_id] = file_bytes
        user_state[user_id] = {"stage": "main_category"}

        await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())

    except Exception as e:
        logging.error(f"Image error: {e}")
        # Show ONLY Retry button; on retry we attempt to re-download using last_file_id
        await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


def extract_text_from_image(image_stream):
    headers = {
        'Ocp-Apim-Subscription-Key': AZURE_KEY,
        'Content-Type': 'application/octet-stream'
    }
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


# Extract limited fields based on category
def extract_limited_fields(text, category):
    return "\n".join([
        f"• Amount: {extract_amount(text)}",
        f"• Date & Time: {extract_datetime(text)}",
        f"• Transaction ID: {extract_transaction_id(text)}",
        f"• Person Name: {extract_person_name(text)}",
        f"• UPI ID: {extract_upi_id(text)}"
    ])

# Extract amount like ₹1,234.56
def extract_amount(text):
    match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
    return match.group(0).strip() if match else "Not Found"

# Extract datetime from formats like "28 Feb 2025, 21:39" or "21:39 on 28 Feb 2025"
def extract_datetime(text):
    match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
    if match:
        return f"{match.group(1)} on {match.group(2)}"
    match = re.search(r'(\d{1,2}:\d{2})\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text)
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


# ---------- Unified callback handler (ALL inline buttons) ----------
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    stage = user_state.get(user_id, {}).get("stage")

    # ----- Retry branches -----
    if data == "retry_image_upload":
        # Try to rebuild user_images[user_id] using last_file_id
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
        # If we reach here, we have no image available to retry cleanly
        await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
        return

    if data == "retry_upi_menu":
        # Re-show UPI subtype menu (only if we have an image)
        if user_id in user_images:
            user_state[user_id] = {"stage": "upi_subtype"}
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
        else:
            # No image in memory; keep offering retry (no error text)
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
        return

    if data.startswith("retry_process_"):
        # Retry processing for a specific category
        category = data.replace("retry_process_", "")
        await process_receipt(query, user_id, category)
        return

    # ----- Normal flow -----
    # Require image for category flows; if missing: show ONLY Retry
    if data in ("upi", "voucher", "PhonePe", "Paytm", "GooglePay", "Others"):
        if user_id not in user_images:
            # Instead of "Please send a receipt image first" -> show retry
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
            return

    if stage == "main_category":
        if data == "upi":
            user_state[user_id]["stage"] = "upi_subtype"
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
            return
        elif data == "voucher":
            # (Optional) handle voucher path; for now just show a retryable stub
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
            return
        else:
            # Unexpected -> re-show main menu via retry
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
            return

    if stage == "upi_subtype":
        if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
            # Save last chosen category (for potential future use)
            context.user_data["last_category"] = data
            user_state[user_id]["stage"] = "final"
            await process_receipt(query, user_id, category=data)
            return
        else:
            # If user taps again or invalid -> re-show subtype via retry
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
            return

    # If stage unknown, gracefully offer a retry to rebuild state
    await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


async def process_receipt(query, user_id, category):
    """
    Run OCR + extract + save.
    - DOES NOT pop user_images on start (prevents double-tap problem)
    - Cleans up image only after success
    - On any failure: show ONLY a Retry button for the specific category
    """
    try:
        # ✅ Keep image until success
        image_stream = BytesIO(user_images[user_id])
        text = extract_text_from_image(image_stream)

        if not text or len(text.strip()) < 10:
            # Show only Retry button for this category
            await query.edit_message_text(
                "Tap Retry:",
                reply_markup=retry_keyboard(f"retry_process_{category}")
            )
            return

        if category in ["PhonePe", "Paytm", "GooglePay", "Others"]:
            formatted = extract_limited_fields(text, category)
            fields = {}
            for line in formatted.splitlines():
                if line.startswith("• "):
                    try:
                        key, val = line[2:].split(":", 1)
                        fields[key.strip()] = val.strip()
                    except ValueError:
                        continue

            # Save to DB
            record_id = insert_extracted_receipt(user_id, category, fields)

            if record_id:
                transaction_id = fields.get('Transaction ID', 'unknown')
                link = f"https://accounts.bc-pl.com/voucher?transaction_id={transaction_id}"

                await query.edit_message_text(
                    f"✅ Data saved and waiting for voucher....\n\n🌐 Fill voucher: {link}"
                )

                # ✅ Cleanup image only after success
                if user_id in user_images:
                    del user_images[user_id]

            else:
                # Only Retry (no error text)
                await query.edit_message_text(
                    "Tap Retry:",
                    reply_markup=retry_keyboard(f"retry_process_{category}")
                )

        else:
            # Unsupported category -> offer to go back to UPI menu
            await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))

    except Exception as e:
        logging.error(f"❌ Processing error: {e}")
        await query.edit_message_text(
            "Tap Retry:",
            reply_markup=retry_keyboard(f"retry_process_{category}")
        )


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


# 👇 Add this at the end of main.py (before `if __name__ == "__main__"`):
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
    start_voucher_server()  # ✅ Start the Flask voucher server

    scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
    scheduler.start()

    app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
    app_telegram.add_handler(CommandHandler("start", start))
    app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
    app_telegram.add_handler(CallbackQueryHandler(handle_callback))  # ✅ single unified callback
    app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
    app_telegram.run_polling()
