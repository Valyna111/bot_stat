"""
mangabuff_auth.py - Модуль авторизации на mangabuff.ru
"""

import os
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv

# Загружаем настройки
load_dotenv()

class MangabuffSimpleAuth:
    """Простая авторизация на mangabuff.ru"""
    
    def __init__(self, headless=True):
        self.email = os.getenv('MANGA_BUFF_EMAIL')
        self.password = os.getenv('MANGA_BUFF_PASSWORD')
        self.headless = headless
        
    def login(self):
        """Выполняет авторизацию и возвращает driver"""
        try:
            # Настройка браузера
            options = Options()
            if self.headless:
                options.add_argument('--headless=new')
            
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--window-size=1920,1080')
            
            # Для быстродействия
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            
            # Переход на страницу входа
            driver.get("https://mangabuff.ru/login")
            time.sleep(2)  # Уменьшили время
            
            # Заполнение формы
            email_field = driver.find_element(By.CSS_SELECTOR, "input[name='email']")
            password_field = driver.find_element(By.CSS_SELECTOR, "input[name='password']")
            login_button = driver.find_element(By.CSS_SELECTOR, "button.login-button")
            
            email_field.send_keys(self.email)
            password_field.send_keys(self.password)
            login_button.click()
            
            # Ожидание (уменьшили для скорости)
            time.sleep(5)
            
            # Проверка успешности
            current_url = driver.current_url
            if "login" not in current_url:
                print(f"✅ Авторизация успешна. Текущий URL: {current_url}")
                return driver
            else:
                print(f"❌ Авторизация не удалась. Остались на: {current_url}")
                
                # Проверяем наличие ошибок
                try:
                    error_elements = driver.find_elements(By.CSS_SELECTOR, ".error, .alert-danger, .text-danger")
                    for error in error_elements:
                        if error.is_displayed():
                            print(f"   Ошибка: {error.text[:100]}")
                except:
                    pass
                
                driver.quit()
                return None
                
        except Exception as e:
            print(f"❌ Ошибка авторизации: {e}")
            import traceback
            traceback.print_exc()
            return None

# Функция для удобного использования
def get_mangabuff_session(headless=True):
    """Возвращает авторизованный driver для mangabuff.ru"""
    auth = MangabuffSimpleAuth(headless=headless)
    return auth.login()

# Тестовая функция
if __name__ == "__main__":
    print("🧪 Тестирую авторизацию...")
    driver = get_mangabuff_session(headless=False)  # Для теста видимый браузер
    
    if driver:
        print("✅ Готово! Браузер открыт.")
        # Оставляем браузер открытым для проверки
        input("Нажмите Enter для закрытия...")
        driver.quit()
    else:
        print("❌ Тест не пройден")