
import os
import logging
import psycopg2
import base64
import uuid
from flask import Flask, render_template_string, request, jsonify, send_file
from datetime import datetime, timedelta
from io import BytesIO
from email.message import EmailMessage
import smtplib
import requests
from apscheduler.schedulers.background import BackgroundScheduler
import pytz

# Shared storage for session data
voucher_data = {}

# Flask app
voucher_app = Flask(__name__)

# Path to your logo file (place logo.png in a folder called 'static')
LOGO_PATH = "static/logo.png"

# Database Config
DATABASE_CONFIG = {
    'host': 'bcpostgressqlserver12.postgres.database.azure.com',
    'database': 'Bfl_ocr',
    'user': 'Vertoxlabs',
    'password': 'Vtx@mru@#5951#new',
}

# Logging
logging.basicConfig(level=logging.INFO)

VOUCHER_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Payment Voucher</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/pdf-lib/1.17.1/pdf-lib.min.js"></script>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 40px;
            max-width: 800px;
            margin-left: auto;
            margin-right: auto;
            border: 2px solid #000;
            padding: 20px;
        }
        h2, h3, h4 {
            text-align: center;
            margin: 5px 0;
        }
        h4 {
            font-size: 14px;
            font-weight: normal;
        }
        .header {
            display: flex;
            align-items: center;
            justify-content: flex-start;
            gap: 20px;
            flex-wrap: wrap;
        }
        .header img {
            max-height: 80px;
            width: auto;
            height: auto;
            max-width: 120px;
            flex-shrink: 0;
        }
        .header-text {
            flex: 1;
        }
        @media (max-width: 600px) {
            .header {
                flex-direction: column;
                align-items: center;
                text-align: center;
            }
            .header img {
                max-width: 80px;
            }
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }
        td {
            padding: 8px;
            border: 1px solid #000;
        }
        .label {
            font-weight: bold;
            width: 30%;
        }
        .input {
            width: 100%;
            border: none;
            font-size: 16px;
        }
        .input:focus {
            outline: none;
            border-bottom: 1px solid #000;
        }
        .signature {
            margin-top: 40px;
            text-align: right;
        }
        .btn {
            margin-top: 20px;
            background: #007bff;
            color: #fff;
            padding: 10px 20px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
        }
        .btn:hover {
            background: #0056b3;
        }
        .gst-mode-note {
            background: #fff3cd;
            border: 1px solid #ffc107;
            padding: 10px;
            margin: 10px 0;
            border-radius: 4px;
            color: #856404;
        }
    </style>
