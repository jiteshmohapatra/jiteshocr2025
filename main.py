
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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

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
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     headers = {'Ocp-Apim-Subscription-Key': AZURE_KEY, 'Content-Type': 'application/octet-stream'}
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


# def extract_limited_fields(text, category):
#     return "\n".join([
#         f"• Amount: {extract_amount(text)}",
#         f"• Date & Time: {extract_datetime(text)}",
#         f"• Transaction ID: {extract_transaction_id(text)}",
#         f"• Person Name: {extract_person_name(text)}",
#         f"• UPI ID: {extract_upi_id(text)}"
#     ])


# def extract_amount(text):
#     match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     match = re.search(r'Transaction\s*ID\s*[:\s]*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     return match.group(1) if match else "Not Found"


# def extract_person_name(text):
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
#     match = re.search(r'Banking Name\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
#     match = re.search(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,})+)\b', text)
#     if match:
#         return match.group(1).strip()
#     return "Not Found"


# def extract_upi_id(text):
#     match = re.search(r'\b[\w.\-]+@[\w]+\b', text)
#     return match.group(0).strip() if match else "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.26:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()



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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR (Free & Open Source)
#     """
#     try:
#         # Open image from bytes
#         image = Image.open(image_stream)
        
#         # Preprocess image for better OCR results
#         # Convert to RGB if needed
#         if image.mode != 'RGB':
#             image = image.convert('RGB')
        
#         # Optional: Enhance image quality
#         from PIL import ImageEnhance
#         # Increase contrast
#         enhancer = ImageEnhance.Contrast(image)
#         image = enhancer.enhance(2)
        
#         # Increase sharpness
#         enhancer = ImageEnhance.Sharpness(image)
#         image = enhancer.enhance(2)
        
#         # Extract text using Tesseract
#         # Using config for better accuracy with receipts
#         custom_config = r'--oem 3 --psm 6'
#         text = pytesseract.image_to_string(image, config=custom_config)
        
#         logging.info("OCR Output:\n%s", text)
#         return text
        
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         return None


# def extract_limited_fields(text, category):
#     return "\n".join([
#         f"• Amount: {extract_amount(text)}",
#         f"• Date & Time: {extract_datetime(text)}",
#         f"• Transaction ID: {extract_transaction_id(text)}",
#         f"• Person Name: {extract_person_name(text)}",
#         f"• UPI ID: {extract_upi_id(text)}"
#     ])


# def extract_amount(text):
#     match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     match = re.search(r'Transaction\s*ID\s*[:\s]*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     return match.group(1) if match else "Not Found"


# def extract_person_name(text):
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
#     match = re.search(r'Banking Name\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
#     match = re.search(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,})+)\b', text)
#     if match:
#         return match.group(1).strip()
#     return "Not Found"


# def extract_upi_id(text):
#     match = re.search(r'\b[\w.\-]+@[\w]+\b', text)
#     return match.group(0).strip() if match else "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()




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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR (Free & Open Source)
#     """
#     try:
#         # Open image from bytes
#         image = Image.open(image_stream)
        
#         # Preprocess image for better OCR results
#         # Convert to RGB if needed
#         if image.mode != 'RGB':
#             image = image.convert('RGB')
        
#         # Optional: Enhance image quality
#         from PIL import ImageEnhance
#         # Increase contrast
#         enhancer = ImageEnhance.Contrast(image)
#         image = enhancer.enhance(2)
        
#         # Increase sharpness
#         enhancer = ImageEnhance.Sharpness(image)
#         image = enhancer.enhance(2)
        
#         # Extract text using Tesseract
#         # Using config for better accuracy with receipts
#         custom_config = r'--oem 3 --psm 6'
#         text = pytesseract.image_to_string(image, config=custom_config)
        
#         logging.info("OCR Output:\n%s", text)
#         return text
        
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         return None


# def extract_limited_fields(text, category):
#     # Extract all fields
#     amount = extract_amount(text)
#     datetime = extract_datetime(text)
#     transaction_id = extract_transaction_id(text)
#     person_name = extract_person_name(text)
#     upi_id = extract_upi_id(text)
    
#     # Log extracted fields for debugging
#     logging.info(f"🔍 Extracted Fields:")
#     logging.info(f"   Amount: {amount}")
#     logging.info(f"   Date & Time: {datetime}")
#     logging.info(f"   Transaction ID: {transaction_id}")
#     logging.info(f"   Person Name: {person_name}")
#     logging.info(f"   UPI ID: {upi_id}")
    
#     return "\n".join([
#         f"• Amount: {amount}",
#         f"• Date & Time: {datetime}",
#         f"• Transaction ID: {transaction_id}",
#         f"• Person Name: {person_name}",
#         f"• UPI ID: {upi_id}"
#     ])


# def extract_amount(text):
#     # Pattern 1: ₹ symbol followed by amount
#     match = re.search(r'₹\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?', text)
#     if match:
#         return match.group(0).strip()
    
#     # Pattern 2: Amount near keywords like "Paid to", standalone large numbers
#     # Look for amounts in common UPI receipt contexts
#     match = re.search(r'(?:Paid to|Amount|Total|Rs\.?|INR)\s*[:\-]?\s*\n?\s*[A-Z\s.]+?\s+(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#     if match:
#         return f"₹{match.group(1).strip()}"
    
#     # Pattern 3: Look for standalone amount with comma formatting (e.g., 17,180 or 1,234.56)
#     # This pattern looks for numbers that are likely to be amounts (with commas)
#     match = re.search(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
#     if match:
#         return f"₹{match.group(1).strip()}"
    
#     # Pattern 4: Simple amount without commas but with decimals
#     match = re.search(r'\b(\d{3,}(?:\.\d{2})?)\b', text)
#     if match:
#         amount = match.group(1).strip()
#         # Only return if it looks like a reasonable amount (not like a year or ID)
#         if len(amount) <= 8:  # Reasonable amount length
#             return f"₹{amount}"
    
#     return "Not Found"


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     # Pattern 1: Standard "Transaction ID" label
#     match = re.search(r'Transaction\s*ID\s*[:\s]*\n?\s*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     # Pattern 2: UPI Reference/UTR number (starts with T or numbers)
#     match = re.search(r'\b(T\d{15,25})\b', text)
#     if match:
#         return match.group(1)
    
#     # Pattern 3: UTR number
#     match = re.search(r'UTR\s*[:\-]?\s*(\d{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     return "Not Found"


# def extract_person_name(text):
#     # Pattern 1: "Paid to" followed by name
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]+?)\s+\d', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
    
#     # Pattern 2: "Banking Name" or "Account Holder"
#     match = re.search(r'(?:Banking Name|Account Holder|Beneficiary)\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip()
    
#     # Pattern 3: Name before UPI ID
#     match = re.search(r'\n([A-Z][A-Z\s.]{5,}?)\s*\n?\s*[\w.\-]+@[\w]+', text)
#     if match:
#         return match.group(1).strip()
    
#     # Pattern 4: Multiple capital words (fallback)
#     match = re.search(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,})+)\b', text)
#     if match:
#         name = match.group(1).strip()
#         # Filter out common non-name patterns
#         if name not in ["TRANSACTION SUCCESSFUL", "PAYMENT DETAILS", "DEBITED FROM"]:
#             return name
    
#     return "Not Found"


# def extract_upi_id(text):
#     # Pattern 1: Standard UPI ID format (username@bankname)
#     match = re.search(r'\b([\w.\-]+@[a-z]+(?:bank|axis|hdfc|icici|paytm|ybl|okicici|oksbi|okhdfcbank|okaxis)?)\b', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip().lower()
    
#     # Pattern 2: Any email-like pattern with @ symbol
#     match = re.search(r'\b([\w.\-]+@[\w]+)\b', text)
#     if match:
#         return match.group(1).strip().lower()
    
#     return "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()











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

# OCR Libraries
import pytesseract
from PIL import Image

# Flask apps
from flask import Flask
from voucher import voucher_app, run_voucher_app, get_last_24h_status

# DB operations
from database import init_db, insert_extracted_receipt, insert_or_update_brochure

from apscheduler.schedulers.background import BackgroundScheduler

# Load environment
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Logging
logging.basicConfig(level=logging.INFO)

