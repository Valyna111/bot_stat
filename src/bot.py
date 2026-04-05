import os
import logging
import json
import calendar
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List

from telegram import Update, BotCommand, BotCommandScopeDefault, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.constants import ParseMode
from dotenv import load_dotenv

# Импортируем модули
from registration import registration
from mangabuff_auth import get_mangabuff_session
from mangabuff_data import get_simple_day_data
from mangabuff_week_data import get_simple_week_data
from mangabuff_month_data import get_simple_month_data
from mangabuff_members import get_simple_members_list, save_members_to_file, get_all_members

# Загружаем настройки
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Токен бота
TOKEN = os.getenv('TELEGRAM_TOKEN')
if not TOKEN:
    raise ValueError("❌ TELEGRAM_TOKEN не найден")

# ========== СИСТЕМА БРОНИРОВАНИЯ ==========

class BookingSystem:
    def __init__(self, data_file="bookings.json"):
        self.data_file = data_file
        self.bookings = self.load_bookings()
        
    def load_bookings(self) -> Dict:
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def save_bookings(self):
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(self.bookings, f, ensure_ascii=False, indent=2)
    
    def is_weekend(self, date_str: str) -> bool:
        date = datetime.strptime(date_str, "%Y-%m-%d")
        return date.weekday() >= 5
    
    def is_valid_booking(self, telegram_username: str, date_str: str, time_slots: List[str]) -> tuple:
        if self.is_weekend(date_str):
            return False, "❌ Брони на субботу и воскресенье не принимаются"
        
        if len(time_slots) > 4:
            return False, "❌ Нельзя бронировать более 2 часов подряд"
        
        if not self.are_slots_continuous(time_slots):
            return False, "❌ Слоты должны быть непрерывными"
        
        for slot in time_slots:
            if self.is_slot_booked(date_str, slot):
                return False, f"❌ Слот {slot} уже занят"
        
        user_daily_slots = []
        for booking in self.bookings.values():
            if booking.get('user') == telegram_username and booking.get('date') == date_str:
                user_daily_slots.extend(booking.get('time_slots', []))
        
        user_daily_slots.extend(time_slots)
        total_hours = len(set(user_daily_slots)) * 0.5
        
        if total_hours > 18:
            return False, f"❌ Превышен лимит 18 часов. У вас уже {total_hours - len(time_slots)*0.5} часов"
        
        return True, "✅ Бронь доступна"
    
    def are_slots_continuous(self, time_slots: List[str]) -> bool:
        if not time_slots:
            return False
        
        slot_minutes = []
        for slot in sorted(time_slots):
            hours, minutes = map(int, slot.split(':'))
            slot_minutes.append(hours * 60 + minutes)
        
        for i in range(1, len(slot_minutes)):
            if slot_minutes[i] - slot_minutes[i-1] != 30:
                return False
        
        return True
    
    def is_slot_booked(self, date_str: str, time_slot: str) -> bool:
        for booking in self.bookings.values():
            if booking.get('date') == date_str and time_slot in booking.get('time_slots', []):
                return True
        return False
    
    def add_booking(self, telegram_username: str, date_str: str, time_slots: List[str]) -> tuple:
        booking_id = f"{date_str}_{telegram_username}_{int(datetime.now().timestamp())}"
        
        self.bookings[booking_id] = {
            'id': booking_id,
            'user': telegram_username,
            'date': date_str,
            'time_slots': sorted(time_slots),
            'created_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'total_hours': len(time_slots) * 0.5
        }
        
        self.save_bookings()
        return True, f"✅ Бронь создана! ID: {booking_id}"
    
    def get_user_bookings(self, telegram_username: str) -> List[Dict]:
        user_bookings = []
        for booking in self.bookings.values():
            if booking.get('user') == telegram_username:
                user_bookings.append(booking)
        return sorted(user_bookings, key=lambda x: (x['date'], x['time_slots'][0] if x['time_slots'] else ''))
    
    def get_date_bookings(self, date_str: str) -> List[Dict]:
        date_bookings = []
        for booking in self.bookings.values():
            if booking.get('date') == date_str:
                date_bookings.append(booking)
        return sorted(date_bookings, key=lambda x: x['time_slots'][0] if x['time_slots'] else '')
    
    def cancel_booking(self, booking_id: str, telegram_username: str) -> tuple:
        if booking_id in self.bookings:
            booking = self.bookings[booking_id]
            if booking.get('user') == telegram_username:
                del self.bookings[booking_id]
                self.save_bookings()
                return True, "✅ Бронь отменена"
            else:
                return False, "❌ Нельзя отменить чужую бронь"
        return False, "❌ Бронь не найдена"
    
    def get_available_slots(self, date_str: str) -> List[str]:
        all_slots = []
        for hour in range(24):
            for minute in [0, 30]:
                all_slots.append(f"{hour:02d}:{minute:02d}")
        
        booked_slots = []
        for booking in self.bookings.values():
            if booking.get('date') == date_str:
                booked_slots.extend(booking.get('time_slots', []))
        
        return [slot for slot in all_slots if slot not in booked_slots]
    
    def get_queue_for_date(self, date_str: str) -> List[Dict]:
        bookings = self.get_date_bookings(date_str)
        
        queue = []
        for booking in bookings:
            start = booking['time_slots'][0]
            end_slot = booking['time_slots'][-1]
            hours, minutes = map(int, end_slot.split(':'))
            end = f"{(hours * 60 + minutes + 30) // 60:02d}:{(hours * 60 + minutes + 30) % 60:02d}"
            
            queue.append({
                'user': booking['user'],
                'time': f"{start} - {end}",
                'hours': booking['total_hours']
            })
        
        return queue
    
    def get_available_time_windows(self, date_str: str, duration_minutes: int = 30) -> List[Dict]:
        available = self.get_available_slots(date_str)
        sorted_slots = sorted(available)
        
        windows = []
        slots_needed = duration_minutes // 30
        
        for i in range(len(sorted_slots) - slots_needed + 1):
            window_slots = sorted_slots[i:i + slots_needed]
            
            if self.are_slots_continuous(window_slots):
                start = window_slots[0]
                end_slot = window_slots[-1]
                hours, minutes = map(int, end_slot.split(':'))
                end = f"{(hours * 60 + minutes + 30) // 60:02d}:{(hours * 60 + minutes + 30) % 60:02d}"
                
                windows.append({
                    'start': start,
                    'end': end,
                    'slots': window_slots,
                    'duration': duration_minutes
                })
        
        return windows