</head>
<body>
    <input type="hidden" id="voucher_type" value="{{ voucher_type }}">
    
    {% if voucher_type == 'gstbill' %}
    <div class="gst-mode-note">
        <strong>📋 GST Bill Mode:</strong> Please upload PDF file only in "Additional Receipt" field.
    </div>
    {% endif %}

    <div class="header">
        <img src="/static/logo.png" alt="Company Logo">
        <div class="header-text">
            <h2>BARIFLO CYBERNETICS PRIVATE LIMITED</h2>
            <h4>CIN - U74999OR 2018PTC029923, ROOM NO-207, TB1-2, KIIT TBI, PATIA, BHUBANESWAR, ODISHA</h4>
            <h3>PAYMENT VOUCHER</h3>
        </div>
    </div>

    <table>
        <tr>
            <td class="label">Sl. No.</td>
            <td><input type="text" id="slno" class="input" value="{{ data.get('Sl No', '') }}"></td>
            <td class="label">Date</td>
            <td><input type="date" id="date" class="input" value="{{ data.get('Date', '') }}"></td>
        </tr>
        <tr>
            <td class="label">Name of the Account</td>
            <td colspan="3"><input type="text" id="account_name" class="input" value="{{ data.get('Name of the Account', '') }}"></td>
        </tr>
        <tr>
            <td class="label">Type of Expenses</td>
            <td colspan="3"><input type="text" id="debit" class="input" value="{{ data.get('DEBIT', '') }}"></td>
        </tr>
        <tr>
            <td class="label">Transaction ID</td>
            <td colspan="3">
            <input type="text" id="credit" class="input" value="{{ data.transaction_id or '' }}">
            <input type="hidden" id="transaction_id" value="{{ data.transaction_id or '' }}">
            </td>
        </tr>
        <tr>
            <td class="label">Amount (Rs.)</td>
            <td colspan="3"><input type="text" id="amount" class="input" value="{{ data.amount or '' }}"></td>
        </tr>
        <tr>
            <td class="label">Time</td>
            <td colspan="3"><input type="time" id="time" class="input" value="{{ data.get('Time', '') }}"></td>
        </tr>
        <tr>
            <td class="label">Reason</td>
            <td colspan="3">
                <select id="reason" class="input">
                    <option value="">-- Select Reason --</option>
                    <option value="Diesel purchases" {% if data.get('Reason') == 'Diesel purchases' %}selected{% endif %}>Diesel purchases</option>
                    <option value="Labour Charges" {% if data.get('Reason') == 'Labour Charges' %}selected{% endif %}>Labour Charges</option>
                    <option value="Consumables and raw materials" {% if data.get('Reason') == 'Consumables and raw materials' %}selected{% endif %}>Consumables and raw materials</option>
                    <option value="Travel expenses" {% if data.get('Reason') == 'Travel expenses' %}selected{% endif %}>Travel expenses</option>
                </select>
            </td>
        </tr>
        <tr>
            <td class="label">The items/services were procured from</td>
            <td colspan="3"><input type="text" id="procured_from" class="input" value="{{ data.get('Procured From', '') }}"></td>
        </tr>
        <tr>
            <td class="label">Location</td>
            <td colspan="3"><input type="text" id="location" class="input" value="{{ data.get('Location', '') }}"></td>
        </tr>
        
        <tr>
            <td class="label">Additional Receipt</td>
            <td colspan="3">
                <input type="file" id="additional_receipt" class="input" 
                    accept="{% if voucher_type == 'gstbill' %}application/pdf{% else %}image/*,application/pdf{% endif %}">
                {% if voucher_type == 'gstbill' %}
                <small style="color: #dc3545;">PDF only</small>
                {% endif %}
            </td>
        </tr>
        <tr>
            <td class="label">Additional Location</td>
            <td colspan="3"><input type="file" id="additional_receipt2" class="input" accept="image/*,application/pdf"></td>
        </tr>
        <tr>
            <td class="label">Upload Stamp</td>
            <td colspan="3"><input type="file" id="upload_stamp" class="input" accept="image/*,application/pdf"></td>
        </tr>
    </table>

    <div class="signature">
        <label>Receiver Signature:</label>
        <input type="text" id="receiver_signature" class="input" value="{{ data.get('Receiver Signature', '') }}">
    </div>

    <button class="btn" onclick="saveVoucher()">Save Voucher</button>

   <script src="https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js"></script>
   <script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
   <script src="/static/savePDF.js"></script>

<script>
    function saveVoucher() {
        const voucherType = document.getElementById('voucher_type').value;
        const form = document.body;

        html2canvas(form).then(canvas => {
            const imageData = canvas.toDataURL('image/png');

            const formData = new FormData();
            formData.append('image_data', imageData);
            formData.append('slno', document.getElementById('slno').value);
            formData.append('date', document.getElementById('date').value);
            formData.append('account_name', document.getElementById('account_name').value);
            formData.append('debit', document.getElementById('debit').value);
            formData.append('credit', document.getElementById('credit').value);
            formData.append('amount', document.getElementById('amount').value);
            formData.append('time', document.getElementById('time').value);
            formData.append('reason', document.getElementById('reason').value);
            formData.append('procured_from', document.getElementById('procured_from').value);
            formData.append('location', document.getElementById('location').value);
            formData.append('receiver_signature', document.getElementById('receiver_signature').value);
            formData.append('transaction_id', document.getElementById('transaction_id').value);
            formData.append('voucher_type', voucherType);

            const fileInput1 = document.getElementById('additional_receipt');
            if (fileInput1.files.length > 0) {
                formData.append('additional_receipt', fileInput1.files[0]);
            }
            const fileInput3 = document.getElementById('additional_receipt2');
            if (fileInput3.files.length > 0) {
                formData.append('additional_receipt2', fileInput3.files[0]);
            }

            const fileInput2 = document.getElementById('upload_stamp');
            if (fileInput2.files.length > 0) {
                formData.append('upload_stamp', fileInput2.files[0]);
            }

            fetch(`/save_voucher`, {
                method: 'POST',
                body: formData
            })
            .then(resp => {
                if (!resp.ok) throw new Error("Server error");
                return resp.json();
            })
            .then(result => {
                if (!result.record_id) {
                    throw new Error("No record ID returned from server.");
                }

                // Both UPI and GST Bill: Download PNG first, then generate PDF
                fetch(`/voucher_image/${result.record_id}`)
                    .then(imgResp => {
                        if (!imgResp.ok) throw new Error("Failed to fetch voucher image.");
                        return imgResp.blob();
                    })
                    .then(blob => {
                        const imageLink = document.createElement('a');
                        imageLink.href = URL.createObjectURL(blob);
                        imageLink.download = "voucher.png";
                        document.body.appendChild(imageLink);
                        imageLink.click();
                        imageLink.remove();

                        // Then generate PDF based on type
                        savePDF(result.record_id, () => {
                            if (voucherType === 'gstbill') {
                                alert("✅ GST Bill voucher and PDF downloaded!");
                            } else {
                                alert("✅ Voucher saved and PDF downloaded!");
                            }
                        });
                    })
                    .catch(imgErr => {
                        console.error(imgErr);
                        alert("⚠️ Voucher saved, but image fetch failed.");
                        // Still generate the PDF even if image failed
                        savePDF(result.record_id, () => {
                            if (voucherType === 'gstbill') {
                                alert("✅ GST Bill PDF downloaded!");
                            } else {
                                alert("✅ Voucher saved and PDF downloaded!");
                            }
                        });
                    });
            })
            .catch(err => {
                console.error(err);
                alert("❌ Failed to save voucher.");
            });

        });
    }
