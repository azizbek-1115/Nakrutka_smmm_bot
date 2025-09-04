# -*- coding: utf-8 -*-
import asyncio
import aiosqlite
import secrets
import random
import string
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

# ==========================
# KONFIGURATSIYA
# ==========================
TOKEN = "7537630354:AAGE9IdJbhnL2pQu6x7GwoNz-EqYicDDEAg"
ADMIN_ID = 7750080193  # Bu yerga admin ID ni qo'ying
CARD_NUMBER = "+992878404200"  # Bu yerga karta raqamni qo'ying
CARD_HOLDER = "новей клиент"  # Karta egasining ismi

# KANAL ID (kanal username yoki ID)
CHANNEL_ID = "@ilovalarolami7"  # Bu yerga kanal ID yoki username ni qo'ying

BOT_TYPES = {
    "kino": 240,
    "nakrutka": 200,
    "musiqa": 250,
    "tarjimon": 220,
    "taqvim": 200,
    "konstruktor": 300,
    "chatbot": 500
}

# Instagram akkaunt narxlari
INSTAGRAM_ACCOUNTS = {
    "premium": {"price": 500, "description": "Premium akkaunt (yaxshi sifat)"},
    "standard": {"price": 300, "description": "Standard akkaunt"},
    "basic": {"price": 150, "description": "Boshlang'ich akkaunt"}
}