# State management
user_images = {}
user_state = {}
CHAT_IDS = [-1003283341507]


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
    """
    Extract text using Tesseract OCR (Free & Open Source)
    """
    try:
        # Open image from bytes
        image = Image.open(image_stream)
        
        # Preprocess image for better OCR results
        # Convert to RGB if needed
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Optional: Enhance image quality
        from PIL import ImageEnhance
        # Increase contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(2)
        
        # Increase sharpness
        enhancer = ImageEnhance.Sharpness(image)
        image = enhancer.enhance(2)
        
        # Extract text using Tesseract
        # Using config for better accuracy with receipts
        custom_config = r'--oem 3 --psm 6'
        text = pytesseract.image_to_string(image, config=custom_config)
        
        logging.info("OCR Output:\n%s", text)
        return text
        
    except Exception as e:
        logging.error(f"OCR Error: {e}")
        return None


def extract_limited_fields(text, category):
    # Extract all fields
    amount = extract_amount(text)
    datetime = extract_datetime(text)
    transaction_id = extract_transaction_id(text)
    person_name = extract_person_name(text)
    upi_id = extract_upi_id(text)
    
    # Log extracted fields for debugging
    logging.info(f"🔍 Extracted Fields:")
    logging.info(f"   Amount: {amount}")
    logging.info(f"   Date & Time: {datetime}")
    logging.info(f"   Transaction ID: {transaction_id}")
    logging.info(f"   Person Name: {person_name}")
    logging.info(f"   UPI ID: {upi_id}")
    
    return "\n".join([
        f"• Amount: {amount}",
        f"• Date & Time: {datetime}",
        f"• Transaction ID: {transaction_id}",
        f"• Person Name: {person_name}",
        f"• UPI ID: {upi_id}"
    ])


def extract_amount(text):
    """
    Extract amount with intelligent filtering to avoid years, IDs, and other numbers
    """
    # List to store all potential amounts with their context scores
    potential_amounts = []
    
    # Pattern 1: ₹ symbol directly followed by amount (HIGHEST PRIORITY)
    matches = re.finditer(r'₹\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)', text)
    for match in matches:
        amount = match.group(1).strip()
        potential_amounts.append((amount, 100, 'rupee_symbol'))  # Score: 100
    
    # Pattern 2: Amount after "Paid to" with name
    match = re.search(r'Paid to\s*\n?\s*[A-Z][A-Z\s.]+?\s+(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
    if match:
        amount = match.group(1).strip()
        potential_amounts.append((amount, 90, 'paid_to'))  # Score: 90
    
    # Pattern 3: Amount near keywords
    keywords = [r'Amount\s*[:\-]?\s*', r'Total\s*[:\-]?\s*', r'Rs\.?\s*', r'INR\s*']
    for keyword in keywords:
        match = re.search(keyword + r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
        if match:
            amount = match.group(1).strip()
            potential_amounts.append((amount, 85, 'keyword'))  # Score: 85
    
    # Pattern 4: Amount near "Debited from" or "Credited to"
    match = re.search(r'(?:Debited from|Credited to|Debited|Credit)\s*.*?(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
    if match:
        amount = match.group(1).strip()
        potential_amounts.append((amount, 80, 'debit_credit'))  # Score: 80
    
    # Pattern 5: Look for comma-formatted numbers (but filter out years and IDs)
    matches = re.finditer(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
    for match in matches:
        amount = match.group(1).strip()
        # Skip if it looks like it's part of a date or year
        context = text[max(0, match.start()-20):min(len(text), match.end()+20)]
        if not is_likely_year_or_id(amount, context):
            potential_amounts.append((amount, 60, 'comma_format'))  # Score: 60
    
    # Pattern 6: Standalone numbers (lowest priority, most filtering)
    matches = re.finditer(r'\b(\d{3,7})(?:\.\d{2})?\b', text)
    for match in matches:
        amount = match.group(0).strip()
        context = text[max(0, match.start()-30):min(len(text), match.end()+30)]
        
        # Heavy filtering for standalone numbers
        if not is_likely_year_or_id(amount, context):
            potential_amounts.append((amount, 40, 'standalone'))  # Score: 40
    
    # Sort by score (highest first) and return the best match
    if potential_amounts:
        potential_amounts.sort(key=lambda x: x[1], reverse=True)
        best_amount = potential_amounts[0][0]
        logging.info(f"💰 Amount candidates: {potential_amounts[:3]}")  # Log top 3 candidates
        return f"₹{best_amount}"
    
    return "Not Found"


# def extract_amount(text):
#     """
#     Extract amount with intelligent filtering to avoid years, IDs,
#     and fix OCR errors where '₹' is misread as '2' before amount.
#     """

#     # --- FIX OCR WRONG DETECTION (IMPORTANT) ---
#     txt = text

#     # Replace standalone 2 before currency amount (OCR bug)
#     txt = re.sub(r'\b2\s*(\d{2,5})', r'\1', txt)

#     # Replace 2,xxx misreads like 2,450 → 450
#     txt = re.sub(r'\b2,(\d{3})', r'\1', txt)

#     # Replace 2.00 or 2.000 misreads (only if not actual small amount)
#     txt = re.sub(r'\b2\.(\d{2})', r'\1', txt)

#     # Replace misread '₹' as '2'
#     txt = re.sub(r'\b2\s*₹', "₹", txt)
#     txt = re.sub(r'₹\s*₹', "₹", txt)

#     # Replace other currency symbols
#     txt = txt.replace("Rs.", "₹").replace("Rs", "₹").replace("INR", "₹")

#     # Use cleaned text forward
#     text = txt
#     # ----------------------------------------------

#     potential_amounts = []

#     # Pattern 1: ₹ symbol
#     matches = re.finditer(r'₹\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         potential_amounts.append((amount, 100, 'rupee_symbol'))

#     # Pattern 2: Paid to
#     match = re.search(r'Paid to\s*\n?\s*[A-Z][A-Z\s.]+?\s+(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#     if match:
#         amount = match.group(1).strip()
#         potential_amounts.append((amount, 90, 'paid_to'))

#     # Pattern 3: keyword-based
#     keywords = [r'Amount\s*[:\-]?\s*', r'Total\s*[:\-]?\s*', r'₹\s*']
#     for keyword in keywords:
#         match = re.search(keyword + r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#         if match:
#             amount = match.group(1).strip()
#             potential_amounts.append((amount, 85, 'keyword'))

#     # Pattern 4: debit/credit area
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit)\s*.*?(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)',
#                       text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         potential_amounts.append((amount, 80, 'debit_credit'))

#     # Pattern 5: comma format
#     matches = re.finditer(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         context = text[max(0, match.start() - 20):min(len(text), match.end() + 20)]
#         if not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 60, 'comma_format'))

#     # Pattern 6: standalone numbers
#     matches = re.finditer(r'\b(\d{3,7})(?:\.\d{2})?\b', text)
#     for match in matches:
#         amount = match.group(0).strip()
#         context = text[max(0, match.start() - 30):min(len(text), match.end() + 30)]
#         if not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 40, 'standalone'))

#     if potential_amounts:
#         potential_amounts.sort(key=lambda x: x[1], reverse=True)
#         best_amount = potential_amounts[0][0]
#         logging.info(f"💰 Amount candidates: {potential_amounts[:3]}")
#         return f"₹{best_amount}"

#     return "Not Found"



def is_likely_year_or_id(amount_str, context):
    """
    Check if a number is likely a year, transaction ID, or other non-amount number
    """
    # Remove commas and decimals for checking
    clean_amount = amount_str.replace(',', '').replace('.', '').strip()
    
    # Check if it's a year (2020-2030 range)
    if len(clean_amount) == 4 and 2020 <= int(clean_amount) <= 2030:
        return True
    
    # Check if context suggests it's a date
    date_keywords = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
                     'January', 'February', 'March', 'April', 'June', 'July', 'August', 'September', 
                     'October', 'November', 'December', 'on ', '/', '-']
    if any(keyword in context for keyword in date_keywords):
        return True
    
    # Check if it's part of a transaction ID or UTR
    if re.search(r'(?:Transaction|ID|UTR|Reference|Ref)', context, re.IGNORECASE):
        return True
    
    # Check if it's an account number (usually has X's around it)
    if 'XXX' in context or 'xxx' in context:
        # But check if there's also an amount indicator nearby
        if not re.search(r'(?:₹|Rs|Amount|Total|Paid)', context, re.IGNORECASE):
            return True
    
    # If amount is too small (less than 10) or looks like a single digit with decimals
    try:
        numeric_value = float(clean_amount)
        if numeric_value < 10:
            return True
    except:
        pass
    
    return False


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
    # Pattern 1: Standard "Transaction ID" label
    match = re.search(r'Transaction\s*ID\s*[:\s]*\n?\s*([A-Z0-9]{12,})', text, re.IGNORECASE)
    if match:
        return match.group(1)
    
    # Pattern 2: UPI Reference/UTR number (starts with T or numbers)
    match = re.search(r'\b(T\d{15,25})\b', text)
    if match:
        return match.group(1)
    
    # Pattern 3: UTR number
    match = re.search(r'UTR\s*[:\-]?\s*(\d{12,})', text, re.IGNORECASE)
    if match:
        return match.group(1)
    
    return "Not Found"


def extract_person_name(text):
    # Pattern 1: "Paid to" followed by name (most reliable)
    match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]+?)\s+(?:\d|₹)', text, re.IGNORECASE)
    if match:
        name = match.group(1).strip()
        return clean_name(name)
    
    # Pattern 2: "To" followed by name and UPI ID
    match = re.search(r'\bTo\s*[:\-]?\s*([A-Z][A-Z\s.]{4,}?)\s*\*', text, re.IGNORECASE)
    if match:
        name = match.group(1).strip()
        return clean_name(name)
    
    # Pattern 3: Name before UPI ID (on separate lines)
    match = re.search(r'\n([A-Z][A-Z\s.]{5,}?)\s*\n\s*[\w.\-]+@[\w]+', text)
    if match:
        name = match.group(1).strip()
        return clean_name(name)
    
    # Pattern 4: "Banking Name" or "Account Holder"
    match = re.search(r'(?:Banking Name|Account Holder|Beneficiary|Receiver)\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
    if match:
        name = match.group(1).strip()
        return clean_name(name)
    
    # Pattern 5: Multiple capital words (fallback, with filtering)
    matches = re.finditer(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,}){1,3})\b', text)
    for match in matches:
        name = match.group(1).strip()
        # Filter out common non-name patterns
        excluded_patterns = [
            "TRANSACTION SUCCESSFUL", "PAYMENT DETAILS", "DEBITED FROM",
            "CREDITED TO", "GOOGLE PAY", "PHONE PE", "PAYTM", "UPI",
            "PAYMENT METHOD", "SENT TO", "RECEIVED FROM"
        ]
        if not any(excluded in name.upper() for excluded in excluded_patterns):
            return clean_name(name)
    
    return "Not Found"


