import os
import logging
import json
import calendar
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.constants import ParseMode
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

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
            return False, f"❌ Превышен лимит 18 часов в сутки. У вас уже {total_hours - len(time_slots)*0.5} часов"
        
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
        return True, f"✅ Бронь успешно создана! ID: {booking_id}"
    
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
                return True, "✅ Бронь успешно отменена"
            else:
                return False, "❌ Вы не можете отменить чужую бронь"
        return False, "❌ Бронь не найдена"
    
    def get_available_slots(self, date_str: str) -> List[str]:
        all_slots = []
        for hour in range(24):
            for minute in [0, 30]:
                time_str = f"{hour:02d}:{minute:02d}"
                all_slots.append(time_str)
        
        booked_slots = []
        for booking in self.bookings.values():
            if booking.get('date') == date_str:
                booked_slots.extend(booking.get('time_slots', []))
        
        return [slot for slot in all_slots if slot not in booked_slots]
    
    def get_available_time_windows(self, date_str: str, duration_minutes: int = 30) -> List[Dict]:
        """Возвращает список доступных временных окон заданной длительности"""
        available_slots = self.get_available_slots(date_str)
        sorted_slots = sorted(available_slots)
        
        windows = []
        num_slots_needed = duration_minutes // 30
        
        for i in range(len(sorted_slots) - num_slots_needed + 1):
            window_slots = sorted_slots[i:i + num_slots_needed]
            
            # Проверяем, что все слоты в окне доступны и непрерывны
            if self.are_slots_continuous(window_slots):
                start_time = window_slots[0]
                end_slot = window_slots[-1]
                
                # Вычисляем время окончания
                hours, minutes = map(int, end_slot.split(':'))
                end_time = f"{(hours * 60 + minutes + 30) // 60:02d}:{(hours * 60 + minutes + 30) % 60:02d}"
                
                windows.append({
                    'start': start_time,
                    'end': end_time,
                    'slots': window_slots,
                    'duration': duration_minutes
                })
        
        return windows

# ========== КЛАВИАТУРЫ ДЛЯ БРОНИРОВАНИЯ ==========