# ==========================
# Bazani yaratish
# ==========================
async def init_db():
    async with aiosqlite.connect("bot.db") as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS users (
                            user_id INTEGER PRIMARY KEY,
                            username TEXT,
                            balance INTEGER DEFAULT 0,
                            vip INTEGER DEFAULT 0,
                            vip_end_date TEXT,
                            points INTEGER DEFAULT 0
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS promocodes (
                            code TEXT PRIMARY KEY,
                            amount INTEGER
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            task TEXT,
                            points INTEGER,
                            task_type TEXT DEFAULT 'manual'
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS user_tasks (
                            user_id INTEGER,
                            task_id INTEGER,
                            status TEXT DEFAULT 'pending',
                            proof TEXT,
                            PRIMARY KEY (user_id, task_id)
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS deposits (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER,
                            amount INTEGER,
                            photo_id TEXT,
                            status TEXT DEFAULT 'pending'
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS admins (
                            user_id INTEGER PRIMARY KEY,
                            username TEXT,
                            level INTEGER DEFAULT 1
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS instagram_accounts (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT,
                            password TEXT,
                            price INTEGER,
                            description TEXT,
                            available INTEGER DEFAULT 1
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS purchased_instagram_accounts (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER,
                            account_id INTEGER,
                            purchase_date TEXT,
                            username TEXT,
                            password TEXT
                            )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS user_bots (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER,
                            bot_token TEXT,
                            bot_type TEXT,
                            created_at TEXT,
                            is_active INTEGER DEFAULT 1
                            )""")
        await db.commit()

# ==========================
# VIP muddatini tekshirish
# ==========================
async def check_vip_expiry():
    """Foydalanuvchilarning VIP muddatini tekshiradi"""
    now = datetime.now()
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT user_id, vip_end_date FROM users WHERE vip=1") as cur:
            rows = await cur.fetchall()
        
        for user_id, vip_end_date_str in rows:
            if vip_end_date_str:
                try:
                    vip_end_date = datetime.fromisoformat(vip_end_date_str)
                    if now > vip_end_date:
                        await db.execute("UPDATE users SET vip=0 WHERE user_id=?", (user_id,))
                except ValueError:
                    pass
        await db.commit()

# ==========================
# Asosiy menyu
# ==========================
async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    # VIP muddatini tekshirish
    await check_vip_expiry()
    
    keyboard = [
        [InlineKeyboardButton("👤 Profil", callback_data="profile")],
        [InlineKeyboardButton("🏆 Reyting", callback_data="ranking")],
        [InlineKeyboardButton("🤖 Bot yaratish", callback_data="create_bot")],
        [InlineKeyboardButton("💎 VIP sotib olish", callback_data="vip")],
        [InlineKeyboardButton("🎁 Promocod", callback_data="promocod")],
        [InlineKeyboardButton("📩 Murojaat", callback_data="support")],
        [InlineKeyboardButton("💰 Pul kiritish", callback_data="deposit")],
        [InlineKeyboardButton("🔗 Referal", callback_data="referral")],
        [InlineKeyboardButton("📋 Vazifalar", callback_data="tasks")],
        [InlineKeyboardButton("📱 Instagram akkaunt", callback_data="instagram_accounts")],
    ]
    # Admin bo'limini faqat admin uchun ko'rsatish
    if user.id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton("🛠 Admin bo‘limi", callback_data="admin")])

    # Xabarni yuborish
    if hasattr(update, 'callback_query') and update.callback_query:
        await update.callback_query.message.edit_text(
            f"Salom, {user.first_name}!\n\nSizning referal linkingiz: t.me/{context.bot.username}?start={user.id}\n"
            f"Quyidagi bo‘limlardan birini tanlang:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        # /start komandasi uchun
        await update.message.reply_text(
            f"Salom, {user.first_name}!\n\nSizning referal linkingiz: t.me/{context.bot.username}?start={user.id}\n"
            f"Quyidagi bo‘limlardan birini tanlang:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

# ==========================
# /start komandasi
# ==========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args
    referer_id = None
    if args:
        try:
            referer_id = int(args[0])
        except ValueError:
            referer_id = None

    async with aiosqlite.connect("bot.db") as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?,?)",
                         (user.id, user.username))
        if referer_id and referer_id != user.id:
            await db.execute("UPDATE users SET points=points+10 WHERE user_id=?", (referer_id,))
        await db.commit()

    # Foydalanuvchi start bosganda menyu chiqsin
    await main_menu(update, context)

# ==========================
# Bot yaratish
# ==========================
async def create_bot_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    for bot_type, cost in BOT_TYPES.items():
        keyboard.append([InlineKeyboardButton(f"{bot_type.capitalize()} bot — {cost} ball", callback_data=f"bot_{bot_type}")])
    
    if hasattr(update, 'callback_query') and update.callback_query:
        await update.callback_query.message.edit_text("🤖 Qaysi turdagi bot yaratmoqchisiz?", reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text("🤖 Qaysi turdagi bot yaratmoqchisiz?", reply_markup=InlineKeyboardMarkup(keyboard))

async def bot_type_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    bot_type = query.data.replace("bot_", "")
    cost = BOT_TYPES[bot_type]

    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT points FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    if not row:
        await query.message.edit_text("❌ Foydalanuvchi topilmadi!")
        return
        
    user_points = row[0]

    if user_points < cost:
        await query.message.edit_text(f"❌ Sizda yetarli ball yo‘q. Sizda {user_points} ball bor, kerak: {cost}")
        return

    async with aiosqlite.connect("bot.db") as db:
        await db.execute("UPDATE users SET points=points-? WHERE user_id=?", (cost, user_id))
        await db.commit()

    bot_token = secrets.token_hex(16)
    
    # Bot ma'lumotlarini saqlash
    created_at = datetime.now().isoformat()
    async with aiosqlite.connect("bot.db") as db:
        await db.execute("INSERT INTO user_bots (user_id, bot_token, bot_type, created_at) VALUES (?,?,?,?)",
                        (user_id, bot_token, bot_type, created_at))
        await db.commit()

    await query.message.edit_text(
        f"🎉 Siz {bot_type.capitalize()} bot yaratdingiz!\n\n"
        f"Token: `{bot_token}`\n\n"
        f"⚠️ Eslatma: Siz ushbu token bilan o'zingizning botlaringizni Telegramda yaratishingiz kerak.\n"
        f"Token: {bot_token}\n\n"
        f"Bot kodini o'rnatish uchun quyidagi qo'llanmani ko'ring:\n"
        f"https://core.telegram.org/bots/tutorial",
        parse_mode="Markdown"
    )
    
    # Kanalga xabar yuborish
    try:
        await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=f"🆕 Yangi bot yaratildi!\n\n"
                 f"Foydalanuvchi: @{query.from_user.username or query.from_user.first_name}\n"
                 f"Bot turi: {bot_type.capitalize()}\n"
                 f"Token: `{bot_token}`",
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Kanalga xabar yuborishda xatolik: {e}")

# ==========================
# Pul kiritish
# ==========================
async def show_deposit_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    deposit_text = f"""💰 Pul kiritish bo‘limi

Karta raqami: `{CARD_NUMBER}`
Karta egasi: {CARD_HOLDER}

To'lov qilgandan so'ng quyidagilarni yuboring:
1. To'lov summasini yozing (somoni)
2. To'lov chekini rasm sifatida yuboring

Minimal to'lov: 5 somoni"""

    await update.callback_query.message.edit_text(deposit_text, parse_mode="Markdown")

async def deposit_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    try:
        amount = int(update.message.text)
        if amount <= 0:
            await update.message.reply_text("❌ Iltimos, to'g'ri summani kiriting!")
            return
    except ValueError:
        await update.message.reply_text("❌ Iltimos, faqat raqam kiriting!")
        return

    context.user_data['deposit_amount'] = amount
    await update.message.reply_text("📸 To'lov chekini yuboring:")

async def deposit_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    amount = context.user_data.get('deposit_amount')
    
    if not amount:
        await update.message.reply_text("❌ Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")
        return

    if not update.message.photo:
        await update.message.reply_text("❌ Iltimos, faqat rasm yuboring!")
        return
        
    photo = update.message.photo[-1]
    photo_id = photo.file_id

    # Ma'lumotni bazaga saqlash
    async with aiosqlite.connect("bot.db") as db:
        cursor = await db.execute("INSERT INTO deposits (user_id, amount, photo_id) VALUES (?,?,?)", 
                                 (user_id, amount, photo_id))
        deposit_id = cursor.lastrowid
        await db.commit()

    # Adminga xabar yuborish
    user = update.effective_user
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo_id,
        caption=f"💳 Yangi to'lov so'rovi:\n\n"
                f"Foydalanuvchi: @{user.username or user.first_name}\n"
                f"ID: {user.id}\n"
                f"Summa: {amount} somoni\n"
                f"Vaqti: {update.message.date.strftime('%Y-%m-%d %H:%M')}",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"deposit_accept_{deposit_id}")],
            [InlineKeyboardButton("❌ Rad etish", callback_data=f"deposit_reject_{deposit_id}")]
        ])
    )

    await update.message.reply_text("✅ To'lovingiz qabul qilindi! Admin tekshirib chiqadi.")

# ==========================
# VIP sotib olish
# ==========================
async def buy_vip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # 5 somoni = 1 hafta VIP
    keyboard = [
        [InlineKeyboardButton("5 somoni = 1 hafta VIP", callback_data="vip_5_somoni")],
        [InlineKeyboardButton("Ortga", callback_data="main_menu")]
    ]
    
    await update.callback_query.message.edit_text(
        "💎 VIP sotib olish:\n\n"
        "5 somoni = 1 hafta VIP\n"
        "VIP imkoniyatlari:\n"
        "• Maxsus funksiyalar\n"
        "• Bepul bot yaratish\n"
        "• Maxsus reytingda ko'rinish",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def vip_purchase(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if query.data == "vip_5_somoni":
        # Foydalanuvchining balansini tekshirish
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)) as cur:
                row = await cur.fetchone()
        
        if not row or row[0] < 5:
            await query.message.edit_text("❌ Hisobingizda yetarli mablag' yo'q. Minimal 5 somoni kerak.")
            return
        
        # VIP muddatini hisoblash (1 hafta)
        now = datetime.now()
        vip_end_date = now + timedelta(weeks=1)
        
        # Balansdan yechib olish va VIP berish
        async with aiosqlite.connect("bot.db") as db:
            await db.execute("UPDATE users SET balance=balance-5, vip=1, vip_end_date=? WHERE user_id=?", 
                           (vip_end_date.isoformat(), user_id))
            await db.commit()
        
        await query.message.edit_text(
            f"🎉 Tabriklaymiz! Siz 1 haftalik VIP a'zo bo'ldingiz!\n"
            f"VIP tugash vaqti: {vip_end_date.strftime('%Y-%m-%d %H:%M')}\n"
            f"Hisobingizdan 5 somoni yechildi."
        )

# ==========================
# Ball sotib olish
# ==========================
async def buy_points_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("5 somoni = 3000 ball", callback_data="points_5_somoni")],
        [InlineKeyboardButton("10 somoni = 7000 ball", callback_data="points_10_somoni")],
        [InlineKeyboardButton("20 somoni = 15000 ball", callback_data="points_20_somoni")],
        [InlineKeyboardButton("Ortga", callback_data="main_menu")]
    ]
    
    await update.callback_query.message.edit_text(
        "🎯 Ball sotib olish:\n\n"
        "Tanlovni bajaring:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def points_purchase(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    # Narxlarni aniqlash
    prices = {
        "points_5_somoni": {"amount": 5, "points": 3000},
        "points_10_somoni": {"amount": 10, "points": 7000},
        "points_20_somoni": {"amount": 20, "points": 15000}
    }
    
    if query.data in prices:
        price_info = prices[query.data]
        required_amount = price_info["amount"]
        points_to_add = price_info["points"]
        
        # Foydalanuvchining balansini tekshirish
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)) as cur:
                row = await cur.fetchone()
        
        if not row or row[0] < required_amount:
            await query.message.edit_text(f"❌ Hisobingizda yetarli mablag' yo'q. Minimal {required_amount} somoni kerak.")
            return
        
        # Balansdan yechib olish va ball qo'shish
        async with aiosqlite.connect("bot.db") as db:
            await db.execute("UPDATE users SET balance=balance-?, points=points+? WHERE user_id=?", 
                           (required_amount, points_to_add, user_id))
            await db.commit()
        
        await query.message.edit_text(
            f"🎉 Tabriklaymiz! Sizning hisobingizga {points_to_add} ball qo'shildi!\n"
            f"Hisobingizdan {required_amount} somoni yechildi."
        )