def clean_name(name):
    """Remove extra spaces and common noise from extracted names"""
    # Remove multiple spaces
    name = re.sub(r'\s+', ' ', name)
    # Remove trailing dots and spaces
    name = name.strip('. ')
    # Remove common OCR artifacts
    name = re.sub(r'\s*\*\s*', ' ', name)
    return name.strip()


def extract_upi_id(text):
    # Pattern 1: Standard UPI ID format (username@bankname)
    match = re.search(r'\b([\w.\-]+@[a-z]+(?:bank|axis|hdfc|icici|paytm|ybl|okicici|oksbi|okhdfcbank|okaxis)?)\b', text, re.IGNORECASE)
    if match:
        return match.group(1).strip().lower()
    
    # Pattern 2: Any email-like pattern with @ symbol
    match = re.search(r'\b([\w.\-]+@[\w]+)\b', text)
    if match:
        return match.group(1).strip().lower()
    
    return "Not Found"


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
            link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR (Free & Open Source)
#     """
#     try:
#         # Open image from bytes
#         image = Image.open(image_stream)
        
#         # Preprocess image for better OCR results
#         # Convert to RGB if needed
#         if image.mode != 'RGB':
#             image = image.convert('RGB')
        
#         # Optional: Enhance image quality
#         from PIL import ImageEnhance
#         # Increase contrast
#         enhancer = ImageEnhance.Contrast(image)
#         image = enhancer.enhance(5)
        
#         # Increase sharpness
#         enhancer = ImageEnhance.Sharpness(image)
#         image = enhancer.enhance(5)
        
#         # Extract text using Tesseract
#         # Using config for better accuracy with receipts
#         custom_config = r'--oem 3 --psm 6'
#         text = pytesseract.image_to_string(image, config=custom_config)
        
#         logging.info("OCR Output:\n%s", text)
#         return text
        
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         return None


# def extract_limited_fields(text, category):
#     # Extract all fields
#     amount = extract_amount(text)
#     datetime = extract_datetime(text)
#     transaction_id = extract_transaction_id(text)
#     person_name = extract_person_name(text)
#     upi_id = extract_upi_id(text)
    
#     # Log extracted fields for debugging
#     logging.info(f"🔍 Extracted Fields:")
#     logging.info(f"   Amount: {amount}")
#     logging.info(f"   Date & Time: {datetime}")
#     logging.info(f"   Transaction ID: {transaction_id}")
#     logging.info(f"   Person Name: {person_name}")
#     logging.info(f"   UPI ID: {upi_id}")
    
#     return "\n".join([
#         f"• Amount: {amount}",
#         f"• Date & Time: {datetime}",
#         f"• Transaction ID: {transaction_id}",
#         f"• Person Name: {person_name}",
#         f"• UPI ID: {upi_id}"
#     ])


# def extract_amount(text):
#     """
#     Extract amount with intelligent filtering to avoid years, IDs, and other numbers
#     """
#     # List to store all potential amounts with their context scores
#     potential_amounts = []
    
#     # Pattern 1: ₹ symbol directly followed by amount (HIGHEST PRIORITY)
#     matches = re.finditer(r'₹\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 100, 'rupee_symbol'))  # Score: 100
    
#     # Pattern 2: Amount after "Paid to" with name (must be reasonable amount, at least 2 digits)
#     match = re.search(r'Paid to\s*\n?\s*[A-Z][A-Z\s.\d]+?\s+(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 90, 'paid_to'))  # Score: 90
    
#     # Pattern 3: Amount near keywords
#     keywords = [r'Amount\s*[:\-]?\s*', r'Total\s*[:\-]?\s*', r'Rs\.?\s*', r'INR\s*']
#     for keyword in keywords:
#         match = re.search(keyword + r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#         if match:
#             amount = match.group(1).strip()
#             if is_valid_amount(amount):
#                 potential_amounts.append((amount, 85, 'keyword'))  # Score: 85
    
#     # Pattern 4: Amount near "Debited from" or "Credited to" (on same or next line)
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit).*?(?:XXXX|xxxx)\w*\s+(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 88, 'account_amount'))  # Score: 88 (high priority)
    
#     # Pattern 5: General debit/credit pattern
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit)\s*.*?(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 80, 'debit_credit'))  # Score: 80
    
#     # Pattern 6: Look for comma-formatted numbers (but filter out years and IDs)
#     matches = re.finditer(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         context = text[max(0, match.start()-20):min(len(text), match.end()+20)]
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 60, 'comma_format'))  # Score: 60
    
#     # Pattern 7: Standalone 3+ digit numbers (lowest priority, most filtering)
#     matches = re.finditer(r'\b(\d{3,7})(?:\.\d{2})?\b', text)
#     for match in matches:
#         amount = match.group(0).strip()
#         context = text[max(0, match.start()-30):min(len(text), match.end()+30)]
        
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 40, 'standalone'))  # Score: 40
    
#     # Filter and sort by score (highest first)
#     if potential_amounts:
#         potential_amounts.sort(key=lambda x: x[1], reverse=True)
#         logging.info(f"💰 Amount candidates: {potential_amounts[:5]}")  # Log top 5 candidates
#         best_amount = potential_amounts[0][0]
#         return f"₹{best_amount}"
    
#     return "Not Found"


# def is_valid_amount(amount_str):
#     """
#     Validate if extracted amount is reasonable (at least ₹10)
#     """
#     try:
#         # Remove commas and convert to float
#         clean_amount = amount_str.replace(',', '')
#         numeric_value = float(clean_amount)
        
#         # Amount should be at least ₹10 and not more than ₹10,00,00,000 (10 crores)
#         if numeric_value >= 10 and numeric_value <= 100000000:
#             return True
#         return False
#     except:
#         return False


# def is_likely_year_or_id(amount_str, context):
#     """
#     Check if a number is likely a year, transaction ID, or other non-amount number
#     """
#     # Remove commas and decimals for checking
#     clean_amount = amount_str.replace(',', '').replace('.', '').strip()
    