</script>

</body>
</html>
"""


# Initialize the database
def init_db():
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            CREATE TABLE IF NOT EXISTS brochure (
                id SERIAL PRIMARY KEY,
                slno TEXT,
                date TEXT,
                account_name TEXT,
                debit TEXT,
                credit TEXT,
                amount TEXT,
                time TEXT,
                reason TEXT,
                procured_from TEXT,
                location TEXT,
                additional_receipt BYTEA,
                additional_receipt2 BYTEA,
                upload_stamp BYTEA,
                receiver_signature TEXT,
                image BYTEA,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        conn.commit()
        cur.close()
        conn.close()
        logging.info("✅ Database initialized.")
    except Exception as e:
        logging.error(f"❌ Failed to init DB: {e}")


def send_telegram_notification(transaction_id, account_name, amount):
    """Send notification to Telegram when voucher is completed"""
    try:
        # Get BOT_TOKEN from environment or hardcode it
        BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
        CHAT_IDS = [-1002550870686]  # Your existing chat IDs from main.py
        
        message = (
            f"✅ **Justification Letter Generated**\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📋 **Transaction ID:** {transaction_id}\n"
            f"👤 **Account Name:** {account_name}\n"
            f"💰 **Amount:** {amount}\n"
            f"📄 **Status:** Completed Successfully\n"
            f"🕒 **Time:** {datetime.now().strftime('%d-%b-%Y %H:%M:%S')}"
        )
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        
        for chat_id in CHAT_IDS:
            payload = {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload)
            if response.status_code == 200:
                logging.info(f"✅ Telegram notification sent to chat {chat_id}")
            else:
                logging.error(f"❌ Failed to send Telegram notification to chat {chat_id}: {response.text}")
                
    except Exception as e:
        logging.error(f"❌ Error sending Telegram notification: {e}")


def send_gst_bill_notification(transaction_id, account_name, amount):
    """Send notification to Telegram when GST Bill voucher is completed"""
    try:
        # Get BOT_TOKEN from environment or hardcode it
        BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
        CHAT_IDS = [-1002550870686]  # Your existing chat IDs from main.py
        
        message = (
            f"✅ **GST Bill Generated**\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📋 **Transaction ID:** {transaction_id}\n"
            f"👤 **Account Name:** {account_name}\n"
            f"💰 **Amount:** {amount}\n"
            f"📄 **Status:** Completed Successfully\n"
            f"🕒 **Time:** {datetime.now().strftime('%d-%b-%Y %H:%M:%S')}"
        )
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        
        for chat_id in CHAT_IDS:
            payload = {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(url, json=payload)
            if response.status_code == 200:
                logging.info(f"✅ GST Bill notification sent to chat {chat_id}")
            else:
                logging.error(f"❌ Failed to send GST Bill notification to chat {chat_id}: {response.text}")
                
    except Exception as e:
        logging.error(f"❌ Error sending GST Bill notification: {e}")


def get_last_24h_status():
    """Return pending and completed counts from last 24 hours as text, including pending transaction IDs."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()

        yesterday = datetime.now(pytz.timezone("Asia/Kolkata")) - timedelta(hours=24)

        # Get counts
        cur.execute("""
            SELECT status, COUNT(*)
            FROM extracted_receipts
            WHERE created_at >= %s
            GROUP BY status;
        """, (yesterday,))
        results = cur.fetchall()

        pending_count = 0
        completed_count = 0
        for status, count in results:
            if status and status.lower() == "pending":
                pending_count = count
            elif status and status.lower() == "completed":
                completed_count = count

        # Get transaction IDs for pending tasks
        cur.execute("""
            SELECT transaction_id, person_name
            FROM extracted_receipts
            WHERE created_at >= %s AND LOWER(status) = 'pending'
            ORDER BY created_at DESC;
        """, (yesterday,))
        pending_records = cur.fetchall()

        cur.close()
        conn.close()

        # Format pending IDs (limit to avoid huge messages)
        if pending_records:
            pending_list = "\n".join([f"🔹 {txn} — {name}" for txn, name in pending_records[:10]])
            if len(pending_records) > 10:
                pending_list += f"\n... and {len(pending_records) - 10} more"
        else:
            pending_list = "✅ No pending tasks in last 24h"

        return (
            "📢 **Daily Work Summary (Last 24h)**\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"🕒 Period: {yesterday.strftime('%d-%b %H:%M')} → Now\n"
            f"📌 Pending: {pending_count}\n"
            f"✅ Completed: {completed_count}\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"📝 **Waiting For Justification Letter:**\n{pending_list}"
        )

    except Exception as e:
        logging.error(f"❌ Error getting status: {e}")
        return "Error fetching status."