# ==========================
# Instagram akkaunt sotib olish
# ==========================
async def show_instagram_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    query = update.callback_query
    
    # Instagram akkauntlarni olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT id, username, price, description FROM instagram_accounts WHERE available=1") as cur:
            accounts = await cur.fetchall()
    
    text = "📱 Instagram akkaunt sotib olish:\n\n"
    
    for acc_id, username, price, description in accounts:
        text += f"🔹 {username}\n"
        text += f"💰 Narxi: {price} ball\n"
        text += f"📝 Izoh: {description}\n\n"
    
    # Foydalanuvchi ballarini olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT points FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    
    if row:
        text += f"🎯 Sizning ballingiz: {row[0]}"
    
    # Tugmalar
    keyboard = []
    for acc_id, username, price, description in accounts:
        keyboard.append([InlineKeyboardButton(f"{username} - {price} ball", callback_data=f"buy_instagram_{acc_id}")])
    
    keyboard.append([InlineKeyboardButton("⬅️ Ortga", callback_data="main_menu")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def buy_instagram_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    account_id = int(query.data.replace("buy_instagram_", ""))
    
    # Akkaunt ma'lumotlarini olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT username, price, password FROM instagram_accounts WHERE id=?", (account_id,)) as cur:
            row = await cur.fetchone()
    
    if not row:
        await query.message.edit_text("❌ Akkaunt topilmadi!")
        return
    
    username, price, password = row
    
    # Foydalanuvchining ballarini tekshirish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT points FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    
    if not row or row[0] < price:
        await query.message.edit_text(f"❌ Sizda yetarli ball yo'q. Sizda {row[0] if row else 0} ball bor, kerak: {price}")
        return
    
    # Akkauntni sotib olish
    async with aiosqlite.connect("bot.db") as db:
        # Ballarni kamaytirish
        await db.execute("UPDATE users SET points=points-? WHERE user_id=?", (price, user_id))
        
        # Akkaunt sotib olingan deb belgilash
        await db.execute("UPDATE instagram_accounts SET available=0 WHERE id=?", (account_id,))
        
        # Sotib olingan akkauntlarni saqlash
        purchase_date = datetime.now().isoformat()
        await db.execute("INSERT INTO purchased_instagram_accounts (user_id, account_id, purchase_date, username, password) VALUES (?,?,?,?,?)",
                        (user_id, account_id, purchase_date, username, password))
        await db.commit()
    
    # Asosiy adminga xabar yuborish
    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"📱 Yangi Instagram akkaunt sotib olindi:\n\n"
                 f"Foydalanuvchi: @{query.from_user.username or query.from_user.first_name}\n"
                 f"ID: {user_id}\n"
                 f"Username: {username}\n"
                 f"Narxi: {price} ball\n"
                 f"Sana: {purchase_date}"
        )
    except Exception as e:
        print(f"Admin xabar yuborishda xatolik: {e}")
    
    # Foydalanuvchiga akkaunt ma'lumotlarini yuborish
    await query.message.edit_text(
        f"🎉 Tabriklaymiz! Instagram akkaunt sotib olindi!\n\n"
        f"Username: {username}\n"
        f"Password: {password}\n\n"
        f"⚠️ Eslatma: Parolni xavfsiz joyda saqlang!",
        parse_mode="Markdown"
    )
    
    # Barcha foydalanuvchilarga ball berish
    try:
        async with aiosqlite.connect("bot.db") as db:
            # Barcha foydalanuvchilarni olish
            async with db.execute("SELECT user_id FROM users") as cur:
                users = await cur.fetchall()
            
            # Har bir foydalanuvchiga 10 ball qo'shish
            for (user_id,) in users:
                await db.execute("UPDATE users SET points=points+10 WHERE user_id=?", (user_id,))
            await db.commit()
            
            # Foydalanuvchilarga xabar yuborish
            for (user_id,) in users:
                try:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text="🎉 Yangi Instagram akkaunt sotib olingan! Har bir foydalanuvchiga 10 ball qo'shildi!"
                    )
                except:
                    pass  # Foydalanuvchi botni bloklagan bo'lishi mumkin
                    
    except Exception as e:
        print(f"Barcha foydalanuvchilarga ball berishda xatolik: {e}")