#     # Check if amount is too small (single digit or less than 10)
#     try:
#         numeric_value = int(clean_amount.split('.')[0])  # Get integer part
#         if numeric_value < 10:
#             return True
#     except:
#         pass
    
#     # Check if it's a year (2020-2030 range)
#     if len(clean_amount) == 4 and 2020 <= int(clean_amount) <= 2030:
#         return True
    
#     # Check if context suggests it's a date
#     date_keywords = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
#                      'January', 'February', 'March', 'April', 'June', 'July', 'August', 'September', 
#                      'October', 'November', 'December', 'on ', '/', '-', ':', 'AM', 'PM']
#     if any(keyword in context for keyword in date_keywords):
#         return True
    
#     # Check if it's part of a transaction ID or UTR
#     if re.search(r'(?:Transaction|ID|UTR|Reference|Ref|T\d)', context, re.IGNORECASE):
#         return True
    
#     # Check if it's an account number (usually has X's around it)
#     if 'XXX' in context or 'xxx' in context:
#         # But check if there's also an amount indicator nearby
#         if not re.search(r'(?:₹|Rs|Amount|Total|Paid)', context, re.IGNORECASE):
#             return True
    
#     # Check if it's part of a phone number or UPI ID
#     if re.search(r'[@\+]', context) or 'phone' in context.lower():
#         return True
    
#     return False


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     # Pattern 1: Standard "Transaction ID" label
#     match = re.search(r'Transaction\s*ID\s*[:\s]*\n?\s*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     # Pattern 2: UPI Reference/UTR number (starts with T or numbers)
#     match = re.search(r'\b(T\d{15,25})\b', text)
#     if match:
#         return match.group(1)
    
#     # Pattern 3: UTR number
#     match = re.search(r'UTR\s*[:\-]?\s*(\d{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     return "Not Found"


# def extract_person_name(text):
#     # Pattern 1: "Paid to" followed by name (most reliable)
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]+?)\s+(?:\d|₹)', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 2: "To" followed by name and UPI ID
#     match = re.search(r'\bTo\s*[:\-]?\s*([A-Z][A-Z\s.]{4,}?)\s*\*', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 3: Name before UPI ID (on separate lines)
#     match = re.search(r'\n([A-Z][A-Z\s.]{5,}?)\s*\n\s*[\w.\-]+@[\w]+', text)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 4: "Banking Name" or "Account Holder"
#     match = re.search(r'(?:Banking Name|Account Holder|Beneficiary|Receiver)\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 5: Multiple capital words (fallback, with filtering)
#     matches = re.finditer(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,}){1,3})\b', text)
#     for match in matches:
#         name = match.group(1).strip()
#         # Filter out common non-name patterns
#         excluded_patterns = [
#             "TRANSACTION SUCCESSFUL", "PAYMENT DETAILS", "DEBITED FROM",
#             "CREDITED TO", "GOOGLE PAY", "PHONE PE", "PAYTM", "UPI",
#             "PAYMENT METHOD", "SENT TO", "RECEIVED FROM"
#         ]
#         if not any(excluded in name.upper() for excluded in excluded_patterns):
#             return clean_name(name)
    
#     return "Not Found"


# def clean_name(name):
#     """Remove extra spaces and common noise from extracted names"""
#     # Remove multiple spaces
#     name = re.sub(r'\s+', ' ', name)
#     # Remove trailing dots and spaces
#     name = name.strip('. ')
#     # Remove common OCR artifacts
#     name = re.sub(r'\s*\*\s*', ' ', name)
#     return name.strip()


# def extract_upi_id(text):
#     # Pattern 1: Standard UPI ID format (username@bankname)
#     match = re.search(r'\b([\w.\-]+@[a-z]+(?:bank|axis|hdfc|icici|paytm|ybl|okicici|oksbi|okhdfcbank|okaxis)?)\b', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip().lower()
    
#     # Pattern 2: Any email-like pattern with @ symbol
#     match = re.search(r'\b([\w.\-]+@[\w]+)\b', text)
#     if match:
#         return match.group(1).strip().lower()
    
#     return "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()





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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR with improved preprocessing.
#     Returns a string (possibly empty) rather than None.
#     """
#     try:
#         image = Image.open(image_stream)

#         # Convert to RGB
#         if image.mode != 'RGB':
#             image = image.convert('RGB')

#         # Moderate resize (helps small images)
#         max_dim = max(image.size)
#         if max_dim < 2000:
#             image = image.resize((int(image.width * 1.4), int(image.height * 1.4)), Image.LANCZOS)

#         # Enhance (use moderate multipliers to avoid hallucination)
#         from PIL import ImageEnhance, ImageFilter
#         image = ImageEnhance.Contrast(image).enhance(1.6)
#         image = ImageEnhance.Sharpness(image).enhance(1.6)
#         image = image.filter(ImageFilter.MedianFilter(size=3))

#         # Tesseract config; psm 6 is good for receipts with blocks of text
#         custom_config = r'--oem 3 --psm 6'
#         text = pytesseract.image_to_string(image, config=custom_config)

#         logging.info("OCR Output length=%d", len(text or ""))
#         logging.debug("OCR Output:\n%s", text)
#         return text or ""
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         return ""


# def extract_limited_fields(text, category):
#     # Extract all fields using the improved extractors
#     amount = extract_amount(text)
#     datetime = extract_datetime(text)
#     transaction_id = extract_transaction_id(text)
#     person_name = extract_person_name(text)
#     upi_id = extract_upi_id(text)

#     # Log extracted fields for debugging
#     logging.info("🔍 Extracted Fields: Amount=%s | DateTime=%s | TransactionID=%s | Person=%s | UPI=%s",
#                  amount, datetime, transaction_id, person_name, upi_id)

#     return "\n".join([
#         f"• Amount: {amount}",
#         f"• Date & Time: {datetime}",
#         f"• Transaction ID: {transaction_id}",
#         f"• Person Name: {person_name}",
#         f"• UPI ID: {upi_id}"
#     ])


# def is_valid_amount(amount_str):
#     """
#     Return True if the number string looks like a reasonable amount (>=10 and <=100,000,000).
#     amount_str may contain commas.
#     """
#     try:
#         clean_amount = amount_str.replace(',', '').strip()
#         numeric_value = float(clean_amount)
#         return 10 <= numeric_value <= 100000000
#     except Exception:
#         return False


# def is_likely_year_or_id(amount_str, context):
#     """
#     Heuristics to avoid picking years/UTR/txn IDs as amounts.
#     """
#     clean_amount = amount_str.replace(',', '').replace('.', '').strip()
#     if not clean_amount.isdigit():
#         return False
#     # year-like
#     if len(clean_amount) == 4 and 1900 <= int(clean_amount) <= 2100:
#         return True
#     # context words that indicate not an amount
#     if re.search(r'(utr|transaction|ref|id|txn|upi|transaction id)', context, re.IGNORECASE):
#         return True
#     try:
#         v = int(clean_amount)
#         if v < 10:
#             return True
#     except Exception:
#         pass
#     return False


# def extract_amount(text):
#     text = text or ""
#     # 1) Direct ₹ symbol
#     m = re.search(r'₹\s*([\d,]{1,15}(?:\.\d{1,2})?)', text)
#     if m:
#         val = m.group(1).replace(',', '')
#         try:
#             fv = float(val)
#             if fv.is_integer():
#                 return f"₹{int(fv)}"
#             return f"₹{fv:.2f}".rstrip('0').rstrip('.')
#         except:
#             return f"₹{m.group(1)}"

#     # 2) Worded amount: "Rupees One Thousand..." -> try convert to number
#     m = re.search(r'Rupees\s+([A-Za-z\s-]+?)\s+Only', text, re.IGNORECASE)
#     if m:
#         words = m.group(1).strip()
#         try:
#             num = w2n.word_to_num(words.lower())
#             if float(num).is_integer():
#                 return f"₹{int(num)}"
#             return f"₹{float(num):.2f}"
#         except Exception:
#             return f"Rupees {words} Only"

#     # 3) After keywords: Amount / Total / INR / Rs.
#     m = re.search(r'(?:Amount|Total|INR|Rs\.?|Value)[:\-\s]*([\d,]{2,15}(?:\.\d{1,2})?)', text, re.IGNORECASE)
#     if m:
#         val = m.group(1).replace(',', '')
#         try:
#             fv = float(val)
#             if fv.is_integer():
#                 return f"₹{int(fv)}"
#             return f"₹{fv:.2f}".rstrip('0').rstrip('.')
#         except:
#             return f"₹{m.group(1)}"

