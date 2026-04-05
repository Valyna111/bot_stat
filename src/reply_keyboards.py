# reply_keyboards.py
from telegram import ReplyKeyboardMarkup, KeyboardButton

class ReplyKeyboards:
    """Постоянные кнопки в интерфейсе Telegram"""
    
    @staticmethod
    def main_menu(is_registered: bool = False):
        """Главное меню с постоянными кнопками"""
        
        if is_registered:
            # Кнопки для зарегистрированных пользователей
            keyboard = [
                [KeyboardButton("📊 Вклады за сутки"), KeyboardButton("📅 Вклады за неделю")],
                [KeyboardButton("📆 Вклады за месяц"), KeyboardButton("👥 Список участников")],
                [KeyboardButton("📊📅📆 Вся статистика"), KeyboardButton("⏰ Бронирование")],
                [KeyboardButton("❓ Помощь"), KeyboardButton("⚙️ Настройки")]
            ]
        else:
            # Кнопки для незарегистрированных пользователей
            keyboard = [
                [KeyboardButton("📝 Зарегистрироваться")],
                [KeyboardButton("📊 Вклады за сутки"), KeyboardButton("📅 Вклады за неделю")],
                [KeyboardButton("📆 Вклады за месяц"), KeyboardButton("👥 Список участников")],
                [KeyboardButton("⏰ Бронирование"), KeyboardButton("❓ Помощь")]
            ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,        # Автоматически подгонять размер
            one_time_keyboard=False,     # Не скрывать после нажатия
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
    def calendar_navigation():
        """Навигация для календаря"""
        keyboard = [
            [KeyboardButton("◀️ Предыдущий месяц"), KeyboardButton("📅 Сегодня"), KeyboardButton("Следующий месяц ▶️")],
            [KeyboardButton("🔙 Назад к бронированию")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False
        )
    
    @staticmethod
    def duration_menu():
        """Выбор продолжительности"""
        keyboard = [
            [KeyboardButton("⏱️ 30 минут"), KeyboardButton("⏱️ 1 час")],
            [KeyboardButton("⏱️ 1.5 часа"), KeyboardButton("⏱️ 2 часа")],
            [KeyboardButton("🔙 Назад")]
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
            [KeyboardButton("🔙 Назад")]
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
            one_time_keyboard=True  # Скрывается после нажатия
        )
    
    @staticmethod
    def yes_no_menu():
        """Меню Да/Нет"""
        keyboard = [
            [KeyboardButton("✅ Да"), KeyboardButton("❌ Нет")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=True
        )
    
    @staticmethod
    def admin_menu():
        """Меню администратора"""
        keyboard = [
            [KeyboardButton("➕ Добавить чат"), KeyboardButton("➖ Удалить чат")],
            [KeyboardButton("📋 Список чатов"), KeyboardButton("📊 Тест рассылки")],
            [KeyboardButton("🔙 На главную")]
        ]
        
        return ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=False
        )


class ReplyKeyboardsText:
    """Тексты кнопок для сравнения в обработчике"""
    
    # Главное меню
    REGISTER = "📝 Зарегистрироваться"
    DAY_DATA = "📊 Вклады за сутки"
    WEEK_DATA = "📅 Вклады за неделю"
    MONTH_DATA = "📆 Вклады за месяц"
    MEMBERS = "👥 Список участников"
    ALL_STATS = "📊📅📆 Вся статистика"
    BOOKING = "⏰ Бронирование"
    HELP = "❓ Помощь"
    SETTINGS = "⚙️ Настройки"
    
    # Меню бронирования
    CREATE_BOOKING = "➕ Создать бронь"
    MY_BOOKINGS = "📋 Мои брони"
    QUEUE = "📅 Очередь на дату"
    CANCEL_BOOKING = "❌ Отменить бронь"
    
    # Навигация
    BACK_MAIN = "🔙 На главную"
    BACK_BOOKING = "🔙 Назад к бронированию"
    BACK = "🔙 Назад"
    CANCEL = "❌ Отмена"
    
    # Длительность
    DUR_30 = "⏱️ 30 минут"
    DUR_60 = "⏱️ 1 час"
    DUR_90 = "⏱️ 1.5 часа"
    DUR_120 = "⏱️ 2 часа"
    
    # Очередь
    TODAY = "📅 Сегодня"
    TOMORROW = "📅 Завтра"
    DAY_AFTER = "📅 Послезавтра"
    
    # Да/Нет
    YES = "✅ Да"
    NO = "❌ Нет"
    
    # Календарь
    PREV_MONTH = "◀️ Предыдущий месяц"
    TODAY_CAL = "📅 Сегодня"
    NEXT_MONTH = "Следующий месяц ▶️"
    
    # Админ
    ADD_CHAT = "➕ Добавить чат"
    REMOVE_CHAT = "➖ Удалить чат"
    LIST_CHATS = "📋 Список чатов"
    TEST_WEEKLY = "📊 Тест рассылки"