# ==========================
# Vazifalar bo'limi
# ==========================
async def show_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    query = update.callback_query
    
    async with aiosqlite.connect("bot.db") as db:
        # Barcha vazifalarni olish
        async with db.execute("SELECT id, task, points, task_type FROM tasks") as cur:
            all_tasks = await cur.fetchall()
        
        # Foydalanuvchi bajargan vazifalarni olish
        async with db.execute("SELECT task_id, status FROM user_tasks WHERE user_id=?", (user_id,)) as cur:
            user_tasks = await cur.fetchall()
    
    # Foydalanuvchi vazifalarini lug'atga o'tkazish
    user_tasks_dict = {task_id: status for task_id, status in user_tasks}
    
    text = "📋 Vazifalar bo‘limi:\n\n"
    
    for task_id, task_text, points, task_type in all_tasks:
        status = user_tasks_dict.get(task_id, "not_started")
        
        if status == "completed":
            text += f"✅ {task_text} — {points} ball (Bajarilgan)\n"
        elif status == "pending":
            text += f"⏳ {task_text} — {points} ball (Ko'rib chiqilmoqda)\n"
        else:
            # Yangi vazifa
            if task_type == "auto":
                # Avtomatik tekshirish uchun tugma
                text += f"🔄 {task_text} — {points} ball\n"
            else:
                # Qo'lda tasdiqlash uchun tugma
                text += f"📝 {task_text} — {points} ball\n"
    
    # Foydalanuvchi ballarini olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT points FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
    
    if row:
        text += f"\n🎯 Sizning ballingiz: {row[0]}"
    
    # Tugmalar
    keyboard = []
    for task_id, task_text, points, task_type in all_tasks:
        status = user_tasks_dict.get(task_id, "not_started")
        if status == "not_started":
            if task_type == "auto":
                keyboard.append([InlineKeyboardButton(f"🔄 {task_text[:20]}...", callback_data=f"auto_task_{task_id}")])
            else:
                keyboard.append([InlineKeyboardButton(f"📝 {task_text[:20]}...", callback_data=f"manual_task_{task_id}")])
    
    keyboard.append([InlineKeyboardButton("⬅️ Ortga", callback_data="main_menu")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# Avtomatik vazifa boshlash
async def start_auto_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    task_id = int(query.data.replace("auto_task_", ""))
    
    # Vazifa ma'lumotlarini olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT task, points FROM tasks WHERE id=?", (task_id,)) as cur:
            row = await cur.fetchone()
    
    if not row:
        await query.message.edit_text("❌ Vazifa topilmadi!")
        return
    
    task_text, points = row
    
    # Foydalanuvchi kanalga obuna bo'lganini tekshirish (masalan)
    try:
        chat_member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
        if chat_member.status in ['member', 'administrator', 'creator']:
            # Vazifa bajarilgan deb belgilash
            async with aiosqlite.connect("bot.db") as db:
                await db.execute("INSERT OR REPLACE INTO user_tasks (user_id, task_id, status) VALUES (?,?,?)",
                               (user_id, task_id, "completed"))
                await db.execute("UPDATE users SET points=points+? WHERE user_id=?", (points, user_id))
                await db.commit()
            
            await query.message.edit_text(f"✅ Tabriklaymiz! Vazifa bajarildi va {points} ball hisobingizga qo'shildi!")
        else:
            await query.message.edit_text("❌ Kanalga obuna bo'lmagansiz! Iltimos, avval kanalga obuna bo'ling.")
    except Exception as e:
        await query.message.edit_text("❌ Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")

# Qo'lda vazifa boshlash
async def start_manual_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    task_id = int(query.data.replace("manual_task_", ""))
    
    # Vazifa ma'lumotlarini olish
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT task, points FROM tasks WHERE id=?", (task_id,)) as cur:
            row = await cur.fetchone()
    
    if not row:
        await query.message.edit_text("❌ Vazifa topilmadi!")
        return
    
    task_text, points = row
    
    # Vazifa boshlanganligini belgilash
    context.user_data['current_task'] = task_id
    await query.message.edit_text(f"📝 {task_text}\n\nVazifani bajarganingizni tasdiqlovchi rasm yoki havolani yuboring:")

# Vazifa tasdiqlash (rasm yoki havola)
async def handle_task_proof(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    task_id = context.user_data.get('current_task')
    
    if not task_id:
        return
    
    proof = ""
    if update.message.photo:
        proof = update.message.photo[-1].file_id
    elif update.message.text:
        proof = update.message.text
    else:
        await update.message.reply_text("❌ Iltimos, rasm yoki havola yuboring!")
        return
    
    # Vazifani ko'rib chiqish uchun saqlash
    async with aiosqlite.connect("bot.db") as db:
        await db.execute("INSERT OR REPLACE INTO user_tasks (user_id, task_id, status, proof) VALUES (?,?,?,?)",
                       (user_id, task_id, "pending", proof))
        await db.commit()
    
    # Adminga xabar yuborish
    user = update.effective_user
    try:
        if update.message.photo:
            await context.bot.send_photo(
                chat_id=ADMIN_ID,
                photo=proof,
                caption=f"📋 Yangi vazifa tasdiqlash so'rovi:\n\n"
                        f"Foydalanuvchi: @{user.username or user.first_name}\n"
                        f"ID: {user.id}\n"
                        f"Vazifa ID: {task_id}\n"
                        f"Vaqti: {update.message.date.strftime('%Y-%m-%d %H:%M')}",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"task_accept_{user_id}_{task_id}")],
                    [InlineKeyboardButton("❌ Rad etish", callback_data=f"task_reject_{user_id}_{task_id}")]
                ])
            )
        else:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"📋 Yangi vazifa tasdiqlash so'rovi:\n\n"
                     f"Foydalanuvchi: @{user.username or user.first_name}\n"
                     f"ID: {user.id}\n"
                     f"Vazifa ID: {task_id}\n"
                     f"Havola: {proof}\n"
                     f"Vaqti: {update.message.date.strftime('%Y-%m-%d %H:%M')}",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"task_accept_{user_id}_{task_id}")],
                    [InlineKeyboardButton("❌ Rad etish", callback_data=f"task_reject_{user_id}_{task_id}")]
                ])
            )
    except Exception as e:
        print(f"Adminga xabar yuborishda xatolik: {e}")
    
    await update.message.reply_text("✅ Vazifa tasdiqlash so'rovi yuborildi! Admin ko'rib chiqadi.")
    context.user_data.pop('current_task', None)