# Render voucher form with specific transaction data
@voucher_app.route("/voucher", methods=["GET"])
def voucher_form():
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()

        # Get next serial number
        cur.execute("SELECT slno FROM brochure ORDER BY id DESC LIMIT 1;")
        last_slno_row = cur.fetchone()

        # Extract number from last slno
        if last_slno_row and last_slno_row[0].startswith("BCPL"):
            last_num = int(''.join(filter(str.isdigit, last_slno_row[0])))
            next_slno = f"BCPL{last_num + 1}"
        else:
            next_slno = "BCPL1"

        # Get transaction_id and type from URL
        transaction_id = request.args.get('transaction_id')
        voucher_type = request.args.get('type', '').lower()
        
        if transaction_id and transaction_id != 'unknown':
            # Fetch specific receipt data by transaction_id
            cur.execute('''
                SELECT transaction_id, amount
                FROM extracted_receipts
                WHERE transaction_id = %s
                ORDER BY created_at DESC
                LIMIT 1;
            ''', (transaction_id,))
            row = cur.fetchone()
            
            if not row:
                logging.warning(f"Transaction ID {transaction_id} not found, falling back to latest")
                # Fallback to latest if specific transaction not found
                cur.execute('''
                    SELECT transaction_id, amount
                    FROM extracted_receipts
                    ORDER BY created_at DESC
                    LIMIT 1;
                ''')
                row = cur.fetchone()
        else:
            # Fallback to latest receipt if no specific ID provided
            cur.execute('''
                SELECT transaction_id, amount
                FROM extracted_receipts
                ORDER BY created_at DESC
                LIMIT 1;
            ''')
            row = cur.fetchone()

        cur.close()
        conn.close()
        
        logging.info(f"Fetched row for transaction_id '{transaction_id}': {row}")
        
        data = {
            "Sl No": next_slno,
            "transaction_id": row[0] if row else '',
            "amount": row[1] if row else ''
        }

        return render_template_string(VOUCHER_HTML, data=data, voucher_type=voucher_type)

    except Exception as e:
        logging.error(f"❌ Failed to fetch receipt data: {e}")
        return render_template_string(VOUCHER_HTML, data={"Sl No": "BCPL1"}, voucher_type='')


