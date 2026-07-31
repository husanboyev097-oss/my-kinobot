import os
import sqlite3
import logging
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from flask import Flask
from threading import Thread

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = "8694015145:AAEfxgdePMwdWQJ7Mon0bvgw2LkAUUtCF1U"
ADMIN_ID = 8557802581
BOT_USERNAME = "@Johon_kinolari_uzb_bot"

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask('')

@app.route('/')
def home():
    return "Bot is running 24/7!"

def run_web():
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8080)))

def init_db():
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS movies (
                code TEXT PRIMARY KEY,
                file_id TEXT,
                caption TEXT,
                views INTEGER DEFAULT 0
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                fullname TEXT,
                balance INTEGER DEFAULT 0,
                is_premium INTEGER DEFAULT 0,
                is_blocked INTEGER DEFAULT 0
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS channels (
                channel_username TEXT PRIMARY KEY
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                admin_id INTEGER PRIMARY KEY
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS promo (
                code TEXT PRIMARY KEY,
                reward INTEGER
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS temp_movie (
                admin_id INTEGER PRIMARY KEY,
                code TEXT,
                caption TEXT
            )
        ''')
        conn.commit()

init_db()

def is_admin(user_id):
    if user_id == ADMIN_ID:
        return True
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT admin_id FROM admins WHERE admin_id = ?", (user_id,))
        return cursor.fetchone() is not None

def get_required_channels():
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT channel_username FROM channels")
        return [row[0] for row in cursor.fetchall()]

def check_subscribes(user_id):
    if is_admin(user_id):
        return True
    channels = get_required_channels()
    for channel in channels:
        try:
            member = bot.get_chat_member(channel, user_id)
            if member.status in ['left', 'kicked']:
                return False
        except Exception:
            return False
    return True

def register_user(message):
    user_id = message.from_user.id
    username = message.from_user.username or ""
    fullname = message.from_user.first_name or ""
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT is_blocked FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if not row:
            cursor.execute("INSERT INTO users (user_id, username, fullname) VALUES (?, ?, ?)", (user_id, username, fullname))
            conn.commit()
        elif row[0] == 1:
            cursor.execute("UPDATE users SET is_blocked = 0 WHERE user_id = ?", (user_id,))
            conn.commit()

def main_menu(user_id):
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(KeyboardButton("🎬 Kino qidirish (Kod orqali)"), KeyboardButton("🔥 Top Kinolar"))
    markup.row(KeyboardButton("⭐ Premium Obuna"), KeyboardButton("👤 Profilim"))
    markup.row(KeyboardButton("🎁 Promokod"), KeyboardButton("📞 Qo'llab-quvvatlash"))
    if is_admin(user_id):
        markup.row(KeyboardButton("👑 Admin Panel"))
    return markup

def sub_markup():
    markup = InlineKeyboardMarkup()
    channels = get_required_channels()
    for ch in channels:
        markup.add(InlineKeyboardButton("📢 Obuna bo'lish", url=f"https://t.me/{ch.replace('@', '')}"))
    markup.add(InlineKeyboardButton("✅ Tekshirish", callback_data="check_sub"))
    return markup

@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    register_user(message)
    if not check_subscribes(user_id):
        bot.send_message(
            message.chat.id,
            f"❌ Kechirasiz, {BOT_USERNAME} botidan foydalanish uchun ushbu kanallarga obuna bo'lishingiz kerak.",
            reply_markup=sub_markup()
        )
        return
    text = (
        f"🤖 Salom, {message.from_user.first_name}!\n\n"
        f"⚡️ {BOT_USERNAME} rasmiy kino botiga xush kelibsiz.\n"
        "🎬 Kinoni ko'rish uchun uning kodini yuboring (masalan: 1, 2, 3)."
    )
    bot.send_message(message.chat.id, text, reply_markup=main_menu(user_id))

@bot.message_handler(commands=['panel'])
def admin_panel_command(message):
    if not is_admin(message.from_user.id):
        return
    show_admin_panel(message.chat.id, is_new=True)

def show_admin_panel(chat_id, message_id=None, is_new=False):
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("📊 Statistika", callback_data="admin_stats"),
               InlineKeyboardButton("🎬 Kino qo'shish", callback_data="admin_add_movie"),
               InlineKeyboardButton("🗑 Kino o'chirish", callback_data="admin_del_movie"))
    markup.row(InlineKeyboardButton("📢 Kanal ulash", callback_data="admin_add_channel"),
               InlineKeyboardButton("❌ Kanal uzish", callback_data="admin_del_channel"),
               InlineKeyboardButton("📋 Kanallar ro'yxati", callback_data="admin_list_channels"))
    markup.row(InlineKeyboardButton("👥 Adminlar", callback_data="admin_admins"),
               InlineKeyboardButton("🚫 Ban berish", callback_data="admin_ban"),
               InlineKeyboardButton("🟢 Bandan olish", callback_data="admin_unban"))
    markup.row(InlineKeyboardButton("📢 Post tarqatish", callback_data="admin_post"),
               InlineKeyboardButton("🎁 Promokod", callback_data="admin_promo"))
    
    text = f"👑 {BOT_USERNAME} Boshqaruv paneli.\nKerakli bo'limni tanlang:"
    if is_new:
        bot.send_message(chat_id, text, reply_markup=markup)
    else:
        try:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
        except Exception:
            bot.send_message(chat_id, text, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: True)
def callbacks(call):
    user_id = call.from_user.id
    data = call.data
    if data == "check_sub":
        if check_subscribes(user_id):
            bot.delete_message(call.message.chat.id, call.message.message_id)
            text = "🎉 Rahmat! Obuna tasdiqlandi.\n🎬 Kinoni ko'rish uchun uning kodini yuboring."
            bot.send_message(call.message.chat.id, text, reply_markup=main_menu(user_id))
        else:
            bot.answer_callback_query(call.id, "❌ Siz hali hamma kanalga obuna bo'lmadingiz!", show_alert=True)
    elif is_admin(user_id):
        if data == "admin_stats":
            with sqlite3.connect("megabot.db") as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM users")
                u_count = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM users WHERE is_blocked = 1")
                b_count = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM movies")
                m_count = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM channels")
                c_count = cursor.fetchone()[0]
            text = (
                f"📊 {BOT_USERNAME} statistikasi:\n\n"
                f"👥 Jami foydalanuvchilar: {u_count} ta\n"
                f"🚫 Bloklanganlar: {b_count} ta\n"
                f"🎬 Jami kinolar: {m_count} ta\n"
                f"📢 Majburiy kanallar: {c_count} ta"
            )
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("🔙 Orqaga", callback_data="admin_back"))
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
        elif data == "admin_add_movie":
            bot.delete_message(call.message.chat.id, call.message.message_id)
            msg = bot.send_message(call.message.chat.id, "🎬 Kino qo'shish uchun kino kodini yuboring (masalan: 1):")
            bot.register_next_step_handler(msg, step_movie_code)
        elif data == "admin_del_movie":
            msg = bot.send_message(call.message.chat.id, "🗑 O'chirmoqchi bo'lgan kino kodini yuboring (masalan: 1):")
            bot.register_next_step_handler(msg, process_delete_movie)
        elif data == "admin_add_channel":
            bot.delete_message(call.message.chat.id, call.message.message_id)
            msg = bot.send_message(call.message.chat.id, "📢 Qo'shmoqchi bo'lgan kanal username'ini yuboring (masalan: @kanal_nomi):")
            bot.register_next_step_handler(msg, save_new_channel)
        elif data == "admin_del_channel":
            channels = get_required_channels()
            if not channels:
                bot.answer_callback_query(call.id, "⚠️ Hozircha ulangan kanallar yo'q.", show_alert=True)
                return
            markup = InlineKeyboardMarkup()
            for ch in channels:
                markup.add(InlineKeyboardButton(f"🗑 O'chirish: {ch}", callback_data=f"del_ch_{ch}"))
            markup.add(InlineKeyboardButton("🔙 Orqaga", callback_data="admin_back"))
            bot.edit_message_text("❌ O'chirmoqchi bo'lgan kanalni tanlang:", call.message.chat.id, call.message.message_id, reply_markup=markup)
        elif data == "admin_list_channels":
            channels = get_required_channels()
            txt = "📋 Ulangan kanallar ro'yxati:\n\n"
            if channels:
                for i, ch in enumerate(channels, 1):
                    txt += f"{i}. {ch}\n"
            else:
                txt += "Hozircha ulangan kanallar mavjud emas."
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("🔙 Orqaga", callback_data="admin_back"))
            bot.edit_message_text(txt, call.message.chat.id, call.message.message_id)
        elif data == "admin_admins":
            with sqlite3.connect("megabot.db") as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT admin_id FROM admins")
                admins = [row[0] for row in cursor.fetchall()]
            txt = f"👑 Asosiy Admin ID: {ADMIN_ID}\n\n📋 Qo'shimcha adminlar:\n" + ("\n".join([str(a) for a in admins]) if admins else "Qo'shimcha adminlar yo'q.")
            markup = InlineKeyboardMarkup()
            markup.row(InlineKeyboardButton("➕ Admin qo'shish", callback_data="add_admin_step"), InlineKeyboardButton("➖ Admin o'chirish", callback_data="del_admin_step"))
            markup.add(InlineKeyboardButton("🔙 Orqaga", callback_data="admin_back"))
            bot.edit_message_text(txt, call.message.chat.id, call.message.message_id, reply_markup=markup)
        elif data == "add_admin_step":
            msg = bot.send_message(call.message.chat.id, "➕ Qo'shmoqchi bo'lgan foydalanuvchining ID raqamini yuboring:")
            bot.register_next_step_handler(msg, process_add_admin)
        elif data == "del_admin_step":
            msg = bot.send_message(call.message.chat.id, "➖ O'chirmoqchi bo'lgan admin ID raqamini yuboring:")
            bot.register_next_step_handler(msg, process_del_admin)
        elif data == "admin_ban":
            msg = bot.send_message(call.message.chat.id, "🚫 Bloklamoqchi bo'lgan foydalanuvchi ID raqamini yuboring:")
            bot.register_next_step_handler(msg, process_ban_user)
        elif data == "admin_unban":
            msg = bot.send_message(call.message.chat.id, "🟢 Bandan chiqarmoqchi bo'lgan foydalanuvchi ID raqamini yuboring:")
            bot.register_next_step_handler(msg, process_unban_user)
        elif data == "admin_post":
            msg = bot.send_message(call.message.chat.id, "📢 Hammaga yuborish uchun xabar (matn, rasm yoki video) yuboring:")
            bot.register_next_step_handler(msg, process_broadcast)
        elif data == "admin_promo":
            msg = bot.send_message(call.message.chat.id, "🎁 Promokod yaratish (Format: KOD SUMMA):\nMasalan: YANGIYIL 10000")
            bot.register_next_step_handler(msg, process_create_promo)
        elif data.startswith("del_ch_"):
            ch_to_del = data.replace("del_ch_", "")
            with sqlite3.connect("megabot.db") as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM channels WHERE channel_username = ?", (ch_to_del,))
                conn.commit()
            bot.answer_callback_query(call.id, f"✅ {ch_to_del} o'chirildi!", show_alert=True)
            show_admin_panel(call.message.chat.id, call.message.message_id)
        elif data == "admin_back":
            show_admin_panel(call.message.chat.id, call.message.message_id)

def step_movie_code(message):
    if not is_admin(message.from_user.id):
        return
    code = message.text.strip()
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("REPLACE INTO temp_movie (admin_id, code) VALUES (?, ?)", (message.from_user.id, code))
        conn.commit()
    msg = bot.reply_to(message, f"✅ Kod saqlandi: {code}\n\nEndi kinoning nomini (caption) yuboring:")
    bot.register_next_step_handler(msg, step_movie_title)

def step_movie_title(message):
    if not is_admin(message.from_user.id):
        return
    title = message.text.strip()
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE temp_movie SET caption = ? WHERE admin_id = ?", (title, message.from_user.id))
        conn.commit()
    msg = bot.reply_to(message, f"✅ Nomi saqlandi: {title}\n\nEndi oxirida shu kino videosini (yoki faylini) yuboring:")
    bot.register_next_step_handler(msg, step_movie_video)

def step_movie_video(message):
    if not is_admin(message.from_user.id):
        return
    file_id = None
    if message.video:
        file_id = message.video.file_id
    elif message.document:
        file_id = message.document.file_id
    if not file_id:
        msg = bot.reply_to(message, "❌ Bu video yoki fayl emas! Iltimos, kino videosini yuboring:")
        bot.register_next_step_handler(msg, step_movie_video)
        return
    admin_id = message.from_user.id
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT code, caption FROM temp_movie WHERE admin_id = ?", (admin_id,))
        row = cursor.fetchone()
        if row:
            code, title = row
            cursor.execute("REPLACE INTO movies (code, file_id, caption) VALUES (?, ?, ?)", (code, file_id, title))
            cursor.execute("DELETE FROM temp_movie WHERE admin_id = ?", (admin_id,))
            conn.commit()
            bot.reply_to(message, f"🎉 {code}-kodli {title} kinosi {BOT_USERNAME} bazasiga saqlandi!")
        else:
            bot.reply_to(message, "❌ Xatolik yuz berdi. Qaytadan urinib ko'ring.")

def process_delete_movie(message):
    if not is_admin(message.from_user.id):
        return
    code = message.text.strip()
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM movies WHERE code = ?", (code,))
        conn.commit()
    bot.reply_to(message, f"✅ {code}-kodli kino bazadan o'chirildi!")

def save_new_channel(message):
    if not is_admin(message.from_user.id):
        return
    ch_name = message.text.strip()
    if not ch_name.startswith("@"):
        bot.reply_to(message, "❌ Kanal username'i @ bilan boshlanishi kerak!")
        return
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO channels (channel_username) VALUES (?)", (ch_name,))
        conn.commit()
    bot.reply_to(message, f"✅ {ch_name} kanaliga majburiy obuna ulandi!")

def process_add_admin(message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        new_a = int(message.text.strip())
        with sqlite3.connect("megabot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR IGNORE INTO admins (admin_id) VALUES (?)", (new_a,))
            conn.commit()
        bot.reply_to(message, f"✅ {new_a} ID raqamli foydalanuvchi admin qilindi!")
    except Exception:
        bot.reply_to(message, "❌ Noto'g'ri ID!")

def process_del_admin(message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        del_a = int(message.text.strip())
        with sqlite3.connect("megabot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM admins WHERE admin_id = ?", (del_a,))
            conn.commit()
        bot.reply_to(message, f"✅ {del_a} adminlikdan olib tashlandi!")
    except Exception:
        bot.reply_to(message, "❌ Noto'g'ri ID!")

def process_ban_user(message):
    if not is_admin(message.from_user.id):
        return
    try:
        b_id = int(message.text.strip())
        with sqlite3.connect("megabot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET is_blocked = 1 WHERE user_id = ?", (b_id,))
            conn.commit()
        bot.reply_to(message, f"✅ {b_id} ID raqamli foydalanuvchi bloklandi!")
    except Exception:
        bot.reply_to(message, "❌ Xatolik!")

def process_unban_user(message):
    if not is_admin(message.from_user.id):
        return
    try:
        u_id = int(message.text.strip())
        with sqlite3.connect("megabot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET is_blocked = 0 WHERE user_id = ?", (u_id,))
            conn.commit()
        bot.reply_to(message, f"✅ {u_id} bandan chiqarildi!")
    except Exception:
        bot.reply_to(message, "❌ Xatolik!")

def process_broadcast(message):
    if not is_admin(message.from_user.id):
        return
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE is_blocked = 0")
        users = cursor.fetchall()
    success = 0
    for u in users:
        try:
            bot.copy_message(u[0], message.chat.id, message.message_id)
            success += 1
        except Exception:
            pass
    bot.reply_to(message, f"✅ Xabar {success} ta foydalanuvchiga tarqatildi!")

def process_create_promo(message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.strip().split()
        p_code = parts[0]
        reward = int(parts[1])
        with sqlite3.connect("megabot.db") as conn:
            cursor = conn.cursor()
            cursor.execute("REPLACE INTO promo (code, reward) VALUES (?, ?)", (p_code, reward))
            conn.commit()
        bot.reply_to(message, f"✅ {p_code} nomli {reward} so'mlik promokod yaratildi!")
    except Exception:
        bot.reply_to(message, "❌ Format xato! Masalan: KOD 5000")

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    user_id = message.from_user.id
    with sqlite3.connect("megabot.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT is_blocked FROM users WHERE user_id = ?", (user_id,))
        res = cursor.fetchone()
        if res and res[0] == 1:
            bot.send_message(message.chat.id, f"❌ Siz {BOT_USERNAME} botidan bloklangansiz.")
            return

    if not check_subscribes(user_id):
        bot.send_message(
            message.chat.id,
            f"❌ Kechirasiz, {BOT_USERNAME} botidan foydalanish uchun ushbu kanallarga obuna bo'lishingiz kerak.",
            reply_markup=sub_markup()
        