# ==========================
# Callback handler
# ==========================
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    # Foydalanuvchi bo‘limlari
    if query.data == "profile":
        await check_vip_expiry()  # VIP muddatini tekshirish
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT balance, vip, points, vip_end_date FROM users WHERE user_id=?", (user_id,)) as cur:
                row = await cur.fetchone()
        if not row:
            await query.message.edit_text("❌ Foydalanuvchi topilmadi!")
            return
            
        balance, vip, points, vip_end_date = row
        vip_text = "✅ Ha" if vip else "❌ Yo'q"
        vip_info = ""
        if vip and vip_end_date:
            try:
                end_date = datetime.fromisoformat(vip_end_date)
                vip_info = f"\n⏰ VIP tugash vaqti: {end_date.strftime('%Y-%m-%d %H:%M')}"
            except:
                pass
        await query.message.edit_text(f"👤 Profilingiz:\n💰 Balans: {balance} somoni\n💎 VIP: {vip_text}{vip_info}\n🎯 Ball: {points}")

    elif query.data == "ranking":
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT username, points FROM users ORDER BY points DESC LIMIT 10") as cur:
                top = await cur.fetchall()
        text = "🏆 Top foydalanuvchilar:\n"
        for i, (username, points) in enumerate(top, 1):
            text += f"{i}. @{username or 'Foydalanuvchi'} — {points} ball\n"
        await query.message.edit_text(text)

    elif query.data == "create_bot":
        await create_bot_menu(update, context)

    elif query.data.startswith("bot_"):
        await bot_type_selected(update, context)

    elif query.data == "vip":
        await buy_vip(update, context)

    elif query.data == "promocod":
        context.user_data['promocod_active'] = True
        await query.message.edit_text("🎁 Promokod kiriting:")

    elif query.data == "support":
        await query.message.edit_text("📩 Murojaat yuboring:")

    elif query.data == "deposit":
        await show_deposit_info(update, context)

    elif query.data == "referral":
        await query.message.edit_text(f"🔗 Sizning referal linkingiz:\nt.me/{context.bot.username}?start={user_id}\nDo‘stlaringizni taklif qiling va 10 ball oling!")

    elif query.data == "tasks":
        await show_tasks(update, context)

    elif query.data == "instagram_accounts":
        await show_instagram_accounts(update, context)

    elif query.data.startswith("buy_instagram_"):
        await buy_instagram_account(update, context)

    elif query.data == "main_menu":
        await main_menu(update, context)

    elif query.data.startswith("vip_"):
        await vip_purchase(update, context)

    elif query.data == "points_menu":
        await buy_points_menu(update, context)

    elif query.data.startswith("points_"):
        await points_purchase(update, context)

    # Admin bo‘limi
    elif query.data == "admin" and user_id == ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton("🎯 Ball berish/olish", callback_data="admin_points")],
            [InlineKeyboardButton("💎 VIP berish/olish", callback_data="admin_vip")],
            [InlineKeyboardButton("🎁 Promokod yaratish", callback_data="admin_promocode")],
            [InlineKeyboardButton("📱 Instagram akkaunt qo'shish", callback_data="admin_add_instagram")],
            [InlineKeyboardButton("📢 Hammaga xabar yuborish", callback_data="admin_broadcast")],
            [InlineKeyboardButton("📋 Vazifa qo‘shish", callback_data="admin_add_task")],
            [InlineKeyboardButton("🗑 Vazifa o‘chirish", callback_data="admin_delete_task")],
            [InlineKeyboardButton("👥 Admin tayinlash", callback_data="admin_assign")],
            [InlineKeyboardButton("📊 Admin vazifalari", callback_data="admin_tasks")],
        ]
        await query.message.edit_text("🛠 Admin bo‘limi:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data == "admin_add_instagram":
        context.user_data['admin_action'] = 'add_instagram'
        await query.message.edit_text("📱 Yangi Instagram akkaunt qo'shish:\nFormat: username|narx|izoh\nMasalan: example_user|500|Premium akkaunt")

    elif query.data == "admin_promocode":
        context.user_data['admin_action'] = 'promocode'
        await query.message.edit_text("🎁 Promokod yaratish uchun formatda yozing:\nKOD SUMMA\nMasalan: NEW2024 100")

    elif query.data == "admin_broadcast":
        context.user_data['admin_action'] = 'broadcast'
        await query.message.edit_text("📢 Hammaga yubormoqchi bo'lgan xabaringizni yozing:")

    elif query.data == "admin_add_task":
        context.user_data['admin_action'] = 'add_task'
        await query.message.edit_text("📋 Yangi vazifa qo'shish uchun formatda yozing:\nVazifa matni|ballar|tip\nTip: auto yoki manual\nMasalan: Telegram kanalga obuna bo'ling|50|auto")

    elif query.data == "admin_delete_task":
        # Mavjud vazifalarni ro'yxatini chiqarish
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT id, task, points, task_type FROM tasks") as cur:
                tasks = await cur.fetchall()
        
        if not tasks:
            await query.message.edit_text("❌ Hozircha vazifalar mavjud emas!")
            return
            
        text = "🗑 O'chirmoqchi bo'lgan vazifani tanlang:\n\n"
        for task_id, task_text, points, task_type in tasks:
            text += f"{task_id}. {task_text} — {points} ball ({task_type})\n"
        text += "\nO'chirish uchun ID raqamini yozing:"
        context.user_data['admin_action'] = 'delete_task'
        await query.message.edit_text(text)

    # Admin to'lov qabul qilish/rad etish
    elif query.data.startswith("deposit_accept_"):
        deposit_id = int(query.data.replace("deposit_accept_", ""))
        await process_deposit(update, context, deposit_id, "accepted")

    elif query.data.startswith("deposit_reject_"):
        deposit_id = int(query.data.replace("deposit_reject_", ""))
        await process_deposit(update, context, deposit_id, "rejected")

    # Admin vazifa tasdiqlash/rad etish
    elif query.data.startswith("task_accept_"):
        parts = query.data.split("_")
        task_user_id = int(parts[2])
        task_id = int(parts[3])
        await process_task(update, context, task_user_id, task_id, "accepted")

    elif query.data.startswith("task_reject_"):
        parts = query.data.split("_")
        task_user_id = int(parts[2])
        task_id = int(parts[3])
        await process_task(update, context, task_user_id, task_id, "rejected")

async def process_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE, deposit_id: int, status: str):
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT user_id, amount FROM deposits WHERE id=?", (deposit_id,)) as cur:
            row = await cur.fetchone()
        
        if not row:
            await update.callback_query.message.edit_text("❌ Xatolik yuz berdi!")
            return

        user_id, amount = row
        await db.execute("UPDATE deposits SET status=? WHERE id=?", (status, deposit_id))
        
        if status == "accepted":
            await db.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))
        
        await db.commit()

    # Foydalanuvchiga xabar yuborish
    try:
        if status == "accepted":
            await context.bot.send_message(
                chat_id=user_id,
                text=f"✅ To'lovingiz tasdiqlandi!\n{amount} somoni balansingizga qo'shildi."
            )
        else:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"❌ To'lovingiz rad etildi!"
            )
    except:
        pass  # Foydalanuvchi botni bloklagan bo'lishi mumkin

    # Admin uchun xabar
    status_text = "tasdiqlangan" if status == "accepted" else "rad etilgan"
    await update.callback_query.message.edit_text(f"✅ To'lov {status_text}!")

