import json
import re
from pathlib import Path

class UserRegistration:
    """Регистрация пользователей для mangabuff.ru"""
    
    def __init__(self, data_file: str = "users.json"):
        self.data_file = Path(data_file)
        self.users = self.load_users()
    
    def load_users(self):
        """Загружает данные пользователей"""
        try:
            if self.data_file.exists():
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return {}
        except:
            return {}
    
    def save_users(self):
        """Сохраняет данные пользователей"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.users, f, ensure_ascii=False, indent=2)
            return True
        except:
            return False
    
    def extract_user_id(self, url: str):
        """Извлекает ID пользователя из ссылки mangabuff.ru"""
        url = url.strip()
        
        # Паттерны для извлечения ID
        patterns = [
            r'mangabuff\.ru/users/(\d+)',  # https://mangabuff.ru/users/392560
            r'/users/(\d+)',  # /users/392560
            r'^(\d+)$'  # Просто цифры: 392560
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                user_id = match.group(1)
                # Проверяем, что это число
                if user_id.isdigit():
                    return user_id
        
        return None
    
    def register_user(self, telegram_username: str, mangabuff_url: str):
        """Регистрирует пользователя по Telegram username"""
        # Если у пользователя нет username, используем "unknown"
        if not telegram_username:
            telegram_username = "unknown"
        
        # Извлекаем ID пользователя
        user_id = self.extract_user_id(mangabuff_url)
        
        if not user_id:
            return False, "❌ Неверная ссылка!\n\nПример: https://mangabuff.ru/users/392560\nИли просто: 392560"
        
        # Проверяем, не зарегистрирован ли уже этот username
        if telegram_username in self.users:
            return False, f"❌ @{telegram_username} уже зарегистрирован!"
        
        # Проверяем, не занят ли этот ID
        for username, data in self.users.items():
            if data.get('mangabuff_id') == user_id:
                return False, f"❌ Пользователь с ID {user_id} уже зарегистрирован как @{username}!"
        
        # Сохраняем
        self.users[telegram_username] = {
            'telegram_username': telegram_username,
            'mangabuff_id': user_id,
            'mangabuff_url': f"https://mangabuff.ru/users/{user_id}"
        }
        
        if self.save_users():
            return True, f"✅ @{telegram_username} зарегистрирован!\n\nID: {user_id}\nСсылка: https://mangabuff.ru/users/{user_id}"
        else:
            return False, "❌ Ошибка сохранения"
    
    def is_registered_by_username(self, telegram_username: str):
        """Проверяет, зарегистрирован ли пользователь по username"""
        return telegram_username in self.users
    
    def is_registered_by_id(self, mangabuff_id: str):
        """Проверяет, зарегистрирован ли ID"""
        for data in self.users.values():
            if data.get('mangabuff_id') == mangabuff_id:
                return True
        return False
    
    def get_user_data(self, telegram_username: str):
        """Получает данные пользователя"""
        return self.users.get(telegram_username)
    
    def get_all_users(self):
        """Возвращает всех пользователей"""
        return self.users

# Создаем экземпляр
registration = UserRegistration()