#     # 4) Comma formatted numbers fallback (e.g., 1,490 or 750)
#     # This regex tries to pick numbers with commas first then plain 3-7 digit numbers.
#     m = re.search(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\b\d{3,7}(?:\.\d{1,2})?)\b', text)
#     if m:
#         candidate = m.group(1).replace(',', '')
#         context = text[max(0, m.start()-30):m.end()+30]
#         if is_valid_amount(candidate) and not is_likely_year_or_id(candidate, context):
#             try:
#                 fv = float(candidate)
#                 if fv.is_integer():
#                     return f"₹{int(fv)}"
#                 return f"₹{fv:.2f}"
#             except:
#                 return f"₹{m.group(1)}"

#     return "Not Found"


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     text = text or ""
#     # 1) T-prefixed PhonePe style
#     m = re.search(r'\b(T\d{8,30})\b', text)
#     if m:
#         return m.group(1)

#     # 2) "Transaction ID: <alnum>"
#     m = re.search(r'Transaction\s*ID\s*[:\-\s]*([A-Z0-9\-]{6,60})', text, re.IGNORECASE)
#     if m:
#         return m.group(1).strip()

#     # 3) UTR: <digits>
#     m = re.search(r'UTR\s*[:\-]?\s*(\d{6,30})', text, re.IGNORECASE)
#     if m:
#         return m.group(1).strip()

#     # 4) UPI Ref. No or UPI Ref
#     m = re.search(r'UPI\s*(?:Ref\.?|Ref)\.?\s*No[:\s\-]*([0-9]{4,30})', text, re.IGNORECASE)
#     if m:
#         return m.group(1).strip()

#     # 5) fallback: any long numeric token
#     m = re.search(r'\b(\d{8,30})\b', text)
#     if m and not is_likely_year_or_id(m.group(1), text):
#         return m.group(1)

#     return "Not Found"


# def clean_name(name):
#     """Normalize and remove noise from a name string"""
#     if not name:
#         return ""
#     name = re.sub(r'\s+', ' ', name).strip()
#     name = name.strip(':.')
#     # Remove trailing non-letter noise
#     name = re.sub(r'[^A-Za-z0-9 &\.\-]', '', name)
#     return name.strip()


# def extract_person_name(text):
#     text = text or ""
#     # 1) 'Paid to' (common in PhonePe)
#     m = re.search(r'Paid\s+to\s*[:\-\s]*([A-Z][A-Za-z\s\.\-&]{1,80})', text, re.IGNORECASE)
#     if m:
#         return clean_name(m.group(1))

#     # 2) 'To:' block (common in Paytm)
#     m = re.search(r'\bTo\s*[:\-\s]*([A-Z][A-Za-z\s\.\-&]{1,80})', text, re.IGNORECASE)
#     if m:
#         return clean_name(m.group(1))

#     # 3) 'Verified Name:' (Paytm)
#     m = re.search(r'Verified\s+Name\s*[:\-\s]*([A-Za-z][A-Za-z\s\.\-&]{1,80})', text, re.IGNORECASE)
#     if m:
#         return clean_name(m.group(1))

#     # 4) 'Banking Name:' or 'Account Holder:'
#     m = re.search(r'(?:Banking\s+Name|Account\s+Holder|Beneficiary)\s*[:\-\s]*([A-Z][A-Z\s\.\-&]{1,80})', text, re.IGNORECASE)
#     if m:
#         return clean_name(m.group(1))

#     # 5) fallback: capitalized line
#     caps = re.findall(r'\n([A-Z][A-Z\s\.]{3,80})\n', text)
#     for c in caps:
#         if not any(x in c for x in ("TRANSACTION", "PAYMENT", "DEBITED", "CREDITED")):
#             return clean_name(c)
#     return "Not Found"


# def extract_upi_id(text):
#     # Standard UPI id format (username@bank)
#     m = re.search(r'\b([A-Za-z0-9._\-]+@[A-Za-z0-9._\-]+)\b', text)
#     if m:
#         return m.group(1).lower()
#     return "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()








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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR with advanced preprocessing
#     """
#     try:
#         # Open image from bytes
#         image = Image.open(image_stream)
        
#         # Convert to RGB if needed
#         if image.mode != 'RGB':
#             image = image.convert('RGB')
        
#         # Convert PIL Image to numpy array for OpenCV processing
#         import numpy as np
#         image_np = np.array(image)
        
#         # Convert to grayscale
#         import cv2
#         gray = cv2.cvtColor(image_np, cv2.COLOR_RGB2GRAY)
        
#         # Apply adaptive thresholding for better text detection
#         gray = cv2.adaptiveThreshold(
#             gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
#         )
        
#         # Denoise
#         gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
#         # Optional: Dilate to make text more prominent
#         kernel = np.ones((1, 1), np.uint8)
#         gray = cv2.dilate(gray, kernel, iterations=1)
        
#         # Convert back to PIL Image
#         processed_image = Image.fromarray(gray)
        
#         # Extract text using Tesseract with optimal config for receipts
#         # --oem 3: Use default OCR Engine Mode (LSTM)
#         # --psm 6: Assume a single uniform block of text
#         custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
#         text = pytesseract.image_to_string(processed_image, config=custom_config)
        
#         # Also try without preprocessing for comparison
#         text_original = pytesseract.image_to_string(image, config=custom_config)
        
#         # Use whichever gives more text (usually preprocessed is better)
#         if len(text_original) > len(text):
#             text = text_original
#             logging.info("📄 Using original image OCR (better result)")
#         else:
#             logging.info("📄 Using preprocessed image OCR (better result)")
        
#         logging.info("OCR Output:\n%s", text)
#         return text
        
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         # Fallback: Try basic OCR without preprocessing
#         try:
#             image = Image.open(image_stream)
#             text = pytesseract.image_to_string(image)
#             logging.info("OCR Output (fallback):\n%s", text)
#             return text
#         except:
#             return None


# def extract_limited_fields(text, category):
#     # Extract all fields
#     amount = extract_amount(text)
#     datetime = extract_datetime(text)
#     transaction_id = extract_transaction_id(text)
#     person_name = extract_person_name(text)
#     upi_id = extract_upi_id(text)
    
#     # Log extracted fields for debugging
#     logging.info(f"🔍 Extracted Fields:")
#     logging.info(f"   Amount: {amount}")
#     logging.info(f"   Date & Time: {datetime}")
#     logging.info(f"   Transaction ID: {transaction_id}")
#     logging.info(f"   Person Name: {person_name}")
#     logging.info(f"   UPI ID: {upi_id}")
    
#     return "\n".join([
#         f"• Amount: {amount}",
#         f"• Date & Time: {datetime}",
#         f"• Transaction ID: {transaction_id}",
#         f"• Person Name: {person_name}",
#         f"• UPI ID: {upi_id}"
#     ])


# def extract_amount(text):
#     """
#     Extract amount with intelligent filtering to avoid years, IDs, and other numbers
#     """
#     # List to store all potential amounts with their context scores
#     potential_amounts = []
    
#     # Pattern 1: ₹ symbol directly followed by amount (HIGHEST PRIORITY)
#     matches = re.finditer(r'₹\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 100, 'rupee_symbol'))  # Score: 100
    
#     # Pattern 2: Amount after "Paid to" with name (must be reasonable amount, at least 2 digits)
#     match = re.search(r'Paid to\s*\n?\s*[A-Z][A-Z\s.\d]+?\s+(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 90, 'paid_to'))  # Score: 90
    
#     # Pattern 3: Amount near keywords
#     keywords = [r'Amount\s*[:\-]?\s*', r'Total\s*[:\-]?\s*', r'Rs\.?\s*', r'INR\s*']
#     for keyword in keywords:
#         match = re.search(keyword + r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#         if match:
#             amount = match.group(1).strip()
#             if is_valid_amount(amount):
#                 potential_amounts.append((amount, 85, 'keyword'))  # Score: 85
    
#     # Pattern 4: Amount near "Debited from" or "Credited to" (on same or next line)
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit).*?(?:XXXX|xxxx)\w*\s+(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 88, 'account_amount'))  # Score: 88 (high priority)
    
#     # Pattern 5: General debit/credit pattern
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit)\s*.*?(\d{2,}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 80, 'debit_credit'))  # Score: 80
    