# Save voucher to DB after submission
@voucher_app.route('/save_voucher', methods=['POST'])
def save_voucher():
    try:
        data = request.form
        image_data_url = data.get('image_data')
        header, encoded = image_data_url.split(',', 1)
        image_bytes = base64.b64decode(encoded)

        additional_receipt = request.files.get('additional_receipt')
        print("111111111111")
        additional_receipt2 = request.files.get('additional_receipt2')
        print("2222222222222")
        upload_stamp = request.files.get('upload_stamp')
        print("33333333333333")

        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO brochure (
                slno, date, account_name, debit, credit, amount, time,
                reason, procured_from, location, additional_receipt, additional_receipt2,
                upload_stamp, receiver_signature, image
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id;
        ''', (
            data['slno'],
            data['date'],
            data['account_name'],
            data['debit'],
            data['credit'],
            data['amount'],
            data['time'],
            data['reason'],
            data['procured_from'],
            data['location'],
            additional_receipt.read() if additional_receipt else None,
            additional_receipt2.read() if additional_receipt2 else None,
            upload_stamp.read() if upload_stamp else None,
            data['receiver_signature'],
            psycopg2.Binary(image_bytes)
        ))
        print("444444444")
        
        record_id = cur.fetchone()[0]
        
        # Update status in extracted_receipts
        transaction_id = data.get("transaction_id")
        voucher_type = data.get("voucher_type", "")
        
        if transaction_id:
            cur.execute('''
                UPDATE extracted_receipts
                SET status = 'completed'
                WHERE transaction_id = %s;
            ''', (transaction_id,))
            logging.info(f"✅ Status updated to completed for transaction_id: {transaction_id}")

        conn.commit()
        cur.close()
        conn.close()

        # Send Telegram notification for both UPI and GST Bill
        if transaction_id:
            # Customize message based on voucher type
            if voucher_type == 'gstbill':
                send_gst_bill_notification(
                    transaction_id=transaction_id,
                    account_name=data.get('account_name', 'Unknown'),
                    amount=data.get('amount', '0')
                )
            else:
                send_telegram_notification(
                    transaction_id=transaction_id,
                    account_name=data.get('account_name', 'Unknown'),
                    amount=data.get('amount', '0')
                )

        return jsonify({"message": "✅ Voucher saved", "record_id": record_id})
    except Exception as e:
        logging.error(f"❌ Failed to save voucher: {e}")
        return jsonify({"message": "❌ Failed to save voucher."}), 500


# Serves voucher image
@voucher_app.route('/voucher_image/<int:record_id>')
def get_voucher_image(record_id):
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('SELECT image FROM brochure WHERE id = %s', (record_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row and row[0]:
            return send_file(BytesIO(row[0]), mimetype='image/png')
        else:
            return "No image found", 404
    except Exception as e:
        logging.error(f"❌ Error retrieving voucher image: {e}")
        return "Server error", 500


# New route to fetch the uploaded PDF
@voucher_app.route('/get_uploaded_pdf/<int:record_id>')
def get_uploaded_pdf(record_id):
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('SELECT additional_receipt FROM brochure WHERE id = %s', (record_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        
        if row and row[0]:
            return send_file(BytesIO(row[0]), mimetype='application/pdf', as_attachment=False)
        else:
            return "No PDF found", 404
    except Exception as e:
        logging.error(f"❌ Error retrieving PDF: {e}")
        return "Server error", 500


@voucher_app.route('/send_pdf_email', methods=['POST'])
def send_pdf_email():
    try:
        data = request.get_json()
        pdf_base64 = data.get('pdfBase64')
        file_name = data.get('fileName', 'voucher.pdf')
        recipients = data.get('recipients', [])
        logging.info("DEBUG: Recipients received from frontend => %s", recipients)
        logging.info("DEBUG: File being sent => %s", file_name)

        if not pdf_base64 or not recipients:
            return jsonify({'success': False, 'error': 'Missing PDF or recipients'}), 400

        pdf_bytes = base64.b64decode(pdf_base64)

        send_pdf_email_multiple(pdf_bytes, file_name, recipients)

        return jsonify({'success': True, 'message': 'Email sent'})

    except Exception as e:
        logging.error(f"❌ Error sending PDF email: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# Helper function to send PDF email to multiple recipients
def send_pdf_email_multiple(pdf_bytes, file_name, recipients):
    SMTP_SERVER = 'smtp.gmail.com'
    SMTP_PORT = 587
    SMTP_USER = 'jiteshmohapatra2000@gmail.com'
    SMTP_PASS = 'qfidfcrolhbbdwjh'

    msg = EmailMessage()
    msg['Subject'] = 'Payment Voucher PDF'
    msg['From'] = SMTP_USER
    msg['To'] = ", ".join(recipients)
    msg.set_content('Please find the attached payment voucher PDF.')

    msg.add_attachment(pdf_bytes, maintype='application', subtype='pdf', filename=file_name)

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as smtp:
        smtp.starttls()
        smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(msg)


# Run
def run_voucher_app(host='0.0.0.0', port=5000, use_reloader=False):
    init_db()
    voucher_app.run(host=host, port=port, use_reloader=use_reloader)