class BookingKeyboards:
    """Класс для создания клавиатур бронирования"""
    
    @staticmethod
    def get_calendar_keyboard(year=None, month=None):
        """Создает клавиатуру календаря для выбора даты"""
        if year is None or month is None:
            today = datetime.now()
            year = today.year
            month = today.month
        
        months_ru = [
            "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
            "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
        ]
        
        keyboard = [
            [
                InlineKeyboardButton("◀️", callback_data=f"calendar_prev_{year}_{month}"),
                InlineKeyboardButton(f"{months_ru[month-1]} {year}", callback_data="noop"),
                InlineKeyboardButton("▶️", callback_data=f"calendar_next_{year}_{month}")
            ],
            [
                InlineKeyboardButton("Пн", callback_data="noop"),
                InlineKeyboardButton("Вт", callback_data="noop"),
                InlineKeyboardButton("Ср", callback_data="noop"),
                InlineKeyboardButton("Чт", callback_data="noop"),
                InlineKeyboardButton("Пт", callback_data="noop"),
                InlineKeyboardButton("Сб", callback_data="noop"),
                InlineKeyboardButton("Вс", callback_data="noop")
            ]
        ]
        
        cal = calendar.monthcalendar(year, month)
        
        for week in cal:
            row = []
            for day in week:
                if day == 0:
                    row.append(InlineKeyboardButton(" ", callback_data="noop"))
                else:
                    date_str = f"{year}-{month:02d}-{day:02d}"
                    date_obj = datetime(year, month, day)
                    
                    is_weekend = date_obj.weekday() >= 5
                    today = datetime.now().date()
                    is_past = date_obj.date() < today
                    
                    if is_weekend or is_past:
                        row.append(InlineKeyboardButton("❌", callback_data="noop"))
                    else:
                        row.append(InlineKeyboardButton(f"{day}", callback_data=f"select_date_{date_str}"))
            
            keyboard.append(row)
        
        keyboard.append([
            InlineKeyboardButton("⬅️ Назад", callback_data="back_to_booking_menu"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def get_time_windows_keyboard(date_str: str, booking_system: BookingSystem, duration: int = 30):
        """Создает клавиатуру с готовыми промежутками времени"""
        
        # Проверяем, не выходной ли
        if booking_system.is_weekend(date_str):
            return InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Выбран выходной день", callback_data="noop")],
                [InlineKeyboardButton("⬅️ Выбрать другую дату", callback_data="create_booking")]
            ])
        
        # Получаем доступные окна
        windows = booking_system.get_available_time_windows(date_str, duration)
        
        if not windows:
            return InlineKeyboardMarkup([
                [InlineKeyboardButton(f"❌ Нет доступных окон на {duration} мин", callback_data="noop")],
                [InlineKeyboardButton("⬅️ Выбрать другую дату", callback_data="create_booking")]
            ])
        
        keyboard = []
        
        # Заголовок с выбором продолжительности
        duration_text = {
            30: "30 минут",
            60: "1 час", 
            90: "1.5 часа",
            120: "2 часа"
        }.get(duration, f"{duration} мин")
        
        keyboard.append([
            InlineKeyboardButton(f"⏱️ {duration_text}", callback_data="change_duration")
        ])
        
        keyboard.append([
            InlineKeyboardButton("🕒 ВЫБЕРИТЕ ПРОМЕЖУТОК ВРЕМЕНИ", callback_data="noop")
        ])
        
        # Группируем окна по часам для лучшего отображения
        windows_by_hour = {}
        for window in windows:
            hour = int(window['start'].split(':')[0])
            if hour not in windows_by_hour:
                windows_by_hour[hour] = []
            windows_by_hour[hour].append(window)
        
        # Создаем кнопки с промежутками времени
        for hour in sorted(windows_by_hour.keys()):
            hour_windows = windows_by_hour[hour]
            
            # Создаем строки по 2 кнопки
            for i in range(0, len(hour_windows), 2):
                row = []
                for j in range(2):
                    if i + j < len(hour_windows):
                        window = hour_windows[i + j]
                        btn_text = f"🕒 {window['start']}-{window['end']}"
                        callback_data = f"select_window_{window['start']}_{window['end']}"
                        row.append(InlineKeyboardButton(btn_text, callback_data=callback_data))
                
                if row:
                    keyboard.append(row)
        
        # Кнопки навигации
        keyboard.append([
            InlineKeyboardButton("⬅️ Назад к дате", callback_data="create_booking"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def get_duration_selection_keyboard(date_str: str):
        """Клавиатура для выбора продолжительности"""
        keyboard = [
            [
                InlineKeyboardButton("⏱️ 30 минут", callback_data=f"set_duration_30_{date_str}"),
                InlineKeyboardButton("⏱️ 1 час", callback_data=f"set_duration_60_{date_str}")
            ],
            [
                InlineKeyboardButton("⏱️ 1.5 часа", callback_data=f"set_duration_90_{date_str}"),
                InlineKeyboardButton("⏱️ 2 часа", callback_data=f"set_duration_120_{date_str}")
            ],
            [
                InlineKeyboardButton("⬅️ Назад", callback_data="create_booking"),
                InlineKeyboardButton("❌ Отмена", callback_data="cancel")
            ]
        ]
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def get_booking_confirmation_keyboard(window_data: Dict):
        """Клавиатура подтверждения брони"""
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Да, подтвердить бронь", callback_data="final_confirm_booking")],
            [InlineKeyboardButton("🔄 Выбрать другое время", callback_data=f"change_duration_{window_data['date']}_{window_data['duration']}")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ])
    
    @staticmethod
    def get_booking_menu_keyboard():
        """Главное меню бронирования"""
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Создать бронь", callback_data="create_booking")],
            [InlineKeyboardButton("📋 Мои брони", callback_data="my_bookings")],
            [InlineKeyboardButton("📅 Очередь на дату", callback_data="date_queue")],
            [InlineKeyboardButton("❌ Отменить бронь", callback_data="cancel_booking")],
            [InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")]
        ])

# ========== ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ==========

booking_states = {}
booking_system = BookingSystem()

# ========== ОСНОВНЫЕ КОМАНДЫ ==========

def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Вклады за сутки", callback_data="day_data")],
        [InlineKeyboardButton("📅 Вклады за неделю", callback_data="week_data")],
        [InlineKeyboardButton("📆 Вклады за месяц", callback_data="month_data")],
        [InlineKeyboardButton("👥 Список участников", callback_data="members_list")],
        [InlineKeyboardButton("⏰ Бронирование", callback_data="booking")]
    ])

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Вклады за сутки", callback_data="day_data")],
        [InlineKeyboardButton("📅 Вклады за неделю", callback_data="week_data")],
        [InlineKeyboardButton("📆 Вклады за месяц", callback_data="month_data")],
        [InlineKeyboardButton("👥 Список участников", callback_data="members_list")],
        [InlineKeyboardButton("⏰ Бронирование", callback_data="booking")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    telegram_username = user.username or user.first_name
    
    if telegram_username in booking_states:
        del booking_states[telegram_username]
    
    text = f"""
👋 Привет, @{telegram_username}!

📊 *Бот для отслеживания вкладов участников клуба*
⏰ *Система бронирования времени для вкладов*

Выберите действие:
"""
    
    keyboard = admin_keyboard()
    
    if update.message:
        await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
    elif update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

# ========== СИСТЕМА БРОНИРОВАНИЯ - ФУНКЦИИ ==========

async def show_booking_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if telegram_username in booking_states:
        del booking_states[telegram_username]
    
    text = f"""
⏰ *СИСТЕМА БРОНИРОВАНИЯ ВРЕМЕНИ*

👤 Пользователь: @{telegram_username}

*Правила бронирования:*
1. ❌ Брони на субботу и воскресенье не принимаются
2. ⏱️ Максимум 2 часов подряд (4 слота по 30 минут)
3. 🕒 Слоты должны быть непрерывными
4. 📊 Лимит 18 часов в сутки на пользователя

Выберите действие:
"""
    
    keyboard = BookingKeyboards.get_booking_menu_keyboard()
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def create_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    booking_states[telegram_username] = {
        'step': 'selecting_date',
        'selected_date': None,
        'selected_window': None,
        'duration': 30
    }
    
    text = f"""
📅 *ВЫБОР ДАТЫ ДЛЯ БРОНИРОВАНИЯ*

👤 Пользователь: @{telegram_username}

*Инструкция:*
1. 📅 Выберите дату из календаря
2. ⏱️ Выберите продолжительность
3. 🕒 Выберите готовый промежуток времени
4. ✅ Подтвердите бронь

*Примечание:* Суббота и воскресенье недоступны для бронирования
"""
    
    keyboard = BookingKeyboards.get_calendar_keyboard()
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def handle_calendar_navigation(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    _, _, year_str, month_str = action.split('_')
    year = int(year_str)
    month = int(month_str)
    
    if "prev" in action:
        month -= 1
        if month < 1:
            month = 12
            year -= 1
    elif "next" in action:
        month += 1
        if month > 12:
            month = 1
            year += 1
    
    text = f"""
📅 *ВЫБОР ДАТЫ ДЛЯ БРОНИРОВАНИЯ*

👤 Пользователь: @{telegram_username}

Выберите дату для бронирования:
"""
    
    keyboard = BookingKeyboards.get_calendar_keyboard(year, month)
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def handle_date_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, date_str: str):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if booking_system.is_weekend(date_str):
        await query.answer("❌ Брони на выходные не принимаются", show_alert=True)
        return
    
    # Сохраняем дату и переходим к выбору продолжительности
    booking_states[telegram_username]['selected_date'] = date_str
    booking_states[telegram_username]['step'] = 'selecting_duration'
    
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months_ru = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    
    formatted_date = f"{date_obj.day} {months_ru[date_obj.month-1]} {date_obj.year} ({days_ru[date_obj.weekday()]})"
    
    text = f"""
⏱️ *ВЫБОР ПРОДОЛЖИТЕЛЬНОСТИ*

📅 Дата: *{formatted_date}*
👤 Пользователь: @{telegram_username}

Выберите продолжительность бронирования:
• 30 минут (1 слот)
• 1 час (2 слота)
• 1.5 часа (3 слота)
• 2 часа (4 слота)

*Максимальная продолжительность - 2 часа*
"""
    
    keyboard = BookingKeyboards.get_duration_selection_keyboard(date_str)
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def handle_duration_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if telegram_username not in booking_states:
        await query.answer("❌ Сессия истекла", show_alert=True)
        await show_booking_menu(update, context)
        return
    
    # Парсим данные: set_duration_60_2024-01-01
    parts = data.split('_')
    duration = int(parts[2])
    date_str = '_'.join(parts[3:])  # На случай, если в дате есть дефисы
    
    # Обновляем продолжительность
    booking_states[telegram_username]['duration'] = duration
    booking_states[telegram_username]['step'] = 'selecting_time'
    
    # Получаем доступные окна
    windows = booking_system.get_available_time_windows(date_str, duration)
    
    if not windows:
        await query.answer(f"❌ Нет доступных окон на {duration} минут", show_alert=True)
        # Возвращаем к выбору продолжительности
        booking_states[telegram_username]['step'] = 'selecting_duration'
        keyboard = BookingKeyboards.get_duration_selection_keyboard(date_str)
        await query.edit_message_text(query.message.text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
        return
    
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months_ru = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    
    formatted_date = f"{date_obj.day} {months_ru[date_obj.month-1]} {date_obj.year} ({days_ru[date_obj.weekday()]})"
    duration_text = {
        30: "30 минут",
        60: "1 час", 
        90: "1.5 часа",
        120: "2 часа"
    }.get(duration, f"{duration} минут")
    
    text = f"""
🕒 *ВЫБОР ПРОМЕЖУТКА ВРЕМЕНИ*

📅 Дата: *{formatted_date}*
⏱️ Продолжительность: *{duration_text}*
👤 Пользователь: @{telegram_username}

*Доступные промежутки времени:*
(нажмите на кнопку, чтобы выбрать)
"""
    
    keyboard = BookingKeyboards.get_time_windows_keyboard(date_str, booking_system, duration)
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def handle_window_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, start_time: str, end_time: str):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if telegram_username not in booking_states:
        await query.answer("❌ Сессия истекла", show_alert=True)
        await show_booking_menu(update, context)
        return
    
    state = booking_states[telegram_username]
    date_str = state['selected_date']
    duration = state['duration']
    
    # Генерируем слоты на основе выбранного окна
    start_dt = datetime.strptime(start_time, "%H:%M")
    slots = []
    
    for i in range(duration // 30):
        slot_time = start_dt + timedelta(minutes=30 * i)
        slots.append(slot_time.strftime("%H:%M"))
    
    # Сохраняем выбранное окно
    booking_states[telegram_username]['selected_window'] = {
        'start': start_time,
        'end': end_time,
        'slots': slots,
        'duration': duration,
        'date': date_str
    }
    
    # Показываем подтверждение
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months_ru = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    
    formatted_date = f"{date_obj.day} {months_ru[date_obj.month-1]} {date_obj.year} ({days_ru[date_obj.weekday()]})"
    duration_text = {
        30: "30 минут",
        60: "1 час", 
        90: "1.5 часа",
        120: "2 часа"
    }.get(duration, f"{duration} минут")
    
    text = f"""
✅ *ПОДТВЕРЖДЕНИЕ БРОНИРОВАНИЯ*

👤 Пользователь: @{telegram_username}
📅 Дата: *{formatted_date}*
⏰ Время: *{start_time} - {end_time}*
⏱️ Продолжительность: *{duration_text}*
🔢 Количество слотов: *{len(slots)}*
🔢 Слоты: {', '.join(slots)}

Вы уверены, что хотите создать эту бронь?
"""
    
    keyboard = BookingKeyboards.get_booking_confirmation_keyboard(booking_states[telegram_username]['selected_window'])
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def final_confirm_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if telegram_username not in booking_states:
        await query.answer("❌ Сессия истекла", show_alert=True)
        await show_booking_menu(update, context)
        return
    
    state = booking_states[telegram_username]
    window_data = state['selected_window']
    
    if not window_data:
        await query.answer("❌ Окно не выбрано", show_alert=True)
        return
    
    # Проверяем валидность
    valid, message = booking_system.is_valid_booking(
        telegram_username, 
        window_data['date'], 
        window_data['slots']
    )
    
    if not valid:
        await query.answer(f"❌ {message}", show_alert=True)
        return
    
    # Создаем бронь
    success, result_message = booking_system.add_booking(
        telegram_username, 
        window_data['date'], 
        window_data['slots']
    )
    
    # Очищаем состояние
    del booking_states[telegram_username]
    
    if success:
        # Форматируем подтверждение
        text = f"""
✅ *БРОНЬ ПОДТВЕРЖДЕНА*

📅 Дата: {window_data['date']}
⏰ Время: {window_data['start']} - {window_data['end']}
🕒 Продолжительность: {len(window_data['slots']) * 0.5} часов
🔢 Слоты: {', '.join(window_data['slots'])}

💡 *Не забудьте сделать вклад в указанное время!*
"""
        keyboard = BookingKeyboards.get_booking_menu_keyboard()
        await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)
    else:
        await query.answer(f"❌ Ошибка: {result_message}", show_alert=True)

async def change_duration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    if telegram_username not in booking_states:
        await query.answer("❌ Сессия истекла", show_alert=True)
        await show_booking_menu(update, context)
        return
    
    state = booking_states[telegram_username]
    date_str = state['selected_date']
    
    # Возвращаем к выбору продолжительности
    booking_states[telegram_username]['step'] = 'selecting_duration'
    
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months_ru = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    
    formatted_date = f"{date_obj.day} {months_ru[date_obj.month-1]} {date_obj.year} ({days_ru[date_obj.weekday()]})"
    
    text = f"""
⏱️ *ВЫБОР ПРОДОЛЖИТЕЛЬНОСТИ*

📅 Дата: *{formatted_date}*
👤 Пользователь: @{telegram_username}

Выберите продолжительность бронирования:
• 30 минут (1 слот)
• 1 час (2 слота)
• 1.5 часа (3 слота)
• 2 часа (4 слота)

*Максимальная продолжительность - 2 часа*
"""
    
    keyboard = BookingKeyboards.get_duration_selection_keyboard(date_str)
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

# ========== ДОПОЛНИТЕЛЬНЫЕ ФУНКЦИИ ==========

async def show_my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    user_bookings = booking_system.get_user_bookings(telegram_username)
    
    if not user_bookings:
        text = f"""
📋 *ВАШИ БРОНИ*

👤 Пользователь: @{telegram_username}

🚫 У вас пока нет броней
"""
        keyboard = BookingKeyboards.get_booking_menu_keyboard()
    else:
        text = f"""
📋 *ВАШИ БРОНИ*

👤 Пользователь: @{telegram_username}
📊 Всего броней: *{len(user_bookings)}*

"""
        for i, booking in enumerate(user_bookings, 1):
            start_time = booking['time_slots'][0]
            end_slot = booking['time_slots'][-1]
            hours, minutes = map(int, end_slot.split(':'))
            end_time = f"{(hours * 60 + minutes + 30) // 60:02d}:{(hours * 60 + minutes + 30) % 60:02d}"
            
            text += f"{i}. 📅 *{booking['date']}*\n"
            text += f"   ⏰ {start_time} - {end_time} ({booking['total_hours']} ч.)\n"
            text += f"   📝 ID: `{booking['id']}`\n\n"
        
        text += "Для отмены брони используйте команду /cancel_booking"
        
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Назад", callback_data="booking")]
        ])
    
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=keyboard)