#     # Pattern 6: Look for comma-formatted numbers (but filter out years and IDs)
#     matches = re.finditer(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         context = text[max(0, match.start()-20):min(len(text), match.end()+20)]
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 60, 'comma_format'))  # Score: 60
    
#     # Pattern 7: Standalone 3+ digit numbers (lowest priority, most filtering)
#     matches = re.finditer(r'\b(\d{3,7})(?:\.\d{2})?\b', text)
#     for match in matches:
#         amount = match.group(0).strip()
#         context = text[max(0, match.start()-30):min(len(text), match.end()+30)]
        
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 40, 'standalone'))  # Score: 40
    
#     # Filter and sort by score (highest first)
#     if potential_amounts:
#         potential_amounts.sort(key=lambda x: x[1], reverse=True)
#         logging.info(f"💰 Amount candidates: {potential_amounts[:5]}")  # Log top 5 candidates
#         best_amount = potential_amounts[0][0]
#         return f"₹{best_amount}"
    
#     return "Not Found"


# def is_valid_amount(amount_str):
#     """
#     Validate if extracted amount is reasonable (at least ₹10)
#     """
#     try:
#         # Remove commas and convert to float
#         clean_amount = amount_str.replace(',', '')
#         numeric_value = float(clean_amount)
        
#         # Amount should be at least ₹10 and not more than ₹10,00,00,000 (10 crores)
#         if numeric_value >= 10 and numeric_value <= 100000000:
#             return True
#         return False
#     except:
#         return False


# def is_likely_year_or_id(amount_str, context):
#     """
#     Check if a number is likely a year, transaction ID, or other non-amount number
#     """
#     # Remove commas and decimals for checking
#     clean_amount = amount_str.replace(',', '').replace('.', '').strip()
    
#     # Check if amount is too small (single digit or less than 10)
#     try:
#         numeric_value = int(clean_amount.split('.')[0])  # Get integer part
#         if numeric_value < 10:
#             return True
#     except:
#         pass
    
#     # Check if it's a year (2020-2030 range)
#     if len(clean_amount) == 4 and 2020 <= int(clean_amount) <= 2030:
#         return True
    
#     # Check if context suggests it's a date
#     date_keywords = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
#                      'January', 'February', 'March', 'April', 'June', 'July', 'August', 'September', 
#                      'October', 'November', 'December', 'on ', '/', '-', ':', 'AM', 'PM']
#     if any(keyword in context for keyword in date_keywords):
#         return True
    
#     # Check if it's part of a transaction ID or UTR
#     if re.search(r'(?:Transaction|ID|UTR|Reference|Ref|T\d)', context, re.IGNORECASE):
#         return True
    
#     # Check if it's an account number (usually has X's around it)
#     if 'XXX' in context or 'xxx' in context:
#         # But check if there's also an amount indicator nearby
#         if not re.search(r'(?:₹|Rs|Amount|Total|Paid)', context, re.IGNORECASE):
#             return True
    
#     # Check if it's part of a phone number or UPI ID
#     if re.search(r'[@\+]', context) or 'phone' in context.lower():
#         return True
    
#     return False


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     # Pattern 1: Standard "Transaction ID" label
#     match = re.search(r'Transaction\s*ID\s*[:\s]*\n?\s*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     # Pattern 2: UPI Reference/UTR number (starts with T or numbers)
#     match = re.search(r'\b(T\d{15,25})\b', text)
#     if match:
#         return match.group(1)
    
#     # Pattern 3: UTR number
#     match = re.search(r'UTR\s*[:\-]?\s*(\d{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     return "Not Found"


# def extract_person_name(text):
#     # Pattern 1: "Paid to" followed by name (most reliable)
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]+?)\s+(?:\d|₹)', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 2: "To" followed by name and UPI ID
#     match = re.search(r'\bTo\s*[:\-]?\s*([A-Z][A-Z\s.]{4,}?)\s*\*', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 3: Name before UPI ID (on separate lines)
#     match = re.search(r'\n([A-Z][A-Z\s.]{5,}?)\s*\n\s*[\w.\-]+@[\w]+', text)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 4: "Banking Name" or "Account Holder"
#     match = re.search(r'(?:Banking Name|Account Holder|Beneficiary|Receiver)\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 5: Multiple capital words (fallback, with filtering)
#     matches = re.finditer(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,}){1,3})\b', text)
#     for match in matches:
#         name = match.group(1).strip()
#         # Filter out common non-name patterns
#         excluded_patterns = [
#             "TRANSACTION SUCCESSFUL", "PAYMENT DETAILS", "DEBITED FROM",
#             "CREDITED TO", "GOOGLE PAY", "PHONE PE", "PAYTM", "UPI",
#             "PAYMENT METHOD", "SENT TO", "RECEIVED FROM"
#         ]
#         if not any(excluded in name.upper() for excluded in excluded_patterns):
#             return clean_name(name)
    
#     return "Not Found"


# def clean_name(name):
#     """Remove extra spaces and common noise from extracted names"""
#     # Remove multiple spaces
#     name = re.sub(r'\s+', ' ', name)
#     # Remove trailing dots and spaces
#     name = name.strip('. ')
#     # Remove common OCR artifacts
#     name = re.sub(r'\s*\*\s*', ' ', name)
#     return name.strip()


# def extract_upi_id(text):
#     # Pattern 1: Standard UPI ID format (username@bankname)
#     match = re.search(r'\b([\w.\-]+@[a-z]+(?:bank|axis|hdfc|icici|paytm|ybl|okicici|oksbi|okhdfcbank|okaxis)?)\b', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip().lower()
    
#     # Pattern 2: Any email-like pattern with @ symbol
#     match = re.search(r'\b([\w.\-]+@[\w]+)\b', text)
#     if match:
#         return match.group(1).strip().lower()
    
#     return "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()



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

# from telegram import (
#     Update,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     ReplyKeyboardMarkup,
#     ReplyKeyboardRemove,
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

# # OCR Libraries
# import pytesseract
# from PIL import Image

# # Flask apps
# from flask import Flask
# from voucher import voucher_app, run_voucher_app, get_last_24h_status

# # DB operations
# from database import init_db, insert_extracted_receipt, insert_or_update_brochure

# from apscheduler.schedulers.background import BackgroundScheduler

# # Load environment
# load_dotenv()
# BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# # Logging
# logging.basicConfig(level=logging.INFO)

# # State management
# user_images = {}
# user_state = {}
# CHAT_IDS = [-1003283341507]


# # ---------- Keyboards ----------
# def main_category_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("💳 UPI", callback_data="upi")],
#         [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
#         [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
#     ])


# def upi_subtype_keyboard():
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
#          InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
#          InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
#          InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
#     ])


# def retry_keyboard(callback_data):
#     return InlineKeyboardMarkup([
#         [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
#     ])


# # ---------- Handlers ----------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     keyboard = [["start"]]
#     reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
#     await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


# async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     try:
#         await update.message.reply_text("🖼️ Image received.", reply_markup=ReplyKeyboardRemove())
#         user_id = update.message.from_user.id
#         photo = update.message.photo[-1]
#         file_id = photo.file_id
#         context.user_data["last_file_id"] = file_id
#         file = await context.bot.get_file(file_id)
#         file_bytes = await file.download_as_bytearray()
#         user_images[user_id] = file_bytes
#         user_state[user_id] = {"stage": "main_category"}
#         await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#     except Exception as e:
#         logging.error(f"Image error: {e}")
#         await update.message.reply_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# # ---------- OCR & Parsing ----------
# def extract_text_from_image(image_stream):
#     """
#     Extract text using Tesseract OCR with advanced preprocessing
#     """
#     try:
#         # Open image from bytes
#         image = Image.open(image_stream)
        
#         # Convert to RGB if needed
#         if image.mode != 'RGB':
#             image = image.convert('RGB')
        
#         # Convert PIL Image to numpy array for OpenCV processing
#         import numpy as np
#         image_np = np.array(image)
        
#         # Convert to grayscale
#         import cv2
#         gray = cv2.cvtColor(image_np, cv2.COLOR_RGB2GRAY)
        
#         # Apply adaptive thresholding for better text detection
#         gray = cv2.adaptiveThreshold(
#             gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
#         )
        
#         # Denoise
#         gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
#         # Optional: Dilate to make text more prominent
#         kernel = np.ones((1, 1), np.uint8)
#         gray = cv2.dilate(gray, kernel, iterations=1)
        
