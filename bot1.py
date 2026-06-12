import telebot
import json
import sqlite3
from datetime import datetime
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = '8202436906:AAHd7yXQghBByrZWUMOJdZyPXUkJPyNMqlk'
bot = telebot.TeleBot(TOKEN)

# ========== БАЗА ДАННЫХ ==========
DB_NAME = 'statistics.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            event_type TEXT,
            step_id INTEGER,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def log_event(user_id, username, event_type, step_id=None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO events (user_id, username, event_type, step_id, timestamp)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, username, event_type, step_id, datetime.now()))
    conn.commit()
    conn.close()

init_db()

# ========== ЗАГРУЗКА КОНТЕНТА ==========
def load_data():
    with open('data.json', 'r', encoding='utf-8') as f:
        return json.load(f)

DATA = load_data()
STEPS = DATA['steps']
DONATION_LINK = DATA.get('donation_link', '')

def get_step(step_id):
    for step in STEPS:
        if step['step_id'] == step_id:
            return step
    return None

# ========== ОТПРАВКА ШАГОВ ==========
def send_step(chat_id, step_id, user_id=None, username=None):
    step = get_step(step_id)
    if not step:
        return
    
    if user_id:
        log_event(user_id, username, 'step', step_id)
    
    markup = InlineKeyboardMarkup(row_width=3)
    buttons = []
    
    for btn in step['buttons']:
        if btn['action'] == 'play_audio':
            callback_data = f"audio_{step_id}"
        elif btn['action'] == 'next':
            callback_data = f"next_{step_id}"
        elif btn['action'] == 'back':
            callback_data = f"back_{step_id}"
        elif btn['action'] == 'donate':
            callback_data = "donate"
        else:
            callback_data = btn['action']
        buttons.append(InlineKeyboardButton(btn['text'], callback_data=callback_data))
    
    markup.add(*buttons)
    
    if step.get('photo') and len(step['photo']) > 0:
        try:
            with open(step['photo'][0], 'rb') as photo:
                bot.send_photo(chat_id, photo, caption=step['text'], parse_mode=None, reply_markup=markup)
        except Exception:
            bot.send_message(chat_id, step['text'], parse_mode=None, reply_markup=markup)
        for i in range(1, len(step['photo'])):
            try:
                with open(step['photo'][i], 'rb') as photo:
                    bot.send_photo(chat_id, photo)
            except:
                pass
    else:
        bot.send_message(chat_id, step['text'], parse_mode=None, reply_markup=markup)

def send_audio(chat_id, step_id, user_id=None, username=None):
    step = get_step(step_id)
    if step and step.get('audio'):
        if user_id:
            log_event(user_id, username, 'audio', step_id)
        try:
            with open(step['audio'], 'rb') as audio:
                bot.send_audio(chat_id, audio, title=f"Шаг {step_id}")
        except:
            bot.send_message(chat_id, "🎧 Аудио временно недоступно")

# ========== КОМАНДЫ ==========
@bot.message_handler(commands=['start'])
def start_command(message):
    log_event(message.from_user.id, message.from_user.username or message.from_user.first_name, 'start', 1)
    send_step(message.chat.id, 1, message.from_user.id, message.from_user.username or message.from_user.first_name)

@bot.message_handler(commands=['stats'])
def stats_command(message):
    ADMIN_ID = 1317085296
    if message.from_user.id != ADMIN_ID:
        bot.send_message(message.chat.id, "⛔ Нет доступа")
        return
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(DISTINCT user_id) FROM events')
    total = cursor.fetchone()[0]
    cursor.execute('SELECT DATE(timestamp), COUNT(DISTINCT user_id), COUNT(*) FROM events WHERE timestamp >= DATE("now", "-7 days") GROUP BY DATE(timestamp) ORDER BY DATE(timestamp) DESC')
    stats = cursor.fetchall()
    conn.close()
    
    result = f"📊 Пользователей: {total}\n\n"
    for day, users, events in stats:
        result += f"{day}: {users} чел, {events} событий\n"
    bot.send_message(message.chat.id, result)

# ========== КНОПКИ ==========
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    chat_id = call.message.chat.id
    data = call.data
    user_id = call.from_user.id
    username = call.from_user.username or call.from_user.first_name
    
    bot.answer_callback_query(call.id)
    
    if data.startswith('next_'):
        step_id = int(data.split('_')[1])
        if step_id < len(STEPS):
            log_event(user_id, username, 'next', step_id + 1)
            send_step(chat_id, step_id + 1, user_id, username)
    elif data.startswith('back_'):
        step_id = int(data.split('_')[1])
        if step_id > 1:
            log_event(user_id, username, 'back', step_id - 1)
            send_step(chat_id, step_id - 1, user_id, username)
    elif data.startswith('audio_'):
        step_id = int(data.split('_')[1])
        log_event(user_id, username, 'play_audio', step_id)
        send_audio(chat_id, step_id, user_id, username)
    elif data == 'donate':
        log_event(user_id, username, 'donate', None)
        if DONATION_LINK:
            bot.send_message(chat_id, f"🙏 {DONATION_LINK}")

# ========== ЗАПУСК ==========
if __name__ == '__main__':
    print("✅ Бот запущен")
    bot.infinity_polling()