async def handle_cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    user_bookings = booking_system.get_user_bookings(telegram_username)
    
    if not user_bookings:
        text = "🚫 У вас нет броней для отмены"
        keyboard = BookingKeyboards.get_booking_menu_keyboard()
        await query.edit_message_text(text, reply_markup=keyboard)
        return
    
    keyboard = []
    for booking in user_bookings:
        start_time = booking['time_slots'][0]
        btn_text = f"❌ {booking['date']} {start_time}"
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"cancel_specific_{booking['id']}")])
    
    keyboard.append([InlineKeyboardButton("⬅️ Назад", callback_data="booking")])
    
    text = "❌ *ОТМЕНА БРОНИ*\n\nВыберите бронь для отмены:"
    
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def cancel_specific_booking(update: Update, context: ContextTypes.DEFAULT_TYPE, booking_id: str):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    telegram_username = user.username or user.first_name
    
    success, message = booking_system.cancel_booking(booking_id, telegram_username)
    
    if success:
        await query.answer("✅ Бронь отменена", show_alert=True)
        await show_booking_menu(update, context)
    else:
        await query.answer(message, show_alert=True)

# ========== ОБРАБОТЧИКИ КНОПОК ==========

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    # Основные команды
    if data == "booking":
        await show_booking_menu(update, context)
    
    elif data == "create_booking":
        await create_booking(update, context)
    
    elif data == "my_bookings":
        await show_my_bookings(update, context)
    
    elif data == "back_to_main":
        await start(update, context)
    
    elif data == "back_to_booking_menu":
        await show_booking_menu(update, context)
    
    # Навигация по календарю
    elif data.startswith("calendar_prev_") or data.startswith("calendar_next_"):
        await handle_calendar_navigation(update, context, data)
    
    # Выбор даты
    elif data.startswith("select_date_"):
        date_str = data.replace("select_date_", "")
        await handle_date_selection(update, context, date_str)
    
    # Выбор продолжительности
    elif data.startswith("set_duration_"):
        await handle_duration_selection(update, context, data)
    
    # Выбор временного окна
    elif data.startswith("select_window_"):
        # Формат: select_window_10:00_10:30
        parts = data.replace("select_window_", "").split("_")
        if len(parts) >= 2:
            start_time = parts[0]
            end_time = parts[1]
            await handle_window_selection(update, context, start_time, end_time)
    
    # Изменение продолжительности
    elif data == "change_duration":
        await change_duration(update, context)
    
    # Подтверждение брони
    elif data == "final_confirm_booking":
        await final_confirm_booking(update, context)
    
    # Отмена брони
    elif data.startswith("cancel_specific_"):
        booking_id = data.replace("cancel_specific_", "")
        await cancel_specific_booking(update, context, booking_id)
    
    # Отмена
    elif data == "cancel":
        user = query.from_user
        telegram_username = user.username or user.first_name
        
        if telegram_username in booking_states:
            del booking_states[telegram_username]
        
        await start(update, context)
    
    # Пустое действие
    elif data == "noop":
        pass
    
    # Другие команды (заглушки)
    elif data in ["day_data", "week_data", "month_data", "members_list", "date_queue", "cancel_booking"]:
        await query.edit_message_text(f"📊 Функция '{data}' в разработке...", reply_markup=admin_keyboard())