#         # Convert back to PIL Image
#         processed_image = Image.fromarray(gray)
        
#         # Extract text using Tesseract with optimal config for receipts
#         # --oem 3: Use default OCR Engine Mode (LSTM)
#         # --psm 6: Assume a single uniform block of text
#         custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
#         text = pytesseract.image_to_string(processed_image, config=custom_config)
        
#         # Also try without preprocessing for comparison
#         text_original = pytesseract.image_to_string(image, config=custom_config)
        
#         # Use whichever gives more text (usually preprocessed is better)
#         if len(text_original) > len(text):
#             text = text_original
#             logging.info("📄 Using original image OCR (better result)")
#         else:
#             logging.info("📄 Using preprocessed image OCR (better result)")
        
#         logging.info("OCR Output:\n%s", text)
#         return text
        
#     except Exception as e:
#         logging.error(f"OCR Error: {e}")
#         # Fallback: Try basic OCR without preprocessing
#         try:
#             image = Image.open(image_stream)
#             text = pytesseract.image_to_string(image)
#             logging.info("OCR Output (fallback):\n%s", text)
#             return text
#         except:
#             return None


# def extract_limited_fields(text, category):
#     # Extract all fields
#     amount = extract_amount(text)
#     datetime = extract_datetime(text)
#     transaction_id = extract_transaction_id(text)
#     person_name = extract_person_name(text)
#     upi_id = extract_upi_id(text)
    
#     # Log extracted fields for debugging
#     logging.info(f"🔍 Extracted Fields:")
#     logging.info(f"   Amount: {amount}")
#     logging.info(f"   Date & Time: {datetime}")
#     logging.info(f"   Transaction ID: {transaction_id}")
#     logging.info(f"   Person Name: {person_name}")
#     logging.info(f"   UPI ID: {upi_id}")
    
#     return "\n".join([
#         f"• Amount: {amount}",
#         f"• Date & Time: {datetime}",
#         f"• Transaction ID: {transaction_id}",
#         f"• Person Name: {person_name}",
#         f"• UPI ID: {upi_id}"
#     ])


# def looks_like_transaction_id(amount_str, full_text):
#     """
#     Check if the amount looks like it might actually be a transaction ID
#     """
#     clean_amount = amount_str.replace(',', '').replace('.', '')
    
#     # Transaction IDs are often very long numbers
#     if len(clean_amount) > 10:
#         return True
    
#     # Check if it's near transaction ID keywords
#     amount_pos = full_text.find(amount_str)
#     if amount_pos != -1:
#         context = full_text[max(0, amount_pos-50):min(len(full_text), amount_pos+50)]
#         id_keywords = ['Transaction', 'ID', 'UTR', 'Reference', 'Ref No', 'Txn', 'Order']
#         if any(keyword in context for keyword in id_keywords):
#             return True
    
#     return False


# def is_valid_amount(amount_str):
#     """
#     Validate if extracted amount is reasonable (at least ₹10 and reasonable maximum)
#     """
#     try:
#         # Remove commas and convert to float
#         clean_amount = amount_str.replace(',', '')
#         numeric_value = float(clean_amount)
        
#         # Amount should be at least ₹10 and not more than ₹10,00,00,000 (10 crores)
#         # Also exclude very specific numbers that are likely IDs (like 21700)
#         if (numeric_value >= 10 and numeric_value <= 100000000 and 
#             numeric_value not in [21700, 217000, 2170000]):  # Add other common ID patterns here
#             return True
#         return False
#     except:
#         return False


# def is_likely_year_or_id(amount_str, context):
#     """
#     Check if a number is likely a year, transaction ID, or other non-amount number
#     """
#     # Remove commas and decimals for checking
#     clean_amount = amount_str.replace(',', '').replace('.', '').strip()
    
#     # Check if amount is too small (single digit or less than 10)
#     try:
#         numeric_value = int(clean_amount.split('.')[0])  # Get integer part
#         if numeric_value < 10:
#             return True
#     except:
#         pass
    
#     # Check if it's a year (2020-2030 range)
#     if len(clean_amount) == 4 and 2020 <= int(clean_amount) <= 2030:
#         return True
    
#     # Check if context suggests it's a date
#     date_keywords = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
#                      'January', 'February', 'March', 'April', 'June', 'July', 'August', 'September', 
#                      'October', 'November', 'December', 'on ', '/', '-', ':', 'AM', 'PM']
#     if any(keyword in context for keyword in date_keywords):
#         return True
    
#     # Check if it's part of a transaction ID or UTR (more comprehensive)
#     id_patterns = [
#         r'Transaction\s*ID', r'UTR\s*', r'Reference\s*', r'Ref\s*', 
#         r'T\d', r'Order\s*ID', r'Txn\s*ID'
#     ]
#     if any(re.search(pattern, context, re.IGNORECASE) for pattern in id_patterns):
#         return True
    
#     # Check if it's an account number (usually has X's around it)
#     if 'XXX' in context or 'xxx' in context:
#         # But check if there's also an amount indicator nearby
#         if not re.search(r'(?:₹|Rs|Amount|Total|Paid)', context, re.IGNORECASE):
#             return True
    
#     # Check if it's part of a phone number or UPI ID
#     if re.search(r'[@\+]', context) or 'phone' in context.lower():
#         return True
    
#     # Check for specific patterns like "21700" which might be transaction IDs
#     if clean_amount in ['21700', '217000']:
#         return True
    
#     return False


# def extract_amount(text):
#     """
#     Extract amount with intelligent filtering to avoid years, IDs, and other numbers
#     """
#     # List to store all potential amounts with their context scores
#     potential_amounts = []
    
#     # Pattern 1: ₹ symbol directly followed by amount (HIGHEST PRIORITY)
#     matches = re.finditer(r'₹\s?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 100, 'rupee_symbol'))  # Score: 100
    
#     # Pattern 2: Amount after "Paid to" with name (must be reasonable amount, at least 2 digits)
#     match = re.search(r'Paid to\s*\n?\s*[A-Z][A-Z\s.\d]+?\s+(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 95, 'paid_to'))  # Score: 95
    
#     # Pattern 3: Amount near keywords like "Amount", "Total", "Rs." etc.
#     keywords = [r'Amount\s*[:\-]?\s*', r'Total\s*[:\-]?\s*', r'Rs\.?\s*', r'INR\s*', r'Paid\s*[:\-]?\s*']
#     for keyword in keywords:
#         pattern = keyword + r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)'
#         match = re.search(pattern, text, re.IGNORECASE)
#         if match:
#             amount = match.group(1).strip()
#             if is_valid_amount(amount):
#                 potential_amounts.append((amount, 90, 'keyword'))  # Score: 90
    
#     # Pattern 4: Amount near "Debited from" or "Credited to" (on same or next line)
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit).*?(?:XXXX|xxxx)\w*\s+(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 88, 'account_amount'))  # Score: 88
    
#     # Pattern 5: General debit/credit pattern
#     match = re.search(r'(?:Debited from|Credited to|Debited|Credit)\s*.*?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', text, re.IGNORECASE | re.DOTALL)
#     if match:
#         amount = match.group(1).strip()
#         if is_valid_amount(amount):
#             potential_amounts.append((amount, 85, 'debit_credit'))  # Score: 85
    
#     # Pattern 6: Look for comma-formatted numbers (but filter out years and IDs more strictly)
#     matches = re.finditer(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\b', text)
#     for match in matches:
#         amount = match.group(1).strip()
#         context = text[max(0, match.start()-30):min(len(text), match.end()+30)]
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 70, 'comma_format'))  # Score: 70
    
#     # Pattern 7: Standalone 3+ digit numbers (lowest priority, most filtering)
#     matches = re.finditer(r'\b(\d{3,7})(?:\.\d{2})?\b', text)
#     for match in matches:
#         amount = match.group(0).strip()
#         context = text[max(0, match.start()-40):min(len(text), match.end()+40)]
        
#         if is_valid_amount(amount) and not is_likely_year_or_id(amount, context):
#             potential_amounts.append((amount, 50, 'standalone'))  # Score: 50
    
#     # Filter and sort by score (highest first)
#     if potential_amounts:
#         potential_amounts.sort(key=lambda x: x[1], reverse=True)
#         logging.info(f"💰 Amount candidates: {potential_amounts[:5]}")  # Log top 5 candidates
        