# ========== ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ==========

registering_users = {}
booking_states = {}
booking_system = BookingSystem()

# ========== ПОСТОЯННЫЕ КЛАВИАТУРЫ (REPLY KEYBOARD) ==========

class ReplyKeyboards:
    """Постоянные кнопки в интерфейсе Telegram"""
    
    @staticmethod
    def main_menu(is_registered: bool = False):
        """Главное меню с постоянными кнопками"""
        
        if is_registered:
            keyboard = [
                [KeyboardButton("📊 Вклады за сутки"), KeyboardButton("📅 Вклады за неделю")],
                [KeyboardButton("📆 Вклады за месяц"), KeyboardButton("👥 Список участников")],
                [KeyboardButton("📊📅📆 Вся статистика"), KeyboardButton("⏰ Бронирование")],
                [KeyboardButton("❓ Помощь")]
            ]
        else:
            keyboard = [
                [KeyboardButton("📝 Зарегистрироваться")],
                [KeyboardButton("📊 Вклады за сутки"), KeyboardButton("📅 Вклады за неделю")],
                [KeyboardButton("📆 Вклады за месяц"), KeyboardButton("👥 Список участников")],
                [KeyboardButton("⏰ Бронирование"), KeyboardButton("❓ Помощь")]
            ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False,
            input_field_placeholder="Нажмите кнопку для действия"
        )
    
    @staticmethod
    def booking_menu():
        """Меню бронирования"""
        keyboard = [
            [KeyboardButton("➕ Создать бронь")],
            [KeyboardButton("📋 Мои брони"), KeyboardButton("📅 Очередь на дату")],
            [KeyboardButton("❌ Отменить бронь")],
            [KeyboardButton("🔙 На главную")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False,
            input_field_placeholder="Выберите действие с бронированием"
        )
    
    @staticmethod
    def duration_menu(date_str: str):
        """Выбор продолжительности"""
        keyboard = [
            [KeyboardButton("⏱️ 30 минут"), KeyboardButton("⏱️ 1 час")],
            [KeyboardButton("⏱️ 1.5 часа"), KeyboardButton("⏱️ 2 часа")],
            [KeyboardButton("🔙 Назад к бронированию"), KeyboardButton("❌ Отмена")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False
        )
    
    @staticmethod
    def queue_menu():
        """Меню очереди"""
        keyboard = [
            [KeyboardButton("📅 Сегодня")],
            [KeyboardButton("📅 Завтра")],
            [KeyboardButton("📅 Послезавтра")],
            [KeyboardButton("🔙 Назад к бронированию")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False
        )
    
    @staticmethod
    def cancel_menu():
        """Меню с отменой"""
        keyboard = [
            [KeyboardButton("❌ Отмена")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=True
        )
    
    @staticmethod
    def confirm_menu():
        """Меню подтверждения"""
        keyboard = [
            [KeyboardButton("✅ Подтвердить"), KeyboardButton("❌ Отмена")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=True
        )
    
    @staticmethod
    def back_to_main():
        """Возврат на главную"""
        keyboard = [
            [KeyboardButton("🔙 На главную")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False
        )


class ButtonText:
    """Тексты кнопок для сравнения"""
    REGISTER = "📝 Зарегистрироваться"
    DAY_DATA = "📊 Вклады за сутки"
    WEEK_DATA = "📅 Вклады за неделю"
    MONTH_DATA = "📆 Вклады за месяц"
    MEMBERS = "👥 Список участников"
    ALL_STATS = "📊📅📆 Вся статистика"
    BOOKING = "⏰ Бронирование"
    HELP = "❓ Помощь"
    
    CREATE_BOOKING = "➕ Создать бронь"
    MY_BOOKINGS = "📋 Мои брони"
    QUEUE = "📅 Очередь на дату"
    CANCEL_BOOKING = "❌ Отменить бронь"
    
    BACK_MAIN = "🔙 На главную"
    BACK_BOOKING = "🔙 Назад к бронированию"
    CANCEL = "❌ Отмена"
    CONFIRM = "✅ Подтвердить"
    
    DUR_30 = "⏱️ 30 минут"
    DUR_60 = "⏱️ 1 час"
    DUR_90 = "⏱️ 1.5 часа"
    DUR_120 = "⏱️ 2 часа"
    
    TODAY = "📅 Сегодня"
    TOMORROW = "📅 Завтра"
    DAY_AFTER = "📅 Послезавтра"

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    username = user.username or user.first_name
    return registration.is_registered_by_username(username)

async def send_long_message(update, context, text, keyboard):
    """Отправка длинного сообщения"""
    if len(text) > 4000:
        parts = []
        current = ""
        
        for line in text.split('\n'):
            if len(current) + len(line) + 1 > 4000:
                parts.append(current)
                current = line + "\n"
            else:
                current += line + "\n"
        
        if current:
            parts.append(current)
        
        if parts:
            if hasattr(update, 'message'):
                await update.message.reply_text(parts[0], parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
            else:
                await update.edit_message_text(parts[0], parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
            
            for part in parts[1:]:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=part,
                    parse_mode=ParseMode.MARKDOWN
                )
    else:
        if hasattr(update, 'message'):
            await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
        else:
            await update.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def delete_old_commands(application: Application):
    """Удаляет все старые команды бота"""
    try:
        await application.bot.delete_my_commands()
        await application.bot.delete_my_commands(scope=BotCommandScopeDefault())
        print("✅ Все старые команды удалены")
        print("📱 Теперь бот работает с постоянными кнопками внизу экрана")
    except Exception as e:
        print(f"⚠️ Ошибка при удалении команд: {e}")

# ========== ОСНОВНЫЕ ОБРАБОТЧИКИ ==========

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start - показывает постоянные кнопки"""
    user = update.effective_user
    username = user.username or user.first_name
    
    # Очищаем состояния
    if username in booking_states:
        del booking_states[username]
    
    is_reg = registration.is_registered_by_username(username)
    
    text = f"""
👋 Привет, @{username}!

📊 *Бот для отслеживания вкладов*
⏰ *Система бронирования времени*

{"Используйте кнопки ниже 👇" if is_reg else "Для начала работы нажмите кнопку регистрации 👇"}
"""
    
    keyboard = ReplyKeyboards.main_menu(is_reg)
    
    if update.message:
        await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
    elif update.callback_query:
        await update.callback_query.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
        await update.callback_query.message.delete()

# ========== РЕГИСТРАЦИЯ ==========

async def start_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начинаем регистрацию"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"✅ @{username} уже зарегистрирован!",
            reply_markup=ReplyKeyboards.main_menu(True)
        )
        return
    
    registering_users[username] = True
    
    text = f"""
📝 *Регистрация для @{username}*

Отправьте ссылку на профиль mangabuff.ru:

🔗 *Пример:* https://mangabuff.ru/users/392560
💡 *Или просто введите ID:* 392560
"""
    
    await update.message.reply_text(
        text, 
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.cancel_menu()
    )

async def handle_registration_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка регистрации"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if username not in registering_users:
        return
    
    url = update.message.text.strip()
    processing = await update.message.reply_text("🔄 Проверяю данные...")
    
    success, message = registration.register_user(username, url)
    
    del registering_users[username]
    await processing.delete()
    
    await update.message.reply_text(
        message,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.main_menu(success)
    )

# ========== СТАТИСТИКА ==========

async def get_day_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Статистика за сутки"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    msg = await update.message.reply_text(
        "🔄 Получаю данные за сутки...",
        reply_markup=ReplyKeyboards.main_menu(True)
    )
    
    try:
        driver = get_mangabuff_session(headless=True)
        if not driver:
            await msg.edit_text(
                "❌ Ошибка авторизации на сайте",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
            return
        
        data = get_simple_day_data(driver)
        driver.quit()
        
        await send_long_message(update, context, data, ReplyKeyboards.main_menu(True))
        
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await msg.edit_text(
            f"❌ Ошибка: {str(e)[:100]}",
            reply_markup=ReplyKeyboards.main_menu(True)
        )

async def get_week_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Статистика за неделю"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    msg = await update.message.reply_text(
        "🔄 Получаю данные за неделю...",
        reply_markup=ReplyKeyboards.main_menu(True)
    )
    
    try:
        driver = get_mangabuff_session(headless=True)
        if not driver:
            await msg.edit_text(
                "❌ Ошибка авторизации",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
            return
        
        data = get_simple_week_data(driver)
        driver.quit()
        
        await send_long_message(update, context, data, ReplyKeyboards.main_menu(True))
        
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await msg.edit_text(
            f"❌ Ошибка: {str(e)[:100]}",
            reply_markup=ReplyKeyboards.main_menu(True)
        )

async def get_month_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Статистика за месяц"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    msg = await update.message.reply_text(
        "🔄 Получаю данные за месяц...",
        reply_markup=ReplyKeyboards.main_menu(True)
    )
    
    try:
        driver = get_mangabuff_session(headless=True)
        if not driver:
            await msg.edit_text(
                "❌ Ошибка авторизации",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
            return
        
        data = get_simple_month_data(driver)
        driver.quit()
        
        await send_long_message(update, context, data, ReplyKeyboards.main_menu(True))
        
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await msg.edit_text(
            f"❌ Ошибка: {str(e)[:100]}",
            reply_markup=ReplyKeyboards.main_menu(True)
        )

async def get_members_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Список участников"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    msg = await update.message.reply_text(
        "🔄 Получаю список участников...",
        reply_markup=ReplyKeyboards.main_menu(True)
    )
    
    try:
        driver = get_mangabuff_session(headless=True)
        if not driver:
            await msg.edit_text(
                "❌ Ошибка авторизации",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
            return
        
        data = get_simple_members_list(driver, format_type="numbered")
        
        full = get_all_members(driver)
        if full and full.get('success'):
            save_members_to_file(full)
            data += "\n\n✅ *Список сохранен в members.json*"
        
        driver.quit()
        
        await send_long_message(update, context, data, ReplyKeyboards.main_menu(True))
        
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await msg.edit_text(
            f"❌ Ошибка: {str(e)[:100]}",
            reply_markup=ReplyKeyboards.main_menu(True)
        )

async def get_all_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вся статистика сразу"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    msg = await update.message.reply_text(
        "🔄 Получаю всю статистику...",
        reply_markup=ReplyKeyboards.main_menu(True)
    )
    
    try:
        driver = get_mangabuff_session(headless=True)
        if not driver:
            await msg.edit_text(
                "❌ Ошибка авторизации",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
            return
        
        day = get_simple_day_data(driver)
        week = get_simple_week_data(driver)
        month = get_simple_month_data(driver)
        driver.quit()
        
        combined = f"{day}\n\n{week}\n\n{month}"
        await send_long_message(update, context, combined, ReplyKeyboards.main_menu(True))
        
    except Exception as e:
        logging.error(f"Ошибка: {e}")
        await msg.edit_text(
            f"❌ Ошибка: {str(e)[:100]}",
            reply_markup=ReplyKeyboards.main_menu(True)
        )

# ========== СИСТЕМА БРОНИРОВАНИЯ ==========

async def show_booking_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню бронирования"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if not registration.is_registered_by_username(username):
        await update.message.reply_text(
            f"❌ @{username}, сначала зарегистрируйтесь!",
            reply_markup=ReplyKeyboards.main_menu(False)
        )
        return
    
    text = f"""
⏰ *СИСТЕМА БРОНИРОВАНИЯ*

👤 Пользователь: @{username}

*Правила:*
• ❌ Без броней на выходные
• ⏱️ Максимум 2 часа подряд
• 📊 Лимит 18 часов в сутки

Выберите действие:
"""
    
    await update.message.reply_text(
        text, 
        parse_mode=ParseMode.MARKDOWN, 
        reply_markup=ReplyKeyboards.booking_menu()
    )

async def create_booking_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало создания брони"""
    user = update.effective_user
    username = user.username or user.first_name
    
    booking_states[username] = {
        'step': 'date',
        'date': None,
        'duration': 30,
        'window': None
    }
    
    text = f"""
📅 *ВЫБОР ДАТЫ*

👤 Пользователь: @{username}

Введите дату в формате ГГГГ-ММ-ДД:
Например: 2024-03-15

*Доступны только будние дни*
"""
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.cancel_menu()
    )

async def handle_date_input(update: Update, context: ContextTypes.DEFAULT_TYPE, date_str: str):
    """Обработка ввода даты"""
    user = update.effective_user
    username = user.username or user.first_name
    
    try:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        
        # Проверка на выходной
        if booking_system.is_weekend(date_str):
            await update.message.reply_text(
                "❌ Брони на выходные не принимаются!",
                reply_markup=ReplyKeyboards.cancel_menu()
            )
            return
        
        # Проверка на прошедшую дату
        if date_obj.date() < datetime.now().date():
            await update.message.reply_text(
                "❌ Нельзя бронировать на прошедшие даты!",
                reply_markup=ReplyKeyboards.cancel_menu()
            )
            return
        
        booking_states[username]['date'] = date_str
        booking_states[username]['step'] = 'duration'
        
        months = ["января", "февраля", "марта", "апреля", "мая", "июня",
                  "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        
        text = f"""
⏱️ *ВЫБОР ПРОДОЛЖИТЕЛЬНОСТИ*

📅 Дата: {date_obj.day} {months[date_obj.month-1]}
👤 Пользователь: @{username}

Выберите продолжительность:
"""
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboards.duration_menu(date_str)
        )
        
    except ValueError:
        await update.message.reply_text(
            "❌ Неверный формат даты! Используйте ГГГГ-ММ-ДД",
            reply_markup=ReplyKeyboards.cancel_menu()
        )

async def handle_duration_choice(update: Update, context: ContextTypes.DEFAULT_TYPE, duration_text: str):
    """Обработка выбора продолжительности"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if username not in booking_states:
        await update.message.reply_text(
            "❌ Сессия истекла. Начните заново.",
            reply_markup=ReplyKeyboards.booking_menu()
        )
        return
    
    duration_map = {
        ButtonText.DUR_30: 30,
        ButtonText.DUR_60: 60,
        ButtonText.DUR_90: 90,
        ButtonText.DUR_120: 120
    }
    
    duration = duration_map.get(duration_text)
    if not duration:
        return
    
    date_str = booking_states[username]['date']
    booking_states[username]['duration'] = duration
    booking_states[username]['step'] = 'time'
    
    # Получаем доступные окна
    windows = booking_system.get_available_time_windows(date_str, duration)
    
    if not windows:
        await update.message.reply_text(
            f"❌ Нет свободных окон на {duration} мин. Выберите другую продолжительность.",
            reply_markup=ReplyKeyboards.duration_menu(date_str)
        )
        return
    
    # Показываем доступные окна
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    months = ["января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря"]
    
    text = f"""
🕒 *ДОСТУПНЫЕ ОКНА*

📅 {date_obj.day} {months[date_obj.month-1]}
⏱️ {duration} мин

Выберите время (введите в формате ЧЧ:ММ):
"""
    
    # Показываем список доступных окон
    windows_text = "\n".join([f"• {w['start']} - {w['end']}" for w in windows[:10]])
    text += f"\n\n{windows_text}\n\n(введите начальное время, например: {windows[0]['start']})"
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.cancel_menu()
    )

async def handle_time_input(update: Update, context: ContextTypes.DEFAULT_TYPE, time_str: str):
    """Обработка ввода времени"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if username not in booking_states:
        return
    
    state = booking_states[username]
    date_str = state['date']
    duration = state['duration']
    
    try:
        # Проверяем формат времени
        start_time = datetime.strptime(time_str, "%H:%M").strftime("%H:%M")
        
        # Получаем доступные окна
        windows = booking_system.get_available_time_windows(date_str, duration)
        
        # Ищем выбранное окно
        selected_window = None
        for w in windows:
            if w['start'] == start_time:
                selected_window = w
                break
        
        if not selected_window:
            await update.message.reply_text(
                "❌ Это время недоступно. Выберите из списка выше.",
                reply_markup=ReplyKeyboards.cancel_menu()
            )
            return
        
        # Генерируем слоты
        start_dt = datetime.strptime(start_time, "%H:%M")
        slots = [(start_dt + timedelta(minutes=30*i)).strftime("%H:%M") for i in range(duration // 30)]
        
        window_data = {
            'start': start_time,
            'end': selected_window['end'],
            'slots': slots,
            'duration': duration,
            'date': date_str
        }
        
        booking_states[username]['window'] = window_data
        booking_states[username]['step'] = 'confirm'
        
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        months = ["января", "февраля", "марта", "апреля", "мая", "июня",
                  "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        
        text = f"""
✅ *ПОДТВЕРЖДЕНИЕ*

👤 @{username}
📅 {date_obj.day} {months[date_obj.month-1]}
⏰ {start_time} - {selected_window['end']}
⏱️ {duration} мин ({len(slots)} слотов)

Подтвердить бронь?
"""
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboards.confirm_menu()
        )
        
    except ValueError:
        await update.message.reply_text(
            "❌ Неверный формат времени! Используйте ЧЧ:ММ",
            reply_markup=ReplyKeyboards.cancel_menu()
        )

async def confirm_booking_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение брони"""
    user = update.effective_user
    username = user.username or user.first_name
    
    if username not in booking_states:
        await update.message.reply_text(
            "❌ Сессия истекла",
            reply_markup=ReplyKeyboards.booking_menu()
        )
        return
    
    window = booking_states[username]['window']
    
    valid, message = booking_system.is_valid_booking(username, window['date'], window['slots'])
    
    if not valid:
        await update.message.reply_text(
            f"❌ {message}",
            reply_markup=ReplyKeyboards.booking_menu()
        )
        return
    
    success, result = booking_system.add_booking(username, window['date'], window['slots'])
    
    del booking_states[username]
    
    if success:
        date_obj = datetime.strptime(window['date'], "%Y-%m-%d")
        months = ["января", "февраля", "марта", "апреля", "мая", "июня",
                  "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        
        text = f"""
✅ *БРОНЬ ПОДТВЕРЖДЕНА*

📅 {date_obj.day} {months[date_obj.month-1]}
⏰ {window['start']} - {window['end']}
⏱️ {len(window['slots']) * 0.5} ч.

💡 *Не забудьте сделать вклад!*
"""
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboards.booking_menu()
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка при создании брони",
            reply_markup=ReplyKeyboards.booking_menu()
        )

async def show_my_bookings_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Мои брони"""
    user = update.effective_user
    username = user.username or user.first_name
    
    bookings = booking_system.get_user_bookings(username)
    
    if not bookings:
        text = f"""
📋 *ВАШИ БРОНИ*

👤 @{username}

🚫 У вас пока нет броней
"""
    else:
        text = f"""
📋 *ВАШИ БРОНИ*

👤 @{username}
📊 Всего: {len(bookings)}

"""
        for i, b in enumerate(bookings[:5], 1):
            start = b['time_slots'][0]
            end_slot = b['time_slots'][-1]
            h, m = map(int, end_slot.split(':'))
            end = f"{(h*60 + m + 30)//60:02d}:{(h*60 + m + 30)%60:02d}"
            
            text += f"{i}. 📅 {b['date']}\n"
            text += f"   ⏰ {start} - {end}\n\n"
        
        if len(bookings) > 5:
            text += f"... и еще {len(bookings) - 5}"
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.booking_menu()
    )

async def show_queue_menu_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню очереди"""
    text = f"""
📅 *ПРОСМОТР ОЧЕРЕДИ*

Выберите дату:
"""
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.queue_menu()
    )

async def show_queue_for_date_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, date_str: str):
    """Очередь на конкретную дату"""
    queue = booking_system.get_queue_for_date(date_str)
    
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    months = ["января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря"]
    days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    
    formatted = f"{date_obj.day} {months[date_obj.month-1]} ({days[date_obj.weekday()]})"
    
    if not queue:
        text = f"📅 *ОЧЕРЕДЬ НА {formatted}*\n\n🚫 На эту дату нет броней"
    else:
        text = f"📅 *ОЧЕРЕДЬ НА {formatted}*\n\n"
        for i, item in enumerate(queue, 1):
            text += f"{i}. @{item['user']}\n   ⏰ {item['time']}\n\n"
        text += f"📊 Всего броней: {len(queue)}"
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.queue_menu()
    )

async def show_cancel_menu_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню отмены брони"""
    user = update.effective_user
    username = user.username or user.first_name
    
    bookings = booking_system.get_user_bookings(username)
    
    if not bookings:
        text = "❌ *ОТМЕНА БРОНИ*\n\n🚫 У вас нет броней для отмены"
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboards.booking_menu()
        )
        return
    
    text = "❌ *ОТМЕНА БРОНИ*\n\nВведите номер брони для отмены:\n\n"
    for i, b in enumerate(bookings, 1):
        start = b['time_slots'][0]
        text += f"{i}. {b['date']} {start} (ID: `{b['id'][-8:]}`)\n"
    
    # Сохраняем список броней в контекст
    context.user_data['cancel_bookings'] = bookings
    
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=ReplyKeyboards.cancel_menu()
    )

# ========== ОБРАБОТЧИК СООБЩЕНИЙ ==========

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главный обработчик всех сообщений"""
    user = update.effective_user
    username = user.username or user.first_name
    text = update.message.text
    
    # Регистрация
    if username in registering_users:
        await handle_registration_message(update, context)
        return
    
    # Процесс бронирования
    if username in booking_states:
        step = booking_states[username].get('step', '')
        
        if step == 'date':
            await handle_date_input(update, context, text)
            return
        elif step == 'time':
            await handle_time_input(update, context, text)
            return
        elif step == 'confirm' and text == ButtonText.CONFIRM:
            await confirm_booking_reply(update, context)
            return
    
    # Отмена брони (ввод номера)
    if 'cancel_bookings' in context.user_data and text.isdigit():
        idx = int(text) - 1
        bookings = context.user_data['cancel_bookings']
        if 0 <= idx < len(bookings):
            booking_id = bookings[idx]['id']
            success, message = booking_system.cancel_booking(booking_id, username)
            if success:
                await update.message.reply_text(
                    "✅ Бронь отменена",
                    reply_markup=ReplyKeyboards.booking_menu()
                )
            else:
                await update.message.reply_text(
                    message,
                    reply_markup=ReplyKeyboards.booking_menu()
                )
            del context.user_data['cancel_bookings']
            return
    
    # Главное меню
    if text == ButtonText.REGISTER:
        await start_registration(update, context)
    
    elif text == ButtonText.DAY_DATA:
        await get_day_data(update, context)
    
    elif text == ButtonText.WEEK_DATA:
        await get_week_data(update, context)
    
    elif text == ButtonText.MONTH_DATA:
        await get_month_data(update, context)
    
    elif text == ButtonText.MEMBERS:
        await get_members_list(update, context)
    
    elif text == ButtonText.ALL_STATS:
        await get_all_data(update, context)
    
    elif text == ButtonText.BOOKING:
        await show_booking_menu(update, context)
    
    elif text == ButtonText.HELP:
        help_text = """
❓ *ПОМОЩЬ*

📊 *Статистика:*
• Вклады за сутки/неделю/месяц
• Список всех участников
• Вся статистика сразу

⏰ *Бронирование:*
• Создать бронь на будний день
• Максимум 2 часа подряд
• Лимит 18 часов в сутки

👤 *Регистрация:*
• Нажмите кнопку регистрации
• Отправьте ссылку на профиль

💡 Используйте кнопки ниже для навигации!
"""
        await update.message.reply_text(
            help_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboards.main_menu(
                registration.is_registered_by_username(username)
            )
        )
    
    # Меню бронирования
    elif text == ButtonText.CREATE_BOOKING:
        await create_booking_start(update, context)
    
    elif text == ButtonText.MY_BOOKINGS:
        await show_my_bookings_reply(update, context)
    
    elif text == ButtonText.QUEUE:
        await show_queue_menu_reply(update, context)
    
    elif text == ButtonText.CANCEL_BOOKING:
        await show_cancel_menu_reply(update, context)
    
    # Навигация
    elif text == ButtonText.BACK_MAIN:
        is_reg = registration.is_registered_by_username(username)
        await start(update, context)
    
    elif text == ButtonText.BACK_BOOKING:
        await show_booking_menu(update, context)
    
    elif text == ButtonText.CANCEL:
        if username in booking_states:
            del booking_states[username]
        if 'cancel_bookings' in context.user_data:
            del context.user_data['cancel_bookings']
        await show_booking_menu(update, context)
    
    # Продолжительность
    elif text in [ButtonText.DUR_30, ButtonText.DUR_60, ButtonText.DUR_90, ButtonText.DUR_120]:
        await handle_duration_choice(update, context, text)
    
    # Очередь
    elif text == ButtonText.TODAY:
        date_str = datetime.now().strftime("%Y-%m-%d")
        await show_queue_for_date_reply(update, context, date_str)
    
    elif text == ButtonText.TOMORROW:
        date_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        await show_queue_for_date_reply(update, context, date_str)
    
    elif text == ButtonText.DAY_AFTER:
        date_str = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
        await show_queue_for_date_reply(update, context, date_str)
    
    # Подтверждение
    elif text == ButtonText.CONFIRM:
        await confirm_booking_reply(update, context)
    
    else:
        # Неизвестная команда
        is_reg = registration.is_registered_by_username(username)
        await update.message.reply_text(
            "🤖 Используйте кнопки ниже для навигации 👇",
            reply_markup=ReplyKeyboards.main_menu(is_reg)
        )

# ========== ОБРАБОТЧИК ОШИБОК ==========

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ошибок"""
    logging.error(f"Ошибка: {context.error}", exc_info=True)
    
    try:
        if update and update.message:
            await update.message.reply_text(
                "⚠️ Произошла ошибка. Попробуйте еще раз.",
                reply_markup=ReplyKeyboards.main_menu(True)
            )
    except:
        pass

# ========== ЗАПУСК БОТА ==========

async def post_init(application: Application):
    """Действия после инициализации бота"""
    await delete_old_commands(application)
    
    print("=" * 60)
    print("✅ БОТ С ПОСТОЯННЫМИ КНОПКАМИ ЗАПУЩЕН")
    print("=" * 60)
    print("📱 Постоянные кнопки всегда видны внизу экрана")
    print("   Просто нажимайте на них для действий")
    print("=" * 60)
    print("📊 Доступные разделы:")
    print("   • 📊 Вклады за сутки")
    print("   • 📅 Вклады за неделю")
    print("   • 📆 Вклады за месяц")
    print("   • 👥 Список участников")
    print("   • 📊📅📆 Вся статистика")
    print("   • ⏰ Бронирование")
    print("=" * 60)

def main():
    """Запуск бота"""
    print("=" * 60)
    print("🤖 ЗАПУСК БОТА С ПОСТОЯННЫМИ КНОПКАМИ...")
    print("=" * 60)
    
    application = Application.builder().token(TOKEN).post_init(post_init).build()
    
    # Только команда /start
    application.add_handler(CommandHandler("start", start))
    
    # Главный обработчик сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    print("⏳ Бот запускается...")
    print("=" * 60)
    
    application.run_polling()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️ Бот остановлен")
    except Exception as e:
        print(f"❌ Ошибка: {e}")