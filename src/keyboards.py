# keyboards.py
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from datetime import datetime, timedelta
import calendar

class MainKeyboards:
    """Главные клавиатуры"""
    
    @staticmethod
    def main_menu(is_registered: bool = False):
        """Главное меню"""
        if is_registered:
            return InlineKeyboardMarkup([
                [InlineKeyboardButton("📊 Вклады за сутки", callback_data="day_data")],
                [InlineKeyboardButton("📅 Вклады за неделю", callback_data="week_data")],
                [InlineKeyboardButton("📆 Вклады за месяц", callback_data="month_data")],
                [InlineKeyboardButton("👥 Список участников", callback_data="members_list")],
                [InlineKeyboardButton("📊📅📆 Вся статистика", callback_data="all_data")],
                [InlineKeyboardButton("⏰ Бронирование времени", callback_data="booking")]
            ])
        else:
            return InlineKeyboardMarkup([
                [InlineKeyboardButton("📝 Зарегистрироваться", callback_data="register")],
                [InlineKeyboardButton("📊 Вклады за сутки", callback_data="day_data")],
                [InlineKeyboardButton("📅 Вклады за неделю", callback_data="week_data")],
                [InlineKeyboardButton("📆 Вклады за месяц", callback_data="month_data")],
                [InlineKeyboardButton("👥 Список участников", callback_data="members_list")],
                [InlineKeyboardButton("⏰ Бронирование времени", callback_data="booking")]
            ])
    
    @staticmethod
    def cancel():
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ])

class BookingKeyboards:
    """Клавиатуры для бронирования"""
    
    @staticmethod
    def main_menu():
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ СОЗДАТЬ БРОНЬ", callback_data="booking_create")],
            [InlineKeyboardButton("📋 МОИ БРОНИ", callback_data="booking_my")],
            [InlineKeyboardButton("📅 ОЧЕРЕДЬ НА ДАТУ", callback_data="booking_queue")],
            [InlineKeyboardButton("❌ ОТМЕНИТЬ БРОНЬ", callback_data="booking_cancel")],
            [InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")]
        ])
    
    @staticmethod
    def get_calendar(year=None, month=None):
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
                InlineKeyboardButton("◀️", callback_data=f"cal_prev_{year}_{month}"),
                InlineKeyboardButton(f"📅 {months_ru[month-1]} {year}", callback_data="noop"),
                InlineKeyboardButton("▶️", callback_data=f"cal_next_{year}_{month}")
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
        today = datetime.now().date()
        
        for week in cal:
            row = []
            for day in week:
                if day == 0:
                    row.append(InlineKeyboardButton(" ", callback_data="noop"))
                else:
                    date_str = f"{year}-{month:02d}-{day:02d}"
                    date_obj = datetime(year, month, day).date()
                    
                    is_weekend = date_obj.weekday() >= 5
                    is_past = date_obj < today
                    
                    if is_weekend or is_past:
                        row.append(InlineKeyboardButton("❌", callback_data="noop"))
                    else:
                        row.append(InlineKeyboardButton(f"{day:02d}", callback_data=f"date_{date_str}"))
            
            keyboard.append(row)
        
        keyboard.append([InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def duration(date_str: str):
        return InlineKeyboardMarkup([
            [
                InlineKeyboardButton("⏱️ 30 мин", callback_data=f"dur_30_{date_str}"),
                InlineKeyboardButton("⏱️ 1 час", callback_data=f"dur_60_{date_str}")
            ],
            [
                InlineKeyboardButton("⏱️ 1.5 часа", callback_data=f"dur_90_{date_str}"),
                InlineKeyboardButton("⏱️ 2 часа", callback_data=f"dur_120_{date_str}")
            ],
            [
                InlineKeyboardButton("⬅️ Назад", callback_data="booking_create"),
                InlineKeyboardButton("❌ Отмена", callback_data="cancel")
            ]
        ])
    
    @staticmethod
    def time_windows(windows: list, date_str: str, duration: int):
        if not windows:
            return InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Нет свободных окон", callback_data="noop")],
                [InlineKeyboardButton("⬅️ Назад", callback_data="booking_create")]
            ])
        
        keyboard = []
        
        for w in windows:
            btn_text = f"🕒 {w['start']}-{w['end']}"
            callback = f"window_{w['start']}_{w['end']}"
            keyboard.append([InlineKeyboardButton(btn_text, callback_data=callback)])
        
        keyboard.append([
            InlineKeyboardButton("⬅️ Другая дата", callback_data="booking_create"),
            InlineKeyboardButton("❌ Отмена", callback_data="cancel")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def confirm_booking(window_data: dict):
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ ПОДТВЕРДИТЬ", callback_data="confirm_yes")],
            [InlineKeyboardButton("🔄 Другое время", callback_data=f"change_dur_{window_data['date']}")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ])
    
    @staticmethod
    def queue_dates():
        today = datetime.now()
        keyboard = []
        
        for i in range(3):
            date = today + timedelta(days=i)
            if date.weekday() < 5:
                date_str = date.strftime("%Y-%m-%d")
                display = date.strftime("%d.%m")
                keyboard.append([InlineKeyboardButton(f"📅 {display}", callback_data=f"queue_{date_str}")])
        
        keyboard.append([InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")])
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def cancel_list(bookings: list):
        if not bookings:
            return InlineKeyboardMarkup([
                [InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")]
            ])
        
        keyboard = []
        for b in bookings[:5]:
            start = b['time_slots'][0]
            btn_text = f"❌ {b['date']} {start}"
            keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"cancel_{b['id']}")])
        
        keyboard.append([InlineKeyboardButton("↩️ На главную", callback_data="back_to_main")])
        
        return InlineKeyboardMarkup(keyboard)

class NavigationKeyboards:
    """Навигационные клавиатуры"""
    
    @staticmethod
    def back_to(callback: str):
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Назад", callback_data=callback)]
        ])