async def process_task(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, task_id: int, status: str):
    async with aiosqlite.connect("bot.db") as db:
        if status == "accepted":
            # Vazifa ma'lumotlarini olish
            async with db.execute("SELECT points FROM tasks WHERE id=?", (task_id,)) as cur:
                task_row = await cur.fetchone()
            
            if task_row:
                points = task_row[0]
                # Foydalanuvchiga ball qo'shish
                await db.execute("UPDATE users SET points=points+? WHERE user_id=?", (points, user_id))
                await db.execute("UPDATE user_tasks SET status='completed' WHERE user_id=? AND task_id=?", (user_id, task_id))
        else:
            # Vazifa rad etilgan
            await db.execute("UPDATE user_tasks SET status='rejected' WHERE user_id=? AND task_id=?", (user_id, task_id))
        
        await db.commit()

    # Foydalanuvchiga xabar yuborish
    try:
        if status == "accepted":
            await context.bot.send_message(
                chat_id=user_id,
                text=f"✅ Vazifangiz tasdiqlandi! Ballaringiz hisobingizga qo'shildi."
            )
        else:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"❌ Vazifangiz rad etildi!"
            )
    except:
        pass

    # Admin uchun xabar
    status_text = "tasdiqlangan" if status == "accepted" else "rad etilgan"
    await update.callback_query.message.edit_text(f"✅ Vazifa {status_text}!")