#         # Additional validation: Check if the best candidate makes sense in context
#         best_amount = potential_amounts[0][0]
#         best_score = potential_amounts[0][1]
#         best_type = potential_amounts[0][2]
        
#         # If we have multiple high-scoring candidates, prefer the one that's not likely a transaction ID
#         if len(potential_amounts) > 1 and best_score > 80:
#             for amount, score, type_ in potential_amounts[1:]:
#                 if score >= 80 and not looks_like_transaction_id(amount, text):
#                     best_amount = amount
#                     break
        
#         return f"₹{best_amount}"
    
#     return "Not Found"


# def extract_datetime(text):
#     match = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
#     if match:
#         return f"{match.group(1)} on {match.group(2)}"
#     match = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}),?\s+(\d{1,2}:\d{2})', text)
#     if match:
#         return f"{match.group(2)} on {match.group(1)}"
#     match = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
#     return match.group(0).strip() if match else "Not Found"


# def extract_transaction_id(text):
#     # Pattern 1: Standard "Transaction ID" label
#     match = re.search(r'Transaction\s*ID\s*[:\s]*\n?\s*([A-Z0-9]{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     # Pattern 2: UPI Reference/UTR number (starts with T or numbers)
#     match = re.search(r'\b(T\d{15,25})\b', text)
#     if match:
#         return match.group(1)
    
#     # Pattern 3: UTR number
#     match = re.search(r'UTR\s*[:\-]?\s*(\d{12,})', text, re.IGNORECASE)
#     if match:
#         return match.group(1)
    
#     return "Not Found"


# def extract_person_name(text):
#     # Pattern 1: "Paid to" followed by name (most reliable)
#     match = re.search(r'Paid to\s*\n?\s*([A-Z][A-Z\s.]+?)\s+(?:\d|₹)', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 2: "To" followed by name and UPI ID
#     match = re.search(r'\bTo\s*[:\-]?\s*([A-Z][A-Z\s.]{4,}?)\s*\*', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 3: Name before UPI ID (on separate lines)
#     match = re.search(r'\n([A-Z][A-Z\s.]{5,}?)\s*\n\s*[\w.\-]+@[\w]+', text)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 4: "Banking Name" or "Account Holder"
#     match = re.search(r'(?:Banking Name|Account Holder|Beneficiary|Receiver)\s*[:\-]\s*([A-Z][A-Z\s.]{3,})', text, re.IGNORECASE)
#     if match:
#         name = match.group(1).strip()
#         return clean_name(name)
    
#     # Pattern 5: Multiple capital words (fallback, with filtering)
#     matches = re.finditer(r'\b([A-Z]{3,}(?:\s+[A-Z]{3,}){1,3})\b', text)
#     for match in matches:
#         name = match.group(1).strip()
#         # Filter out common non-name patterns
#         excluded_patterns = [
#             "TRANSACTION SUCCESSFUL", "PAYMENT DETAILS", "DEBITED FROM",
#             "CREDITED TO", "GOOGLE PAY", "PHONE PE", "PAYTM", "UPI",
#             "PAYMENT METHOD", "SENT TO", "RECEIVED FROM"
#         ]
#         if not any(excluded in name.upper() for excluded in excluded_patterns):
#             return clean_name(name)
    
#     return "Not Found"


# def clean_name(name):
#     """Remove extra spaces and common noise from extracted names"""
#     # Remove multiple spaces
#     name = re.sub(r'\s+', ' ', name)
#     # Remove trailing dots and spaces
#     name = name.strip('. ')
#     # Remove common OCR artifacts
#     name = re.sub(r'\s*\*\s*', ' ', name)
#     return name.strip()


# def extract_upi_id(text):
#     # Pattern 1: Standard UPI ID format (username@bankname)
#     match = re.search(r'\b([\w.\-]+@[a-z]+(?:bank|axis|hdfc|icici|paytm|ybl|okicici|oksbi|okhdfcbank|okaxis)?)\b', text, re.IGNORECASE)
#     if match:
#         return match.group(1).strip().lower()
    
#     # Pattern 2: Any email-like pattern with @ symbol
#     match = re.search(r'\b([\w.\-]+@[\w]+)\b', text)
#     if match:
#         return match.group(1).strip().lower()
    
#     return "Not Found"


# # ---------- Callback handler ----------
# async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     query = update.callback_query
#     await query.answer()
#     user_id = query.from_user.id
#     data = query.data
#     stage = user_state.get(user_id, {}).get("stage")

#     if data == "retry_image_upload":
#         file_id = context.user_data.get("last_file_id")
#         if file_id:
#             try:
#                 file = await context.bot.get_file(file_id)
#                 file_bytes = await file.download_as_bytearray()
#                 user_images[user_id] = file_bytes
#                 user_state[user_id] = {"stage": "main_category"}
#                 await query.edit_message_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
#                 return
#             except Exception as e:
#                 logging.error(f"Retry image download failed: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data == "retry_upi_menu":
#         if user_id in user_images:
#             user_state[user_id] = {"stage": "upi_subtype"}
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#         return

#     if data.startswith("retry_process_"):
#         category = data.replace("retry_process_", "")
#         await process_receipt(query, user_id, category)
#         return

#     # ----- Normal flow -----
#     if data in ("upi", "voucher", "gstbill", "PhonePe", "Paytm", "GooglePay", "Others"):
#         if user_id not in user_images:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "main_category":
#         if data == "upi":
#             user_state[user_id]["stage"] = "upi_subtype"
#             await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "gstbill":
#             user_state[user_id]["stage"] = "upi_subtype"
#             user_state[user_id]["category"] = "gstbill"
#             await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
#             return
#         elif data == "voucher":
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))
#             return

#     if stage == "upi_subtype":
#         if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
#             context.user_data["last_category"] = data
#             user_state[user_id]["stage"] = "final"

#             if user_state[user_id].get("category") == "gstbill":
#                 await process_receipt(query, user_id, category="gstbill_" + data)
#             else:
#                 await process_receipt(query, user_id, category=data)
#             return
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_upi_menu"))
#             return

#     await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard("retry_image_upload"))


# async def process_receipt(query, user_id, category):
#     try:
#         image_stream = BytesIO(user_images[user_id])
#         text = extract_text_from_image(image_stream)
#         if not text or len(text.strip()) < 10:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#             return

#         formatted = extract_limited_fields(text, category)
#         fields = {}
#         for line in formatted.splitlines():
#             if line.startswith("• "):
#                 try:
#                     key, val = line[2:].split(":", 1)
#                     fields[key.strip()] = val.strip()
#                 except ValueError:
#                     continue

#         record_id = insert_extracted_receipt(user_id, category, fields)
#         if record_id:
#             transaction_id = fields.get('Transaction ID', 'unknown')
#             # GST Bill type should allow PDF upload only
#             type_param = category if not category.startswith("gstbill") else "gstbill"
#             link = f"http://192.168.1.41:5000/voucher?transaction_id={transaction_id}&type={type_param}"
#             await query.edit_message_text(f"✅ Data saved.\n\n🌐 Fill voucher: {link}")
#             if user_id in user_images:
#                 del user_images[user_id]
#         else:
#             await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))
#     except Exception as e:
#         logging.error(f"❌ Processing error: {e}")
#         await query.edit_message_text("Tap Retry:", reply_markup=retry_keyboard(f"retry_process_{category}"))


# # ---------- Telegram Daily Status ----------
# def send_daily_status():
#     status_text = get_last_24h_status()
#     url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
#     for chat_id in CHAT_IDS:
#         payload = {"chat_id": chat_id, "text": status_text}
#         try:
#             requests.post(url, json=payload)
#             logging.info(f"✅ Daily status sent to Telegram user {chat_id}")
#         except Exception as e:
#             logging.error(f"❌ Failed to send Telegram status to {chat_id}: {e}")


# # ---------- Voucher Server ----------
# def start_voucher_server():
#     thread = threading.Thread(
#         target=run_voucher_app,
#         kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
#         daemon=True
#     )
#     thread.start()


# # ---------- Main ----------
# if __name__ == "__main__":
#     init_db()
#     start_voucher_server()

#     scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
#     scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
#     scheduler.start()

#     app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
#     app_telegram.add_handler(CommandHandler("start", start))
#     app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
#     app_telegram.add_handler(CallbackQueryHandler(handle_callback))
#     app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), start))
#     app_telegram.run_polling()