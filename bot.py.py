import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, \
    ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, \
    ConversationHandler
import sqlite3
from datetime import datetime
import random
import string

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Токен бота (замените на свой)
TOKEN = '8389441148:AAHm4-VByBLpmxQQuYlqcN3WqH-Yn6tYHD4'
ADMIN_IDS = [8462928627]  # Замените на свой Telegram ID

# Название магазина
STORE_NAME = "MKSTORE"
STORE_EMOJI = "🛍️"

# Состояния для ConversationHandler
WAITING_QR_LINK = 1
WAITING_ACCOUNT_DATA = 2
WAITING_ACCOUNT_NAME = 3
WAITING_ACCOUNT_PRICE = 4
WAITING_ACCOUNT_DESC = 5
WAITING_CODE_FROM_ADMIN = 6


# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    # Таблица для аккаунтов
    c.execute('''CREATE TABLE IF NOT EXISTS accounts
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  price INTEGER,
                  description TEXT,
                  status TEXT DEFAULT 'available',
                  buyer_id INTEGER DEFAULT NULL,
                  qr_link TEXT,
                  account_data TEXT,
                  verification_code TEXT,
                  created_at TIMESTAMP)''')

    # Таблица для заказов
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  username TEXT,
                  account_id INTEGER,
                  status TEXT DEFAULT 'pending_payment',
                  created_at TIMESTAMP,
                  paid_at TIMESTAMP,
                  data_sent_at TIMESTAMP,
                  completed_at TIMESTAMP,
                  FOREIGN KEY (account_id) REFERENCES accounts (id))''')

    conn.commit()
    conn.close()
    print(f"✅ {STORE_NAME} - База данных инициализирована")


# Функция генерации кода подтверждения
def generate_verification_code():
    return ''.join(random.choices(string.digits, k=6))


# Красивое форматирование сообщений
def format_message(title, content, emoji="📌"):
    border = "✨" + "━" * 30 + "✨"
    return f"{border}\n{emoji} *{title}*\n{border}\n{content}\n{border}"


def format_success_message(text):
    return f"✅ *УСПЕХ!*\n━━━━━━━━━━━━━━━\n{text}\n━━━━━━━━━━━━━━━"


def format_error_message(text):
    return f"❌ *ОШИБКА*\n━━━━━━━━━━━━━━━\n{text}\n━━━━━━━━━━━━━━━"


def format_waiting_message(text):
    return f"⏳ *ОЖИДАНИЕ*\n━━━━━━━━━━━━━━━\n{text}\n━━━━━━━━━━━━━━━"


# Создание клавиатуры с постоянной кнопкой (обычный русский шрифт)
def get_main_menu_keyboard(user_id=None):
    keyboard = [
        [KeyboardButton("🏠 Главное меню")]
    ]

    # Если это админ, добавляем кнопку админ-панели
    if user_id and user_id in ADMIN_IDS:
        keyboard.append([KeyboardButton("⚙️ Админ панель")])

    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    welcome_text = (
        f"✨ *ДОБРО ПОЖАЛОВАТЬ В {STORE_NAME}!* ✨\n\n"
        f"{STORE_EMOJI} *Лучшие Telegram аккаунты*\n"
        f"💎 *Гарантия качества*\n"
        f"🔒 *Безопасная сделка*\n"
        f"⚡ *Мгновенная выдача*\n\n"
        f"📌 *Как купить?*\n"
        f"1️⃣ Выберите аккаунт\n"
        f"2️⃣ Оплатите удобным способом\n"
        f"3️⃣ Получите данные и код\n"
        f"4️⃣ Активируйте и пользуйтесь!\n\n"
        f"👇 Нажмите кнопку 'Главное меню' для навигации"
    )

    await update.message.reply_text(
        welcome_text,
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )

    # Показываем инлайн меню
    await show_main_menu(update.message, user_id)


# Показать главное меню
async def show_main_menu(message, user_id):
    keyboard = [
        [InlineKeyboardButton("📱 Купить аккаунт", callback_data='buy_account')],
        [InlineKeyboardButton("📋 Мои заказы", callback_data='my_orders')],
        [InlineKeyboardButton("ℹ️ О нас", callback_data='about')]
    ]

    if user_id in ADMIN_IDS:
        keyboard.append([InlineKeyboardButton("⚙️ Админ панель", callback_data='admin_panel')])

    reply_markup = InlineKeyboardMarkup(keyboard)

    menu_text = format_message(
        "ГЛАВНОЕ МЕНЮ",
        f"🎯 Выберите действие:\n\n"
        f"📱 Купить аккаунт - просмотр каталога\n"
        f"📋 Мои заказы - отслеживание покупок\n"
        f"ℹ️ О нас - информация о магазине",
        "🏠"
    )

    await message.reply_text(
        menu_text,
        parse_mode='Markdown',
        reply_markup=reply_markup
    )


# Обработчик текстовых сообщений
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    # Проверяем флаги ожидания
    if context.user_data.get('waiting_for_account_data'):
        return await handle_account_data(update, context)
    elif context.user_data.get('waiting_for_qr_link'):
        return await handle_qr_link(update, context)
    elif context.user_data.get('waiting_for_code_from_admin'):
        return await handle_code_from_admin(update, context)
    elif text == "🏠 Главное меню":
        await show_main_menu(update.message, user_id)
    elif text == "⚙️ Админ панель" and user_id in ADMIN_IDS:
        query = type('Query', (), {
            'message': update.message,
            'data': 'admin_panel',
            'from_user': update.effective_user,
            'answer': lambda: None
        })()
        await show_admin_panel(query)
    else:
        await update.message.reply_text(
            format_error_message("Я не понимаю эту команду.\nИспользуйте кнопку 'Главное меню' для навигации."),
            parse_mode='Markdown',
            reply_markup=get_main_menu_keyboard(user_id)
        )


# Обработчик callback запросов
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    print(f"📩 Получен callback: {query.data}")

    if query.data == 'buy_account':
        await show_available_accounts(query)
    elif query.data == 'my_orders':
        await show_user_orders(query)
    elif query.data == 'about':
        await show_about(query)
    elif query.data == 'admin_panel':
        if query.from_user.id in ADMIN_IDS:
            await show_admin_panel(query)
        else:
            await query.message.reply_text(format_error_message("У вас нет прав доступа к админ-панели."),
                                           parse_mode='Markdown')
    elif query.data.startswith('buy_'):
        account_id = int(query.data.split('_')[1])
        await process_buy_request(query, context, account_id)
    elif query.data.startswith('view_order_'):
        order_id = int(query.data.split('_')[2])
        await view_order_details(query, order_id)
    elif query.data.startswith('send_qr_link_'):
        order_id = int(query.data.split('_')[3])
        context.user_data['current_order_id'] = order_id
        context.user_data['waiting_for_qr_link'] = True
        await query.message.reply_text(
            format_waiting_message(
                f"📤 *Отправьте ссылку на оплату*\n\n"
                f"Заказ №{order_id}\n\n"
                f"📎 *Пример:*\n"
                f"https://i.ibb.co/xxxxx/qr.jpg\n"
                f"или\n"
                f"2200 0000 0000 0000"
            ),
            parse_mode='Markdown',
            reply_markup=ReplyKeyboardRemove()
        )
        return WAITING_QR_LINK
    elif query.data.startswith('admin_confirm_payment_'):
        order_id = int(query.data.split('_')[3])
        await admin_confirm_payment(query, context, order_id)
    elif query.data.startswith('user_paid_'):
        order_id = int(query.data.split('_')[2])
        await user_paid_notification(query, context, order_id)
    elif query.data.startswith('send_account_data_'):
        order_id = int(query.data.split('_')[3])
        context.user_data['current_order_id'] = order_id
        context.user_data['waiting_for_account_data'] = True
        await query.message.reply_text(
            format_waiting_message(
                f"📤 *Отправьте данные аккаунта*\n\n"
                f"Заказ №{order_id}\n\n"
                f"📎 *Формат:*\n"
                f"Номер: +79001234567\n"
                f"Пароль: Qwerty123"
            ),
            parse_mode='Markdown',
            reply_markup=ReplyKeyboardRemove()
        )
        return WAITING_ACCOUNT_DATA
    elif query.data.startswith('request_code_'):
        order_id = int(query.data.split('_')[2])
        await request_code_from_admin(query, context, order_id)
    elif query.data.startswith('admin_send_code_'):
        order_id = int(query.data.split('_')[3])
        context.user_data['current_order_id'] = order_id
        context.user_data['waiting_for_code_from_admin'] = True
        await query.message.reply_text(
            format_waiting_message(
                f"🔐 *Отправьте код подтверждения*\n\n"
                f"Заказ №{order_id}\n\n"
                f"📎 Введите 6-значный код:"
            ),
            parse_mode='Markdown',
            reply_markup=ReplyKeyboardRemove()
        )
        return WAITING_CODE_FROM_ADMIN
    elif query.data == 'admin_orders':
        await show_all_orders(query)
    elif query.data == 'admin_accounts':
        await manage_accounts(query)
    elif query.data == 'add_account':
        await query.message.reply_text(
            format_waiting_message("📝 *Введите название аккаунта*\n\nПример: Telegram Premium 2024"),
            parse_mode='Markdown',
            reply_markup=ReplyKeyboardRemove()
        )
        return WAITING_ACCOUNT_NAME
    elif query.data.startswith('delete_account_'):
        account_id = int(query.data.split('_')[2])
        await delete_account(query, account_id)
    elif query.data.startswith('clean_sold_accounts'):
        await clean_sold_accounts(query)
    elif query.data == 'back_to_main':
        await back_to_main(query)
    elif query.data == 'admin_stats':
        await show_stats(query)

    return ConversationHandler.END


# Запрос кода у админа
async def request_code_from_admin(query, context, order_id):
    user_id = query.from_user.id
    username = query.from_user.username or f"ID{user_id}"

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("SELECT status FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id))
    order = c.fetchone()

    if not order:
        await query.message.reply_text(format_error_message("Заказ не найден."), parse_mode='Markdown')
        conn.close()
        return

    if order[0] != 'data_sent':
        await query.message.reply_text(format_error_message("Этот заказ не готов для получения кода."),
                                       parse_mode='Markdown')
        conn.close()
        return

    conn.close()

    await query.message.reply_text(
        format_success_message(
            "📨 *Запрос на код отправлен администратору!*\n\nОжидайте, вам отправят код подтверждения."),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )

    # Уведомляем админов
    for admin_id in ADMIN_IDS:
        try:
            keyboard = [[InlineKeyboardButton("🔐 Отправить код", callback_data=f'admin_send_code_{order_id}')]]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await context.bot.send_message(
                admin_id,
                format_message(
                    "ЗАПРОС КОДА",
                    f"👤 *Пользователь:* @{username}\n"
                    f"📦 *Заказ:* №{order_id}\n"
                    f"⏰ *Время:* {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
                    f"👇 Нажмите кнопку для отправки кода",
                    "🔐"
                ),
                parse_mode='Markdown',
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")


# Очистка проданных аккаунтов
async def clean_sold_accounts(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("DELETE FROM accounts WHERE status = 'sold'")
    deleted_count = c.rowcount

    conn.commit()
    conn.close()

    await query.message.reply_text(
        format_success_message(f"🗑 Удалено *{deleted_count}* проданных аккаунтов."),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(query.from_user.id)
    )

    await show_admin_panel(query)


# Уведомление об оплате от пользователя
async def user_paid_notification(query, context, order_id):
    user_id = query.from_user.id
    username = query.from_user.username or f"ID{user_id}"

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT status FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id))
    order = c.fetchone()
    conn.close()

    if not order:
        await query.message.reply_text(format_error_message("Заказ не найден."), parse_mode='Markdown')
        return

    if order[0] != 'waiting_payment':
        await query.message.reply_text(format_error_message("Этот заказ уже обработан."), parse_mode='Markdown')
        return

    # Уведомляем админов
    for admin_id in ADMIN_IDS:
        try:
            keyboard = [
                [InlineKeyboardButton("✅ Подтвердить оплату", callback_data=f'admin_confirm_payment_{order_id}')],
                [InlineKeyboardButton("👀 Просмотреть", callback_data=f'view_order_{order_id}')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await context.bot.send_message(
                admin_id,
                format_message(
                    "УВЕДОМЛЕНИЕ ОБ ОПЛАТЕ",
                    f"👤 *Пользователь:* @{username}\n"
                    f"📦 *Заказ:* №{order_id}\n"
                    f"⏰ *Время:* {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
                    f"👇 Подтвердите оплату",
                    "💰"
                ),
                parse_mode='Markdown',
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")

    await query.message.reply_text(
        format_success_message("💰 *Уведомление об оплате отправлено!*\n\nАдминистратор проверит платеж."),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )


# Подтверждение оплаты админом
async def admin_confirm_payment(query, context, order_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("UPDATE orders SET status = 'paid', paid_at = ? WHERE id = ?", (datetime.now(), order_id))

    c.execute("SELECT user_id FROM orders WHERE id = ?", (order_id,))
    user_id = c.fetchone()[0]

    conn.commit()
    conn.close()

    # Уведомляем пользователя
    await context.bot.send_message(
        chat_id=user_id,
        text=format_success_message(
            f"💰 *Оплата заказа №{order_id} подтверждена!*\n\n"
            f"📦 Ожидайте, администратор отправит данные аккаунта."
        ),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )

    await query.message.reply_text(
        format_success_message(f"✅ Оплата подтверждена для заказа №{order_id}"),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(query.from_user.id)
    )

    await view_order_details(query, order_id)


# Возврат в главное меню
async def back_to_main(query):
    user_id = query.from_user.id
    await show_main_menu(query.message, user_id)


# Показать статистику
async def show_stats(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM accounts WHERE status = 'available'")
    available = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM accounts WHERE status = 'sold'")
    sold = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending_payment'")
    pending = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'waiting_payment'")
    waiting = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'paid'")
    paid = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'data_sent'")
    data_sent = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'completed'")
    completed = c.fetchone()[0]

    c.execute("SELECT SUM(price) FROM accounts WHERE status = 'sold'")
    total_earned = c.fetchone()[0] or 0

    conn.close()

    stats_text = (
        f"📊 *СТАТИСТИКА {STORE_NAME}*\n\n"
        f"📱 *Аккаунты:*\n"
        f"├ ✅ В наличии: {available}\n"
        f"├ ❌ Продано: {sold}\n"
        f"└ 📊 Всего: {available + sold}\n\n"
        f"📦 *Заказы:*\n"
        f"├ 🆕 Новые: {pending}\n"
        f"├ 💳 Ожидают оплаты: {waiting}\n"
        f"├ ✅ Оплачены: {paid}\n"
        f"├ 📦 Данные отправлены: {data_sent}\n"
        f"├ 🎉 Завершены: {completed}\n"
        f"└ 📊 Всего: {pending + waiting + paid + data_sent + completed}\n\n"
        f"💰 *Выручка:* {total_earned} ₽"
    )

    keyboard = [[InlineKeyboardButton("◀️ НАЗАД", callback_data='admin_panel')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(
        format_message("СТАТИСТИКА", stats_text, "📈"),
        parse_mode='Markdown',
        reply_markup=reply_markup
    )


# Показать доступные аккаунты
async def show_available_accounts(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, name, price, description FROM accounts WHERE status = 'available' ORDER BY created_at DESC")
    accounts = c.fetchall()
    conn.close()

    if not accounts:
        await query.message.reply_text(
            format_error_message(f"😕 В {STORE_NAME} пока нет доступных аккаунтов."),
            parse_mode='Markdown'
        )
        return

    for i, account in enumerate(accounts, 1):
        account_text = (
            f"┏━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"┃ 📱 *{account[1]}*\n"
            f"┃ ━━━━━━━━━━━━━━━━━━━━━\n"
            f"┃ 💰 Цена: *{account[2]} ₽*\n"
            f"┃ 📝 Описание: {account[3]}\n"
            f"┗━━━━━━━━━━━━━━━━━━━━━━━"
        )

        keyboard = [[InlineKeyboardButton("✅ Купить", callback_data=f'buy_{account[0]}')]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.message.reply_text(
            account_text,
            parse_mode='Markdown',
            reply_markup=reply_markup
        )


# Обработка запроса на покупку
async def process_buy_request(query, context, account_id):
    user_id = query.from_user.id
    username = query.from_user.username or f"ID{user_id}"

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("SELECT status, name, price FROM accounts WHERE id = ?", (account_id,))
    result = c.fetchone()

    if not result or result[0] != 'available':
        await query.message.reply_text(format_error_message("Этот аккаунт уже продан или недоступен."),
                                       parse_mode='Markdown')
        conn.close()
        return

    account_name, price = result[1], result[2]

    c.execute("""INSERT INTO orders (user_id, username, account_id, status, created_at)
                 VALUES (?, ?, ?, ?, ?)""",
              (user_id, username, account_id, 'pending_payment', datetime.now()))
    order_id = c.lastrowid

    c.execute("UPDATE accounts SET status = 'reserved', buyer_id = ? WHERE id = ?",
              (user_id, account_id))

    conn.commit()
    conn.close()

    # Уведомляем админов
    for admin_id in ADMIN_IDS:
        try:
            keyboard = [
                [InlineKeyboardButton("👀 Просмотреть", callback_data=f'view_order_{order_id}')],
                [InlineKeyboardButton("💰 Отправить ссылку", callback_data=f'send_qr_link_{order_id}')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await context.bot.send_message(
                admin_id,
                format_message(
                    "НОВЫЙ ЗАКАЗ",
                    f"👤 *Покупатель:* @{username}\n"
                    f"📱 *Аккаунт:* {account_name}\n"
                    f"💰 *Цена:* {price} ₽\n"
                    f"📅 *Дата:* {datetime.now().strftime('%d.%m.%Y %H:%M')}",
                    "🆕"
                ),
                parse_mode='Markdown',
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")

    await query.message.reply_text(
        format_success_message(
            f"✅ *Заказ №{order_id} создан!*\n\n"
            f"📌 *Что дальше?*\n"
            f"1️⃣ Ожидайте ссылку на оплату\n"
            f"2️⃣ Оплатите и нажмите 'Я оплатил'\n"
            f"3️⃣ Получите данные аккаунта\n"
            f"4️⃣ Запросите код подтверждения"
        ),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )


# Показать заказы пользователя
async def show_user_orders(query):
    user_id = query.from_user.id

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("""SELECT o.id, a.name, o.status, o.created_at, a.price
                 FROM orders o
                 JOIN accounts a ON o.account_id = a.id
                 WHERE o.user_id = ?
                 ORDER BY o.created_at DESC""", (user_id,))
    orders = c.fetchall()
    conn.close()

    if not orders:
        await query.message.reply_text(
            format_error_message(f"📭 У вас пока нет заказов в {STORE_NAME}."),
            parse_mode='Markdown'
        )
        return

    for order in orders:
        status_info = {
            'pending_payment': ('⏳', 'Ожидает ссылку'),
            'waiting_payment': ('💳', 'Ожидает оплаты'),
            'paid': ('✅', 'Оплачен'),
            'data_sent': ('📦', 'Данные отправлены'),
            'completed': ('🎉', 'Завершен'),
            'cancelled': ('❌', 'Отменен')
        }.get(order[2], ('❓', 'Неизвестно'))

        order_text = (
            f"┏━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"┃ 📦 *ЗАКАЗ №{order[0]}*\n"
            f"┃ ━━━━━━━━━━━━━━━━━━━━━\n"
            f"┃ 📱 Аккаунт: {order[1]}\n"
            f"┃ 💰 Цена: {order[4]} ₽\n"
            f"┃ 📊 Статус: {status_info[0]} {status_info[1]}\n"
            f"┃ 📅 Дата: {order[3][:16]}\n"
            f"┗━━━━━━━━━━━━━━━━━━━━━━━"
        )

        keyboard = []
        if order[2] == 'waiting_payment':
            keyboard.append([InlineKeyboardButton("💰 Я оплатил", callback_data=f'user_paid_{order[0]}')])
        elif order[2] == 'data_sent':
            keyboard.append([InlineKeyboardButton("🔐 Получить код", callback_data=f'request_code_{order[0]}')])

        if keyboard:
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.message.reply_text(order_text, parse_mode='Markdown', reply_markup=reply_markup)
        else:
            await query.message.reply_text(order_text, parse_mode='Markdown')


# Показать информацию о магазине
async def show_about(query):
    user_id = query.from_user.id

    # Получаем информацию об админе
    admin_usernames = []
    for admin_id in ADMIN_IDS:
        try:
            chat = await query.message.bot.get_chat(admin_id)
            if chat.username:
                admin_usernames.append(f"@{chat.username}")
            else:
                admin_usernames.append(f"Администратор")
        except:
            admin_usernames.append(f"Администратор")

    admin_contact = admin_usernames[0] if admin_usernames else "Администратор"

    about_text = (
        f"✨ *{STORE_NAME}*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏆 *ПРЕИМУЩЕСТВА:*\n"
        f"├ ⚡ Мгновенная выдача\n"
        f"├ 🔒 Безопасная сделка\n"
        f"├ 💎 Гарантия качества\n"
        f"├ 🛡️ Замена при проблемах\n"
        f"└ 🌐 Поддержка 24/7\n\n"
        f"📱 *АССОРТИМЕНТ:*\n"
        f"├ Telegram Premium\n"
        f"├ Аккаунты с историей\n"
        f"├ Чистые без 2FA\n"
        f"└ Подписки и сервисы\n\n"
        f"💳 *ОПЛАТА:*\n"
        f"├ 💳 Банковские карты\n"
        f"├ ₿ Криптовалюта\n"
        f"└ 💸 СБП перевод\n\n"
        f"📞 *СВЯЗЬ:* {admin_contact}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"❤️ Спасибо, что с нами!"
    )

    keyboard = []
    for admin_id in ADMIN_IDS:
        try:
            chat = await query.message.bot.get_chat(admin_id)
            if chat.username:
                keyboard.append([InlineKeyboardButton("📱 Связаться с админом", url=f"https://t.me/{chat.username}")])
                break
        except:
            pass

    keyboard.append([InlineKeyboardButton("◀️ НАЗАД", callback_data='back_to_main')])
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(
        format_message("О НАС", about_text, "ℹ️"),
        parse_mode='Markdown',
        reply_markup=reply_markup,
        disable_web_page_preview=True
    )


# Админ-панель
async def show_admin_panel(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending_payment'")
    pending_orders = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'waiting_payment'")
    waiting_payment = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'paid'")
    paid_orders = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM orders WHERE status = 'data_sent'")
    data_sent = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM accounts WHERE status = 'available'")
    available_accounts = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM accounts WHERE status = 'sold'")
    sold_accounts = c.fetchone()[0]

    conn.close()

    panel_text = (
        f"⚙️ *АДМИН ПАНЕЛЬ*\n\n"
        f"📊 *СТАТИСТИКА ЗАКАЗОВ:*\n"
        f"├ 🆕 Новые: {pending_orders}\n"
        f"├ 💳 Ожидают оплаты: {waiting_payment}\n"
        f"├ ✅ Оплачены: {paid_orders}\n"
        f"├ 📦 Данные отправлены: {data_sent}\n\n"
        f"📱 *АККАУНТЫ:*\n"
        f"├ ✅ В наличии: {available_accounts}\n"
        f"└ ❌ Продано: {sold_accounts}"
    )

    keyboard = [
        [InlineKeyboardButton("📦 Все заказы", callback_data='admin_orders')],
        [InlineKeyboardButton("📱 Управление аккаунтами", callback_data='admin_accounts')],
        [InlineKeyboardButton("📊 Полная статистика", callback_data='admin_stats')],
        [InlineKeyboardButton("🗑 Очистить проданные", callback_data='clean_sold_accounts')],
        [InlineKeyboardButton("◀️ НАЗАД", callback_data='back_to_main')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(
        format_message("АДМИН ПАНЕЛЬ", panel_text, "⚙️"),
        parse_mode='Markdown',
        reply_markup=reply_markup
    )


# Показать все заказы для админа
async def show_all_orders(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("""SELECT o.id, o.user_id, o.username, a.name, o.status, o.created_at, a.price
                 FROM orders o
                 JOIN accounts a ON o.account_id = a.id
                 ORDER BY o.created_at DESC
                 LIMIT 10""")
    orders = c.fetchall()
    conn.close()

    if not orders:
        await query.message.reply_text(format_error_message("Нет заказов."), parse_mode='Markdown')
        return

    for order in orders:
        status_emoji = {
            'pending_payment': '🆕',
            'waiting_payment': '💳',
            'paid': '✅',
            'data_sent': '📦',
            'completed': '🎉',
            'cancelled': '❌'
        }.get(order[4], '❓')

        status_text = {
            'pending_payment': 'Новый',
            'waiting_payment': 'Ожидает оплаты',
            'paid': 'Оплачен',
            'data_sent': 'Данные отправлены',
            'completed': 'Завершен',
            'cancelled': 'Отменен'
        }.get(order[4], 'Неизвестно')

        order_text = (
            f"{status_emoji} *ЗАКАЗ №{order[0]}*\n"
            f"├ 👤 Покупатель: @{order[2]}\n"
            f"├ 📱 Аккаунт: {order[3]}\n"
            f"├ 💰 Цена: {order[6]} ₽\n"
            f"├ 📊 Статус: {status_text}\n"
            f"└ 📅 Дата: {order[5][:16]}"
        )

        keyboard = [[InlineKeyboardButton("👀 УПРАВЛЕНИЕ", callback_data=f'view_order_{order[0]}')]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.message.reply_text(order_text, parse_mode='Markdown', reply_markup=reply_markup)

    keyboard = [[InlineKeyboardButton("◀️ НАЗАД", callback_data='admin_panel')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.reply_text("👇 Выберите заказ для управления", reply_markup=reply_markup)


# Просмотр деталей заказа для админа
async def view_order_details(query, order_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("""SELECT o.id, o.user_id, o.username, a.id, a.name, a.price, o.status, a.qr_link, a.account_data
                 FROM orders o
                 JOIN accounts a ON o.account_id = a.id
                 WHERE o.id = ?""", (order_id,))
    order = c.fetchone()
    conn.close()

    if order:
        status_text = {
            'pending_payment': '🆕 Ожидает ссылку',
            'waiting_payment': '💳 Ожидает оплаты',
            'paid': '✅ Оплачен',
            'data_sent': '📦 Данные отправлены',
            'completed': '🎉 Завершен',
            'cancelled': '❌ Отменен'
        }.get(order[6], '❓ Неизвестно')

        details_text = (
            f"📋 *ЗАКАЗ №{order[0]}*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 *Покупатель:* @{order[2]}\n"
            f"🆔 *ID:* `{order[1]}`\n"
            f"📱 *Аккаунт:* {order[4]}\n"
            f"💰 *Цена:* {order[5]} ₽\n"
            f"📊 *Статус:* {status_text}\n"
        )

        if order[7]:
            details_text += f"🔗 *Ссылка:* {order[7]}\n"
        if order[8]:
            details_text += f"📝 *Данные:* сохранены\n"

        keyboard = []

        if order[6] == 'pending_payment':
            keyboard.append([InlineKeyboardButton("💰 Отправить ссылку", callback_data=f'send_qr_link_{order[0]}')])
        elif order[6] == 'waiting_payment':
            keyboard.append(
                [InlineKeyboardButton("✅ Подтвердить оплату", callback_data=f'admin_confirm_payment_{order[0]}')])
        elif order[6] == 'paid':
            keyboard.append([InlineKeyboardButton("📦 Отправить данные", callback_data=f'send_account_data_{order[0]}')])
        elif order[6] == 'data_sent':
            keyboard.append([InlineKeyboardButton("🔐 Отправить код", callback_data=f'admin_send_code_{order[0]}')])

        keyboard.append([InlineKeyboardButton("◀️ НАЗАД", callback_data='admin_orders')])
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.message.reply_text(
            format_message("ДЕТАЛИ ЗАКАЗА", details_text, "📋"),
            parse_mode='Markdown',
            reply_markup=reply_markup
        )


# Отправка ссылки на оплату
async def handle_qr_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    order_id = context.user_data.get('current_order_id')
    if not order_id:
        await update.message.reply_text(format_error_message("Ошибка: не указан номер заказа."), parse_mode='Markdown')
        return ConversationHandler.END

    payment_info = update.message.text.strip()

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("""UPDATE accounts 
                 SET qr_link = ? 
                 WHERE id = (SELECT account_id FROM orders WHERE id = ?)""",
              (payment_info, order_id))

    c.execute("UPDATE orders SET status = 'waiting_payment' WHERE id = ?", (order_id,))

    c.execute("SELECT user_id FROM orders WHERE id = ?", (order_id,))
    user_id = c.fetchone()[0]

    conn.commit()
    conn.close()

    context.user_data.pop('waiting_for_qr_link', None)
    context.user_data.pop('current_order_id', None)

    # Отправляем пользователю
    keyboard = [[InlineKeyboardButton("💰 Я оплатил", callback_data=f'user_paid_{order_id}')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    payment_text = (
        f"💰 *ИНФОРМАЦИЯ ДЛЯ ОПЛАТЫ*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 *Заказ:* №{order_id}\n\n"
        f"📌 *Реквизиты:*\n"
        f"```\n{payment_info}\n```\n\n"
        f"✅ *После оплаты нажмите кнопку ниже*"
    )

    await context.bot.send_message(
        chat_id=user_id,
        text=payment_text,
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

    await update.message.reply_text(
        format_success_message(f"✅ Информация об оплате отправлена для заказа №{order_id}"),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(update.effective_user.id)
    )
    return ConversationHandler.END


# Обработка кода от админа (теперь сразу завершает заказ)
async def handle_code_from_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    order_id = context.user_data.get('current_order_id')
    if not order_id:
        await update.message.reply_text(format_error_message("Ошибка: не указан номер заказа."), parse_mode='Markdown')
        return ConversationHandler.END

    code = update.message.text.strip()

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    # Сохраняем код (для истории)
    c.execute("""UPDATE accounts 
                 SET verification_code = ? 
                 WHERE id = (SELECT account_id FROM orders WHERE id = ?)""",
              (code, order_id))

    # Получаем данные пользователя и аккаунта
    c.execute("""SELECT o.user_id, a.account_data, a.name 
                 FROM orders o
                 JOIN accounts a ON o.account_id = a.id
                 WHERE o.id = ?""", (order_id,))
    result = c.fetchone()
    user_id, account_data, account_name = result

    # Обновляем статус заказа
    c.execute("UPDATE orders SET status = 'completed', completed_at = ? WHERE id = ?", (datetime.now(), order_id))
    c.execute("UPDATE accounts SET status = 'sold' WHERE id = (SELECT account_id FROM orders WHERE id = ?)",
              (order_id,))

    conn.commit()
    conn.close()

    context.user_data.pop('waiting_for_code_from_admin', None)
    context.user_data.pop('current_order_id', None)

    # Отправляем пользователю сообщение об успешной покупке
    completion_text = (
        f"🎉 *ПОЗДРАВЛЯЕМ С ПОКУПКОЙ!* 🎉\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 *Заказ №{order_id}*\n"
        f"📱 *Аккаунт:* {account_name}\n\n"
        f"🔐 *Код подтверждения:* `{code}`\n\n"
        f"📌 *Данные для входа:*\n"
        f"```\n{account_data}\n```\n\n"
        f"✅ *Покупка успешно завершена!*\n"
        f"❤️ Спасибо, что выбрали {STORE_NAME}!\n"
        f"🌟 Ждем вас снова!"
    )

    await context.bot.send_message(
        chat_id=user_id,
        text=completion_text,
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )

    # Уведомляем админа
    await update.message.reply_text(
        format_success_message(f"✅ Код отправлен и заказ №{order_id} завершен!"),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(update.effective_user.id)
    )

    return ConversationHandler.END


# Отправка данных аккаунта
async def handle_account_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    order_id = context.user_data.get('current_order_id')
    if not order_id:
        await update.message.reply_text(format_error_message("Ошибка: не указан номер заказа."), parse_mode='Markdown')
        return ConversationHandler.END

    account_data = update.message.text

    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("""UPDATE accounts 
                 SET account_data = ? 
                 WHERE id = (SELECT account_id FROM orders WHERE id = ?)""",
              (account_data, order_id))

    c.execute("UPDATE orders SET status = 'data_sent', data_sent_at = ? WHERE id = ?", (datetime.now(), order_id))

    c.execute("SELECT user_id FROM orders WHERE id = ?", (order_id,))
    user_id = c.fetchone()[0]

    conn.commit()
    conn.close()

    context.user_data.pop('waiting_for_account_data', None)
    context.user_data.pop('current_order_id', None)

    # Отправляем данные пользователю
    data_text = (
        f"📦 *ДАННЫЕ АККАУНТА*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 *Заказ:* №{order_id}\n\n"
        f"📱 *Данные для входа:*\n"
        f"```\n{account_data}\n```\n\n"
        f"🔐 *Далее запросите код подтверждения*\n"
        f"в разделе 'Мои заказы'"
    )

    await context.bot.send_message(
        chat_id=user_id,
        text=data_text,
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )

    # Добавляем кнопку получения кода
    keyboard = [[InlineKeyboardButton("🔐 Получить код", callback_data=f'request_code_{order_id}')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_message(
        chat_id=user_id,
        text="👇 *Нажмите кнопку для получения кода*",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

    await update.message.reply_text(
        format_success_message(f"✅ Данные аккаунта отправлены для заказа №{order_id}"),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(update.effective_user.id)
    )

    return ConversationHandler.END


# Управление аккаунтами
async def manage_accounts(query):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute(
        "SELECT id, name, price, status FROM accounts WHERE status IN ('available', 'sold') ORDER BY status, created_at DESC")
    accounts = c.fetchall()
    conn.close()

    keyboard = [
        [InlineKeyboardButton("➕ Добавить новый", callback_data='add_account')],
    ]

    available_count = 0
    sold_count = 0

    if accounts:
        for account in accounts:
            if account[3] == 'available':
                available_count += 1
                keyboard.append([
                    InlineKeyboardButton(
                        f"✅ {account[1]} - {account[2]} ₽",
                        callback_data=f'view_account_{account[0]}'
                    )
                ])
                keyboard.append([
                    InlineKeyboardButton(
                        f"🗑 Удалить {account[1]}",
                        callback_data=f'delete_account_{account[0]}'
                    )
                ])
            elif account[3] == 'sold':
                sold_count += 1
                keyboard.append([
                    InlineKeyboardButton(
                        f"❌ {account[1]} - {account[2]} ₽ (ПРОДАНО)",
                        callback_data=f'view_account_{account[0]}'
                    )
                ])
                keyboard.append([
                    InlineKeyboardButton(
                        f"🗑 Удалить {account[1]}",
                        callback_data=f'delete_account_{account[0]}'
                    )
                ])

    keyboard.append([InlineKeyboardButton("🗑 Очистить все проданные", callback_data='clean_sold_accounts')])
    keyboard.append([InlineKeyboardButton("◀️ НАЗАД", callback_data='admin_panel')])
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(
        format_message(
            "УПРАВЛЕНИЕ АККАУНТАМИ",
            f"✅ В наличии: *{available_count}*\n❌ Продано: *{sold_count}*",
            "📱"
        ),
        parse_mode='Markdown',
        reply_markup=reply_markup
    )


# Добавление нового аккаунта - название
async def add_account_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    account_name = update.message.text.strip()
    context.user_data['new_account_name'] = account_name

    await update.message.reply_text(
        format_waiting_message("💰 *Введите цену аккаунта*\n\nТолько цифры, например: 500"),
        parse_mode='Markdown'
    )
    return WAITING_ACCOUNT_PRICE


# Добавление нового аккаунта - цена
async def add_account_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    try:
        price = int(update.message.text.strip())
        context.user_data['new_account_price'] = price

        await update.message.reply_text(
            format_waiting_message("📝 *Введите описание аккаунта*\n\nНапример: Аккаунт 2020 года, Premium"),
            parse_mode='Markdown'
        )
        return WAITING_ACCOUNT_DESC
    except ValueError:
        await update.message.reply_text(format_error_message("Ошибка! Введите число."), parse_mode='Markdown')
        return WAITING_ACCOUNT_PRICE


# Добавление нового аккаунта - описание и сохранение
async def add_account_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text(format_error_message("У вас нет прав для этого действия."),
                                        parse_mode='Markdown')
        return ConversationHandler.END

    description = update.message.text
    name = context.user_data.get('new_account_name')
    price = context.user_data.get('new_account_price')

    if not name or not price:
        await update.message.reply_text(format_error_message("Ошибка: данные не найдены. Начните заново."),
                                        parse_mode='Markdown')
        context.user_data.pop('new_account_name', None)
        context.user_data.pop('new_account_price', None)
        return ConversationHandler.END

    try:
        conn = sqlite3.connect('bot_database.db')
        c = conn.cursor()
        c.execute("""INSERT INTO accounts (name, price, description, created_at)
                     VALUES (?, ?, ?, ?)""",
                  (name, price, description, datetime.now()))
        conn.commit()
        conn.close()

        context.user_data.pop('new_account_name', None)
        context.user_data.pop('new_account_price', None)

        await update.message.reply_text(
            format_success_message(f"✅ Аккаунт '{name}' добавлен в продажу!"),
            parse_mode='Markdown',
            reply_markup=get_main_menu_keyboard(update.effective_user.id)
        )

        keyboard = [
            [InlineKeyboardButton("📱 Управление", callback_data='admin_accounts')],
            [InlineKeyboardButton("⚙️ Админ панель", callback_data='admin_panel')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("👇 Выберите действие:", reply_markup=reply_markup)

    except Exception as e:
        logger.error(f"Ошибка при сохранении аккаунта: {e}")
        await update.message.reply_text(format_error_message(f"Ошибка: {e}"), parse_mode='Markdown')

    return ConversationHandler.END


# Удаление аккаунта
async def delete_account(query, account_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()

    c.execute("SELECT name FROM accounts WHERE id = ?", (account_id,))
    account = c.fetchone()

    if account:
        c.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        await query.message.reply_text(format_success_message(f"✅ Аккаунт '{account[0]}' удален"),
                                       parse_mode='Markdown')

    conn.commit()
    conn.close()

    await manage_accounts(query)


# Отмена действия
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    await update.message.reply_text(
        format_error_message("❌ Действие отменено."),
        parse_mode='Markdown',
        reply_markup=get_main_menu_keyboard(user_id)
    )
    context.user_data.clear()
    return ConversationHandler.END


def main():
    init_db()

    application = Application.builder().token(TOKEN).build()

    # ConversationHandler для отправки ссылки на оплату
    qr_link_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_callback, pattern='^send_qr_link_')],
        states={
            WAITING_QR_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_qr_link)]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="qr_link_conversation"
    )

    # ConversationHandler для отправки данных аккаунта
    account_data_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_callback, pattern='^send_account_data_')],
        states={
            WAITING_ACCOUNT_DATA: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_account_data)]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="account_data_conversation",
        allow_reentry=True
    )

    # ConversationHandler для добавления аккаунта
    add_account_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_callback, pattern='^add_account$')],
        states={
            WAITING_ACCOUNT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_name)],
            WAITING_ACCOUNT_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_price)],
            WAITING_ACCOUNT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_desc)]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="add_account_conversation",
        allow_reentry=True
    )

    # ConversationHandler для кода от админа
    code_from_admin_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_callback, pattern='^admin_send_code_')],
        states={
            WAITING_CODE_FROM_ADMIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_code_from_admin)]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="code_from_admin_conversation"
    )

    # Регистрация обработчиков
    application.add_handler(add_account_conv)
    application.add_handler(qr_link_conv)
    application.add_handler(account_data_conv)
    application.add_handler(code_from_admin_conv)
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('cancel', cancel))

    print(f"✨ {STORE_NAME} БОТ ЗАПУЩЕН ✨")
    print(f"👤 Админ ID: {ADMIN_IDS}")
    print("📌 Статусы заказов:")
    print("  • pending_payment - Ожидает ссылку")
    print("  • waiting_payment - Ожидает оплаты")
    print("  • paid - Оплачен")
    print("  • data_sent - Данные отправлены")
    print("  • completed - Завершен")

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()