# Admin xabarlarni qayta ishlash
async def handle_admin_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        return
    
    admin_action = context.user_data.get('admin_action')
    
    if admin_action == 'broadcast':
        # Hammaga xabar yuborish
        message_text = update.message.text
        
        # Barcha foydalanuvchilarga xabar yuborish
        async with aiosqlite.connect("bot.db") as db:
            async with db.execute("SELECT user_id FROM users") as cur:
                users = await cur.fetchall()
        
        success_count = 0
        fail_count = 0
        
        for (user_id,) in users:
            try:
                await context.bot.send_message(chat_id=user_id, text=message_text)
                success_count += 1
            except Exception as e:
                fail_count += 1
                # print(f"Xabar yuborishda xatolik {user_id}: {e}")
        
        await update.message.reply_text(
            f"✅ Xabar barcha foydalanuvchilarga yuborildi!\n"
            f"✅ Muvaffaqiyatli: {success_count}\n"
            f"❌ Muvaffaqiyatsiz: {fail_count}"
        )
        
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
        
    elif admin_action == 'add_task':
        # Vazifa qo'shish
        task_text = update.message.text
        
        if "|" not in task_text:
            await update.message.reply_text("❌ Noto'g'ri format!\nFormat: Vazifa matni|ballar|tip\nMasalan: Telegram kanalga obuna bo'ling|50|auto")
            return
        
        try:
            parts = task_text.split("|")
            if len(parts) != 3:
                await update.message.reply_text("❌ Noto'g'ri format!\nFormat: Vazifa matni|ballar|tip")
                return
            
            task = parts[0]
            points = int(parts[1])
            task_type = parts[2].strip().lower()
            
            if task_type not in ['auto', 'manual']:
                await update.message.reply_text("❌ Tip faqat 'auto' yoki 'manual' bo'lishi kerak!")
                return
            
            async with aiosqlite.connect("bot.db") as db:
                await db.execute("INSERT INTO tasks (task, points, task_type) VALUES (?,?,?)", 
                               (task.strip(), points, task_type))
                await db.commit()
            
            await update.message.reply_text(f"✅ Yangi vazifa qo'shildi:\n{task.strip()} — {points} ball ({task_type})")
            
        except ValueError:
            await update.message.reply_text("❌ Ball qiymati raqam bo'lishi kerak!")
        except Exception as e:
            await update.message.reply_text(f"❌ Xatolik yuz berdi: {e}")
            
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
        
    elif admin_action == 'delete_task':
        # Vazifa o'chirish
        try:
            task_id = int(update.message.text)
            
            async with aiosqlite.connect("bot.db") as db:
                # Vazifa mavjudligini tekshirish
                async with db.execute("SELECT task FROM tasks WHERE id=?", (task_id,)) as cur:
                    row = await cur.fetchone()
                
                if not row:
                    await update.message.reply_text("❌ Bunday ID li vazifa topilmadi!")
                    return
                
                await db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
                await db.commit()
            
            await update.message.reply_text(f"✅ Vazifa o'chirildi: {row[0]}")
            
        except ValueError:
            await update.message.reply_text("❌ Vazifa ID si raqam bo'lishi kerak!")
        except Exception as e:
            await update.message.reply_text(f"❌ Xatolik yuz berdi: {e}")
            
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
    
    elif admin_action == 'promocode':
        # Promokod yaratish
        try:
            parts = update.message.text.split()
            if len(parts) != 2:
                await update.message.reply_text("❌ Noto'g'ri format!\nFormat: KOD SUMMA\nMasalan: NEW2024 100")
                return
            
            code = parts[0]
            amount = int(parts[1])
            
            async with aiosqlite.connect("bot.db") as db:
                await db.execute("INSERT OR IGNORE INTO promocodes (code, amount) VALUES (?,?)", (code, amount))
                await db.commit()
            
            await update.message.reply_text(f"✅ Promokod `{code}` muvaffaqiyatli yaratildi!", parse_mode="Markdown")
            
        except ValueError:
            await update.message.reply_text("❌ Summa raqam bo'lishi kerak!")
        except Exception as e:
            await update.message.reply_text(f"❌ Xatolik yuz berdi: {e}")
            
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
    
    elif admin_action == 'add_instagram':
        # Instagram akkaunt qo'shish
        try:
            parts = update.message.text.split("|")
            if len(parts) != 3:
                await update.message.reply_text("❌ Noto'g'ri format!\nFormat: username|narx|izoh\nMasalan: example_user|500|Premium akkaunt")
                return
            
            username = parts[0]
            price = int(parts[1])
            description = parts[2]
            
            # Parol yaratish
            password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            
            async with aiosqlite.connect("bot.db") as db:
                await db.execute("INSERT INTO instagram_accounts (username, password, price, description) VALUES (?,?,?,?)", 
                               (username, password, price, description))
                await db.commit()
            
            await update.message.reply_text(f"✅ Yangi Instagram akkaunt qo'shildi:\n"
                                          f"Username: {username}\n"
                                          f"Narxi: {price} ball\n"
                                          f"Izoh: {description}\n"
                                          f"Parol: {password}")
            
        except ValueError:
            await update.message.reply_text("❌ Narx raqam bo'lishi kerak!")
        except Exception as e:
            await update.message.reply_text(f"❌ Xatolik yuz berdi: {e}")
            
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
    
    elif admin_action == 'assign_admin':
        # Yangi admin tayinlash
        try:
            new_admin_id = int(update.message.text)
            
            # Foydalanuvchini bazadan tekshirish
            async with aiosqlite.connect("bot.db") as db:
                async with db.execute("SELECT username FROM users WHERE user_id=?", (new_admin_id,)) as cur:
                    user_row = await cur.fetchone()
                
                if not user_row:
                    await update.message.reply_text("❌ Bunday foydalanuvchi topilmadi!")
                    return
                
                # Admin jadvaliga qo'shish
                await db.execute("INSERT OR IGNORE INTO admins (user_id, username) VALUES (?,?)", 
                               (new_admin_id, user_row[0]))
                await db.commit()
            
            await update.message.reply_text(f"✅ Foydalanuvchi {new_admin_id} yangi admin qilindi!")
            
        except ValueError:
            await update.message.reply_text("❌ Foydalanuvchi ID raqami noto'g'ri!")
        except Exception as e:
            await update.message.reply_text(f"❌ Xatolik yuz berdi: {e}")
            
        # Admin actionни tozalash
        context.user_data.pop('admin_action', None)
    
    else:
        # Oddiy xabar - admin bo'limini chiqarish
        await main_menu(update, context)

