import sqlite3
import time
import threading
import requests
import json
import logging
import uuid
from datetime import datetime
import random

# === CẤU HÌNH CHÍNH ===
BOT_VERSION = "5.0 - NO ALGO"
BOT_TOKEN = "7676719294:AAFOSFtgs8OsS0a7mTB1QzfPU9Ob3rlKik4"
ADMIN_IDS = [7133191568, 6381480476]
api_url = "https://binhtool90-sunpredict.onrender.com/api/taixiu/sunwin"

# === EMOJI ===
EMOJI = {
    "dice": "🎲", "sum": "🧮", "diamond": "♦️", "id": "🆔",
    "clock": "⏱️", "info": "ℹ️", "check": "✅", "pause": "⏸️",
    "vip": "💎", "broadcast": "📢", "warning": "⚠️", "history": "🔄",
    "list": "📜", "add": "➕", "delete": "🗑️", "key": "🔑", "admin": "🛡️",
    "team": "👥", "streak": "🔥", "chart": "📊", "pattern": "🧩"
}

logging.basicConfig(filename="bot_detailed_log.txt", level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

DB_FILE = "taixiu.db"

# === DATABASE HELPERS ===
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY, dice TEXT, total INTEGER, result TEXT, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS keys (
        key_value TEXT PRIMARY KEY,
        created_at TEXT,
        created_by INTEGER,
        prefix TEXT,
        max_uses INTEGER,
        current_uses INTEGER DEFAULT 0,
        expiry_date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS admins (chat_id INTEGER PRIMARY KEY)''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_states (
        chat_id INTEGER PRIMARY KEY,
        is_active INTEGER DEFAULT 0,
        key_value TEXT)''')
    conn.commit()

    for admin_id in ADMIN_IDS:
        c.execute("INSERT OR IGNORE INTO admins (chat_id) VALUES (?)", (admin_id,))
    conn.commit()
    conn.close()

def get_db_connection():
    return sqlite3.connect(DB_FILE)

# === ADMIN / KEY MANAGEMENT ===
def is_admin(chat_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT chat_id FROM admins WHERE chat_id = ?", (chat_id,))
    result = c.fetchone()
    conn.close()
    return result is not None

def add_admin_to_db(chat_id):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT OR IGNORE INTO admins (chat_id) VALUES (?)", (chat_id,))
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()

def remove_admin_from_db(chat_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM admins WHERE chat_id = ?", (chat_id,))
    rows_deleted = c.rowcount
    conn.commit()
    conn.close()
    return rows_deleted > 0

def get_all_admins_from_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT chat_id FROM admins")
    admins = [row[0] for row in c.fetchall()]
    conn.close()
    return admins

def add_key_to_db(key_value, created_by, prefix, max_uses, expiry_date):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO keys (key_value, created_at, created_by, prefix, max_uses, expiry_date) VALUES (?, ?, ?, ?, ?, ?)",
                  (key_value, time.strftime("%Y-%m-%d %H:%M:%S"), created_by, prefix, max_uses, expiry_date))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_all_keys_from_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT key_value, created_at, created_by, prefix, max_uses, current_uses, expiry_date FROM keys")
    keys = c.fetchall()
    conn.close()
    return keys

def delete_key_from_db(key_value):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM keys WHERE key_value = ?", (key_value,))
    rows_deleted = c.rowcount
    conn.commit()
    conn.close()
    return rows_deleted > 0

def is_key_valid(key):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT key_value, max_uses, current_uses, expiry_date FROM keys WHERE key_value = ?", (key,))
    result = c.fetchone()
    conn.close()
    if result:
        key_value, max_uses, current_uses, expiry_date_str = result
        if expiry_date_str:
            try:
                expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d %H:%M:%S")
                if datetime.now() > expiry_date:
                    return False
            except Exception:
                pass
        if max_uses == -1:
            return True
        return current_uses < max_uses
    return False

def increment_key_usage(key):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE keys SET current_uses = current_uses + 1 WHERE key_value = ?", (key,))
    conn.commit()
    conn.close()

# === USER STATE ===
def update_user_state(chat_id, is_active, key_value=None):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        if key_value is not None:
            c.execute("INSERT OR REPLACE INTO user_states (chat_id, is_active, key_value) VALUES (?, ?, ?)",
                      (chat_id, 1 if is_active else 0, key_value))
        else:
            c.execute("INSERT OR REPLACE INTO user_states (chat_id, is_active, key_value) VALUES (?, ?, ?)",
                      (chat_id, 1 if is_active else 0, None))
        conn.commit()
        return True
    except Exception:
        logging.exception("Lỗi update_user_state")
        return False
    finally:
        conn.close()

def get_user_state(chat_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT is_active, key_value FROM user_states WHERE chat_id = ?", (chat_id,))
    result = c.fetchone()
    conn.close()
    if result:
        return {"is_active": bool(result[0]), "key_value": result[1]}
    return None

def get_all_active_users():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT chat_id FROM user_states WHERE is_active = 1")
    active_users = [row[0] for row in c.fetchall()]
    conn.close()
    return active_users

# === SESSIONS DB ===
def update_db(sessions):
    if not sessions:
        return []
    conn = get_db_connection()
    c = conn.cursor()
    new_sessions = []
    for session in sessions:
        dice_str = ",".join(map(str, session["dice"]))
        try:
            c.execute('''INSERT OR IGNORE INTO sessions (session_id, dice, total, result, timestamp)
                         VALUES (?, ?, ?, ?, ?)''',
                      (session["session_id"], dice_str, session["total"], session["result"], time.strftime("%Y-%m-%d %H:%M:%S")))
            if c.rowcount > 0:
                new_sessions.append(session)
        except Exception:
            logging.exception("Lỗi khi insert session")
    conn.commit()
    conn.close()
    return new_sessions

def get_last_sessions(limit):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(f"SELECT session_id, dice, total, result FROM sessions ORDER BY timestamp DESC LIMIT ?", (limit,))
    results = c.fetchall()
    conn.close()
    sessions = []
    for result in results:
        dice = list(map(int, result[1].split(",")))
        sessions.append({"session_id": result[0], "dice": dice, "total": result[2], "result": result[3]})
    return sessions

# === TELEGRAM SENDING ===
def send_telegram(chat_id, message, parse_mode="Markdown", disable_web_page_preview=True):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {"chat_id": chat_id, "text": message, "parse_mode": parse_mode, "disable_web_page_preview": disable_web_page_preview}
    try:
        response = requests.post(url, json=data, timeout=10)
        logging.info(f"Telegram response to {chat_id}: {response.status_code} - {response.text}")
    except Exception:
        logging.exception("Lỗi gửi Telegram")

def send_telegram_with_buttons(chat_id, message, buttons, parse_mode="Markdown"):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    reply_markup = {"inline_keyboard": buttons}
    data = {"chat_id": chat_id, "text": message, "parse_mode": parse_mode, "reply_markup": json.dumps(reply_markup)}
    try:
        response = requests.post(url, json=data, timeout=10)
        logging.info(f"Telegram response with buttons to {chat_id}: {response.status_code} - {response.text}")
    except Exception:
        logging.exception("Lỗi gửi Telegram với nút")

# === SESSION NOTIFICATION ===
def send_session_update(session):
    dice = "-".join(map(str, session["dice"]))
    total = session["total"]
    result = session["result"]
    session_id = session["session_id"]
    current_time = time.strftime("%H:%M:%S %d/%m/%Y")

    # Thông tin dự đoán
    du_doan = session.get("du_doan", "")
    ty_le = session.get("ty_le_thanh_cong", "")

    message = (
        f"{EMOJI['diamond']} *SUNWIN - THÔNG BÁO PHIÊN MỚI* {EMOJI['diamond']}\n"
        f"══════════════════════════\n"
        f"{EMOJI['id']} *Phiên:* {session_id}\n"
        f"{EMOJI['dice']} *Xúc xắc:* {dice}\n"
        f"{EMOJI['sum']} *Tổng điểm:* {total} | *Kết quả:* *{result}*\n"
    )
    if du_doan and ty_le:
        message += f"{EMOJI['key']} *Dự đoán:* {du_doan} | *Tỷ lệ thành công:* {ty_le}\n"
    message += (
        f"{EMOJI['clock']} *Thời gian:* {current_time}\n"
        f"══════════════════════════\n"
        f"{EMOJI['info']} Đây là thông báo tự động — không kèm phân tích\n"
    )

    active_users = get_all_active_users()
    for user_id in active_users:
        try:
            send_telegram(user_id, message)
            time.sleep(0.12)
        except Exception:
            logging.exception(f"Lỗi gửi session đến {user_id}")

    logging.info(f"Đã gửi thông báo phiên {session_id} đến {len(active_users)} người dùng")

# === API POLLING ===
def api_polling_task():
    seen = set()
    while True:
        try:
            r = requests.get(api_url, timeout=10)
            if r.status_code == 200:
                try:
                    data = r.json()
                except Exception:
                    data = None
                sessions = []
                raw = []
                # Dữ liệu có thể là dict hoặc list
                if isinstance(data, list):
                    raw = data
                elif isinstance(data, dict) and data.get("sessions"):
                    raw = data.get("sessions")
                else:
                    # API trả dict 1 phiên
                    raw = [data]

                for item in raw:
                    sid = str(item.get("phien") or item.get("session_id") or item.get("id") or uuid.uuid4())
                    if sid in seen:
                        continue
                    dice = [item.get("xuc_xac_1") or item.get("dice1"),
                            item.get("xuc_xac_2") or item.get("dice2"),
                            item.get("xuc_xac_3") or item.get("dice3")]
                    dice = [d if d is not None else 0 for d in dice]  # tránh None
                    total = item.get("tong") or item.get("total")
                    result = item.get("ket_qua") or item.get("result")
                    du_doan = item.get("du_doan") or ""
                    ty_le_thanh_cong = item.get("ty_le_thanh_cong") or ""

                    session = {"session_id": sid, "dice": dice, "total": total, "result": result,
                               "du_doan": du_doan, "ty_le_thanh_cong": ty_le_thanh_cong}
                    sessions.append(session)
                    seen.add(sid)

                new = update_db(sessions)
                for s in new:
                    send_session_update(s)
        except Exception:
            logging.exception("Lỗi polling API")
        time.sleep(5)

# === BROADCAST ===
def broadcast_message(chat_id, message_text):
    if not is_admin(chat_id):
        send_telegram(chat_id, f"{EMOJI['warning']} Chỉ admin mới có quyền sử dụng lệnh này.")
        return

    if not message_text:
        send_telegram(chat_id, f"{EMOJI['warning']} Vui lòng nhập nội dung tin nhắn. Sử dụng: /broadcast [tin nhắn]")
        return

    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT chat_id FROM user_states")
    all_users = [row[0] for row in c.fetchall()]
    conn.close()

    if not all_users:
        send_telegram(chat_id, f"{EMOJI['warning']} Không có người dùng nào trong hệ thống.")
        return

    success_count = 0
    fail_count = 0
    for user_id in all_users:
        try:
            send_telegram(user_id, f"{EMOJI['broadcast']} *THÔNG BÁO TỪ ADMIN*\n{message_text}")
            success_count += 1
            time.sleep(0.12)
        except Exception as e:
            logging.exception(f"Lỗi khi gửi broadcast đến {user_id}: {e}")
            fail_count += 1

    report_message = (
        f"{EMOJI['broadcast']} *BÁO CÁO GỬI THÔNG BÁO*\n"
        f"{EMOJI['list']} *Tổng người dùng:* {len(all_users)}\n"
        f"{EMOJI['check']} *Gửi thành công:* {success_count}\n"
        f"{EMOJI['warning']} *Gửi thất bại:* {fail_count}\n"
    )
    send_telegram(chat_id, report_message)

# === ADMIN COMMANDS ===
def handle_admin_command(chat_id, text):
    parts = text.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd == "/taokey":
        if not arg:
            send_telegram(chat_id, f"{EMOJI['warning']} Dùng: /taokey [số lượng] [prefix] [max_uses] [expiry_date YYYY-MM-DD HH:MM:SS hoặc none]")
            return
        try:
            args = arg.split()
            if len(args) < 4:
                send_telegram(chat_id, f"{EMOJI['warning']} Thiếu tham số. Ví dụ: /taokey 3 vip 10 2025-12-31 23:59:59")
                return
            count = int(args[0])
            prefix = args[1]
            max_uses = int(args[2])
            expiry_date = " ".join(args[3:])
            if expiry_date.lower() == "none":
                expiry_date = None
        except Exception:
            send_telegram(chat_id, f"{EMOJI['warning']} Sai định dạng tham số.")
            return

        created_keys = []
        for _ in range(count):
            key = f"{prefix}-{uuid.uuid4().hex[:8]}"
            if add_key_to_db(key, chat_id, prefix, max_uses, expiry_date):
                created_keys.append(key)
            else:
                send_telegram(chat_id, f"{EMOJI['warning']} Lỗi tạo key: {key}")

        if created_keys:
            msg = f"{EMOJI['key']} Đã tạo {len(created_keys)} key mới:\n" + "\n".join(created_keys)
            send_telegram(chat_id, msg)
        else:
            send_telegram(chat_id, f"{EMOJI['warning']} Không tạo được key nào.")

    elif cmd == "/xoakey":
        if not arg:
            send_telegram(chat_id, f"{EMOJI['warning']} Dùng: /xoakey [key]")
            return
        if delete_key_from_db(arg):
            send_telegram(chat_id, f"{EMOJI['check']} Đã xoá key: {arg}")
        else:
            send_telegram(chat_id, f"{EMOJI['warning']} Key không tồn tại: {arg}")

    elif cmd == "/danhsach":
        keys = get_all_keys_from_db()
        if not keys:
            send_telegram(chat_id, "Chưa có key nào trong hệ thống.")
            return
        lines = []
        for k in keys:
            lines.append(f"Key: {k[0]} | Max: {k[4]} | Dùng: {k[5]} | Hết hạn: {k[6]}")
        send_telegram(chat_id, "\n".join(lines))

    else:
        send_telegram(chat_id, f"{EMOJI['warning']} Lệnh admin không hợp lệ.")

# === BOT COMMAND HANDLER ===
def handle_telegram_updates():
    offset = 0
    print("Bot started polling updates...")
    while True:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
        params = {"offset": offset, "timeout": 30}
        try:
            response = requests.get(url, params=params, timeout=40)
            response.raise_for_status()
            updates = response.json().get("result", [])
            if updates:
                print(f"Got {len(updates)} update(s)")
            for update in updates:
                offset = update["update_id"] + 1
                if "message" in update:
                    message = update["message"]
                    chat = message["chat"]
                    chat_id = chat["id"]
                    chat_type = chat.get("type", "private")
                    text = message.get("text", "").strip() if "text" in message else ""
                    print(f"Received message from {chat_type} {chat_id}: {text}")

                    # ... (phần xử lý lệnh ở đây)

        except Exception as e:
            print("Lỗi xử lý update Telegram:", e)
            logging.exception("Lỗi xử lý update Telegram")

# === MAIN POLLING TELEGRAM ===
def telegram_polling():
    last_update_id = 0
    while True:
        try:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?timeout=20&offset={last_update_id + 1}"
            response = requests.get(url, timeout=25)
            data = response.json()
            if not data["ok"]:
                time.sleep(5)
                continue
            updates = data.get("result", [])
            for update in updates:
                last_update_id = max(last_update_id, update["update_id"])
                message = update.get("message")
                if not message:
                    continue
                chat_id = message["chat"]["id"]
                text = message.get("text", "")
                if text:
                    handle_message(chat_id, text)
        except Exception:
            logging.exception("Lỗi trong polling Telegram")
            time.sleep(5)

def main():
    init_db()
    threading.Thread(target=api_polling_task, daemon=True).start()
    threading.Thread(target=telegram_polling, daemon=True).start()
    print("Bot đang chạy...")
    while True:
        time.sleep(60)

if __name__ == "__main__":
    main()
