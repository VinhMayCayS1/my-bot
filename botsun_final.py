import requests
import time
import telebot
import threading
from datetime import datetime
from collections import deque

# ====== CẤU HÌNH ======
BOT_TOKEN = "7676719294:AAFOSFtgs8OsS0a7mTB1QzfPU9Ob3rlKik4"
ADMIN_IDS = [7133191568, 6381480476]  # Nhiều admin
GROUP_ID = -1002731439837  # ID nhóm muốn gửi

API_URL = "http://cstool001-sunwinpredict.onrender.com/api/taixiu/sunwin"

bot = telebot.TeleBot(BOT_TOKEN)

# Trạng thái bot
bot_running = False
last_phien = None
history_results = deque(maxlen=10)  # Lưu tối đa 10 kết quả gần nhất để tính xu hướng

# === BIỂU TƯỢNG EMOJI ===
EMOJI = {
    "dice": "🎲", "money": "💰", "chart": "📊", "clock": "⏱️", "bell": "🔔", "rocket": "🚀",
    "warning": "⚠️", "trophy": "🏆", "fire": "🔥", "up": "📈", "down": "📉", "right": "↪️",
    "left": "↩️", "check": "✅", "cross": "❌", "star": "⭐", "medal": "🏅", "id": "🆔",
    "sum": "🧮", "prediction": "🔮", "trend": "📶", "history": "🔄", "pattern": "🧩",
    "settings": "⚙️", "vip": "💎", "team": "👥", "ae": "🔷", "key": "🔑", "admin": "🛡️",
    "play": "▶️", "pause": "⏸️", "add": "➕", "list": "📜", "delete": "🗑️",
    "infinity": "♾️", "calendar": "📅", "streak": "🔥", "analysis": "🔍",
    "heart": "❤️", "diamond": "♦️", "spade": "♠️", "club": "♣️", "luck": "🍀",
    "money_bag": "💰", "crown": "👑", "shield": "🛡", "zap": "⚡", "target": "🎯",
    "broadcast": "📢", "info": "ℹ️", "users": "👤"
}

# ====== HÀM LẤY DỮ LIỆU API ======
def get_sunwin_data():
    try:
        res = requests.get(API_URL, timeout=5)
        if res.status_code == 200:
            return res.json()
    except Exception as e:
        print(f"Lỗi API: {e}")
    return None

def get_trend():
    if not history_results:
        return "Chưa có dữ liệu"
    tai_count = history_results.count("Tài")
    xiu_count = history_results.count("Xỉu")
    if tai_count > xiu_count:
        return "Tài 📈"
    elif xiu_count > tai_count:
        return "Xỉu 📉"
    else:
        return "Không rõ ⚖️"

# ====== ĐỊNH DẠNG TIN NHẮN ======
def format_message(data):
    session_id = data.get("phien")
    dice = data.get("xuc_xac")
    total = data.get("tong")
    result_display = data.get("ket_qua")
    next_session_id = data.get("phien_sau")
    prediction = data.get("du_doan")
    current_time = datetime.now().strftime("%H:%M:%S %d/%m/%Y")
    trend = get_trend()

    return (
        f"{EMOJI['diamond']} *SUNWIN VIP - PHÂN TÍCH CHUẨN XÁC* {EMOJI['diamond']}\n"
        f"══════════════════════════\n"
        f"{EMOJI['id']} *Phiên:* `{session_id}`\n"
        f"{EMOJI['dice']} *Xúc xắc:* {dice}\n"
        f"{EMOJI['sum']} *Tổng điểm:* {total} | *Kết quả:* {result_display}\n"
        f"──────────────────────────\n"
        f"{EMOJI['prediction']} *Dự đoán phiên {next_session_id}:* {prediction}\n"
        f"{EMOJI['target']} *Khuyến nghị:* Đặt cược `{prediction}`\n"
        f"──────────────────────────\n"
        f"{EMOJI['clock']} *Thời gian:* `{current_time}`\n"
        f"{EMOJI['trend']} *Xu hướng:* `{trend}`\n"
        f"══════════════════════════\n"
        f"*✨ Cre: Trường Đông & Vinh Máy Cày ✨*"
    )

# ====== GỬI DỰ ĐOÁN ======
def send_prediction():
    global last_phien
    data = get_sunwin_data()
    if data and data["phien"] != last_phien:
        history_results.append(data.get("ket_qua"))  # Lưu kết quả để tính xu hướng
        msg = format_message(data)
        bot.send_message(GROUP_ID, msg, parse_mode="Markdown")
        last_phien = data["phien"]


# ====== LUỒNG CHẠY BOT ======
def bot_loop():
    global bot_running
    while bot_running:
        send_prediction()
        time.sleep(5)

# ====== LỆNH /start ======
@bot.message_handler(commands=['start'])
def cmd_start(message):
    bot.send_message(message.chat.id, "✅ Bot dự đoán SunWin sẵn sàng.\nDùng /run để bắt đầu, /stop để dừng.")

# ====== LỆNH CHẠY BOT ======
@bot.message_handler(commands=['run'])
def cmd_run(message):
    global bot_running
    if message.from_user.id in ADMIN_IDS:
        if not bot_running:
            bot_running = True
            threading.Thread(target=bot_loop, daemon=True).start()
            bot.send_message(message.chat.id, "🚀 Bot dự đoán bắt đầu chạy!")
        else:
            bot.send_message(message.chat.id, "⚠ Bot đang chạy rồi.")
    else:
        bot.send_message(message.chat.id, "❌ Bạn không có quyền dùng lệnh này.")

# ====== LỆNH DỪNG BOT ======
@bot.message_handler(commands=['stop'])
def cmd_stop(message):
    global bot_running
    if message.from_user.id in ADMIN_IDS:
        bot_running = False
        bot.send_message(message.chat.id, "⏹ Bot đã dừng.")
    else:
        bot.send_message(message.chat.id, "❌ Bạn không có quyền dùng lệnh này.")

# ====== CHẠY BOT ======
print("Bot đang chạy lệnh...")
bot.infinity_polling()
