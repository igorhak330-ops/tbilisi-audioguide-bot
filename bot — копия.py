import telebot
import json
import os
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ========== НАСТРОЙКИ ==========
TOKEN = '8202436906:AAHd7yXQghBByrZWUMOJdZyPXUkJPyNMqlk'  # Замени на свой токен от BotFather
bot = telebot.TeleBot(TOKEN)

# Хранилище состояний пользователей
# { chat_id: { 'step': step_id, 'message_id': message_id } }
user_data = {}

# Загрузка контента из JSON
def load_data():
    with open('data.json', 'r', encoding='utf-8') as f:
        return json.load(f)

DATA = load_data()
STEPS = DATA['steps']
DONATION_LINK = DATA.get('donation_link', '')

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def get_step(step_id):
    for step in STEPS:
        if step['step_id'] == step_id:
            return step
    return None

def delete_previous_message(chat_id):
    """Удаляет предыдущее сообщение бота в этом чате"""
    if chat_id in user_data and 'message_id' in user_data[chat_id]:
        try:
            bot.delete_message(chat_id, user_data[chat_id]['message_id'])
        except Exception:
            pass  # Если не удалось удалить (сообщение старое и т.д.) — игнорируем

def send_step(chat_id, step_id):
    """Отправить пользователю шаг (с удалением предыдущего)"""
    step = get_step(step_id)
    if not step:
        return
    
    # Удаляем предыдущее сообщение бота
    delete_previous_message(chat_id)
    
    # Создаём клавиатуру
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
    
    # Отправляем новое сообщение
    sent_message = None
    
    if step.get('photo') and len(step['photo']) > 0:
        try:
            with open(step['photo'][0], 'rb') as photo:
                sent_message = bot.send_photo(chat_id, photo, caption=step['text'], parse_mode=None, reply_markup=markup, timeout=30)
        except Exception as e:
            sent_message = bot.send_message(chat_id, f"📷 Фото временно недоступно\n\n{step['text']}", parse_mode=None, reply_markup=markup)
        
        # Дополнительные фото (не удаляем их, они просто отправляются)
        for i in range(1, len(step['photo'])):
            try:
                with open(step['photo'][i], 'rb') as photo:
                    bot.send_photo(chat_id, photo, timeout=30)
            except Exception:
                pass
    else:
        sent_message = bot.send_message(chat_id, step['text'], parse_mode=None, reply_markup=markup)
    
    # Сохраняем ID отправленного сообщения и текущий шаг
    if sent_message:
        user_data[chat_id] = {
            'step': step_id,
            'message_id': sent_message.message_id
        }

def send_audio(chat_id, step_id):
    """Отправить аудио для текущего шага"""
    step = get_step(step_id)
    if step and step.get('audio'):
        try:
            with open(step['audio'], 'rb') as audio:
                bot.send_audio(chat_id, audio, title=f"Шаг {step_id}: {step['name']}")
        except FileNotFoundError:
            bot.send_message(chat_id, f"🎧 Аудио не найдено: {step['audio']}")
    else:
        bot.send_message(chat_id, "🎧 Аудио для этого шага пока не загружено.")

# ========== ОБРАБОТЧИКИ КОМАНД ==========
@bot.message_handler(commands=['start'])
def start_command(message):
    chat_id = message.chat.id
    # Очищаем данные пользователя
    if chat_id in user_data:
        del user_data[chat_id]
    send_step(chat_id, 1)

@bot.message_handler(commands=['restart'])
def restart_command(message):
    chat_id = message.chat.id
    if chat_id in user_data:
        del user_data[chat_id]
    send_step(chat_id, 1)

# ========== ОБРАБОТЧИКИ КНОПОК ==========
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    chat_id = call.message.chat.id
    data = call.data
    
    # Обработка навигации
    if data.startswith('next_'):
        current_step_id = int(data.split('_')[1])
        next_step_id = current_step_id + 1
        if next_step_id <= len(STEPS):
            send_step(chat_id, next_step_id)
        else:
            bot.answer_callback_query(call.id, "🏁 Это был последний шаг маршрута. Спасибо!")
    
    elif data.startswith('back_'):
        current_step_id = int(data.split('_')[1])
        prev_step_id = current_step_id - 1
        if prev_step_id >= 1:
            send_step(chat_id, prev_step_id)
        else:
            bot.answer_callback_query(call.id, "📍 Это первый шаг")
    
    elif data.startswith('audio_'):
        step_id = int(data.split('_')[1])
        send_audio(chat_id, step_id)
        bot.answer_callback_query(call.id)  # Просто закрываем уведомление
    
    elif data == 'donate':
        if DONATION_LINK:
            bot.send_message(chat_id, f"🙏 Спасибо!\n\nПоддержать: {DONATION_LINK}")
        else:
            bot.send_message(chat_id, "🙏 Спасибо за благодарность!")
        bot.answer_callback_query(call.id)
    
    else:
        bot.answer_callback_query(call.id)

# ========== ЗАПУСК ==========
if __name__ == '__main__':
    print("🤖 Бот запущен и ждёт команды...")
    bot.infinity_polling()