# ========== КОМАНДЫ ==========

async def booking_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_booking_menu(update, context)

async def mybookings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()
    await show_my_bookings(update, context)

async def cancel_booking_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()
    await handle_cancel_booking(update, context)

# ========== ЗАПУСК БОТА ==========

def main():
    print("=" * 50)
    print("🤖 Бот запускается...")
    print("⏰ Система бронирования времени для вкладов")
    print("=" * 50)
    
    if not TOKEN:
        print("❌ Ошибка: TELEGRAM_TOKEN не найден в .env файле")
        print("Создайте файл .env с содержанием:")
        print("TELEGRAM_TOKEN=ваш_токен_бота")
        return
    
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("booking", booking_command))
    app.add_handler(CommandHandler("mybookings", mybookings_command))
    app.add_handler(CommandHandler("cancel_booking", cancel_booking_command))
    
    app.add_handler(CallbackQueryHandler(button_handler))
    
    print("✅ Бот успешно запущен")
    print("📱 Доступные команды:")
    print("   /start - главное меню")
    print("   /booking - система бронирования")
    print("   /mybookings - мои брони")
    print("   /cancel_booking - отмена брони")
    print("=" * 50)
    print("⏰ Особенности системы бронирования:")
    print("   - 📅 Выбор даты из календаря")
    print("   - ⏱️ Выбор продолжительности кнопками")
    print("   - 🕒 Выбор готовых промежутков времени")
    print("   - ✅ Подтверждение брони")
    print("   - 🚫 Нет ручного ввода времени!")
    print("=" * 50)
    
    app.run_polling()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️ Бот остановлен")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()