# Promokod qayta ishlash
async def handle_promocode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    code = update.message.text.strip()
    
    async with aiosqlite.connect("bot.db") as db:
        async with db.execute("SELECT amount FROM promocodes WHERE code=?", (code,)) as cur:
            row = await cur.fetchone()
    
    if not row:
        await update.message.reply_text("❌ Bunday promokod mavjud emas!")
        return
    
    amount = row[0]
    
    # Promokodni foydalanuvchiga qo'shish
    async with aiosqlite.connect("bot.db") as db:
        await db.execute("UPDATE users SET points=points+? WHERE user_id=?", (amount, user_id))
        await db.commit()
    
    await update.message.reply_text(f"🎉 Tabriklaymiz! Promokod orqali {amount} ball hisobingizga qo'shildi!")

# ==========================
# Asosiy dastur
# ==========================
async def main():
    # Baza yaratish
    await init_db()
    
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    
    # Pul kiritish handlerlari
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, deposit_amount))
    app.add_handler(MessageHandler(filters.PHOTO & filters.ChatType.PRIVATE, deposit_photo))
    
    # Vazifa tasdiqlash handlerlari
    app.add_handler(MessageHandler(
        filters.TEXT & filters.ChatType.PRIVATE & ~filters.COMMAND,
        lambda update, context: handle_task_proof(update, context) if context.user_data.get('current_task') else None
    ))
    app.add_handler(MessageHandler(
        filters.PHOTO & filters.ChatType.PRIVATE,
        lambda update, context: handle_task_proof(update, context) if context.user_data.get('current_task') else None
    ))
    
    # Promokod handler
    app.add_handler(MessageHandler(
        filters.TEXT & filters.ChatType.PRIVATE & ~filters.COMMAND,
        lambda update, context: handle_promocode(update, context) if context.user_data.get('promocod_active') else None
    ))
    
    # Admin xabarlarini qayta ishlash
    app.add_handler(MessageHandler(
        filters.TEXT & filters.ChatType.PRIVATE,
        handle_admin_messages
    ))
    
    # Botni ishga tushiramiz
    await app.run_polling()

if __name__ == "__main__":
    asyncio.run(main())