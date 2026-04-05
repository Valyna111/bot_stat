"""
mangabuff_data.py - Получение данных за сутки с mangabuff.ru
"""

import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import json

def get_full_day_data(driver):
    """
    Получает полные данные за сутки со страницы буста клуба
    
    Возвращает словарь с:
    - timestamp: время получения
    - top_users: список словарей с данными пользователей
    - formatted_text: отформатированный текст для вывода
    - raw_html: сырой HTML для отладки
    """
    try:
        print("🚀 Начинаю получение данных за сутки...")
        
        # 1. Переходим на страницу буста
        boost_url = "https://mangabuff.ru/clubs/sumerechnyi-rassvet/boost"
        print(f"📍 Перехожу на: {boost_url}")
        driver.get(boost_url)
        time.sleep(3)
        
        # 2. Ищем кнопку "Сутки"
        print("🔍 Ищу кнопку 'Сутки'...")
        
        day_button = None
        selectors = [
            'button.tabs__item[data-page="day"]',
            '//button[contains(text(), "Сутки")]',
            '//button[contains(@class, "tabs__item") and contains(text(), "Сутки")]'
        ]
        
        for selector in selectors:
            try:
                if selector.startswith('//'):
                    day_button = driver.find_element(By.XPATH, selector)
                else:
                    day_button = driver.find_element(By.CSS_SELECTOR, selector)
                
                if day_button.is_displayed():
                    print(f"✅ Нашел кнопку по селектору: {selector}")
                    break
            except:
                continue
        
        if not day_button:
            print("❌ Не нашел кнопку 'Сутки'")
            return None
        
        # 3. Кликаем на кнопку "Сутки"
        print("🖱️  Кликаю на кнопку 'Сутки'...")
        day_button.click()
        time.sleep(2)
        
        # 4. Получаем активную вкладку с данными за сутки
        print("📊 Получаю активную вкладку...")
        
        active_tab = None
        try:
            active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active[data-page="day"]')
            print("✅ Нашел активную вкладку 'day'")
        except NoSuchElementException:
            try:
                active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active')
                print("⚠️  Нашел активную вкладку (но не day)")
            except:
                print("❌ Не нашел активную вкладку")
                return {
                    'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                    'top_users': [],
                    'formatted_text': "Не найдена активная вкладка",
                    'raw_html': '',
                    'success': False,
                    'error': 'Не найдена активная вкладка'
                }
        
        # 5. Парсим данные из club-boost__top
        print("🎯 Парсим список участников...")
        
        top_users = []
        try:
            top_container = active_tab.find_element(By.CLASS_NAME, 'club-boost__top')
            user_items = top_container.find_elements(By.CLASS_NAME, 'club-boost__top-item')
            
            print(f"✅ Найдено {len(user_items)} пользователей")
            
            for item in user_items:
                try:
                    # Позиция
                    position_elem = item.find_element(By.CLASS_NAME, 'club-boost__top-position')
                    position = position_elem.text.strip()
                    
                    # Имя
                    name_elem = item.find_element(By.CLASS_NAME, 'club-boost__top-name')
                    name = name_elem.text.strip()
                    
                    # Вклад
                    contribution_elem = item.find_element(By.CLASS_NAME, 'club-boost__top-contribution')
                    contribution = contribution_elem.text.strip()
                    
                    # Ссылка на профиль
                    profile_url = name_elem.get_attribute('href')
                    
                    # ID пользователя из URL
                    user_id = None
                    if profile_url and '/users/' in profile_url:
                        user_id = profile_url.split('/users/')[-1].split('/')[0]
                    
                    top_users.append({
                        'position': position,
                        'name': name,
                        'contribution': contribution,
                        'user_id': user_id,
                        'profile_url': profile_url
                    })
                    
                except Exception as e:
                    print(f"⚠️  Ошибка парсинга пользователя: {e}")
                    continue
                    
        except NoSuchElementException:
            print("❌ Не найден контейнер club-boost__top")
            top_users = []
        
        # 6. Форматируем текст для вывода
        print("📝 Форматируем результат...")
        
        if top_users:
            formatted_lines = []
            for user in top_users:
                line = f"{user['position']}. {user['name']} - {user['contribution']}"
                formatted_lines.append(line)
            
            formatted_text = "\n".join(formatted_lines)
        else:
            formatted_text = "Данные не найдены"
        
        # 7. Получаем сырой HTML для отладки
        raw_html = active_tab.get_attribute('innerHTML')
        
        # 8. Формируем результат
        result = {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'top_users': top_users,
            'formatted_text': formatted_text,
            'raw_html': raw_html[:5000],
            'total_users': len(top_users),
            'success': True
        }
        
        print(f"✅ Данные за сутки получены успешно!")
        print(f"   Время: {result['timestamp']}")
        print(f"   Пользователей: {result['total_users']}")
        
        return result
        
    except Exception as e:
        print(f"❌ Критическая ошибка при получении данных: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'top_users': [],
            'formatted_text': f"Ошибка: {str(e)}",
            'raw_html': '',
            'error': str(e),
            'success': False
        }

def get_simple_day_data(driver):
    """
    Упрощенная версия - только отформатированный текст для бота
    БЕЗ статистики после топа
    """
    try:
        data = get_full_day_data(driver)
        if not data:
            return "❌ Не удалось получить данные"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        # Форматируем для вывода в Telegram - ТОЛЬКО ТОП УЧАСТНИКОВ
        output = f"""
📊 *ВКЛАДЫ ЗА СУТКИ*
⏰ *Обновлено:* {data['timestamp']}
👥 *Участников:* {data['total_users']}

🏆 *ТОП УЧАСТНИКОВ:*
{data['formatted_text']}
"""
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def get_compact_day_data(driver):
    """
    Компактная версия - только топ пользователей
    """
    try:
        data = get_full_day_data(driver)
        if not data or not data.get('success', False):
            return "❌ Не удалось получить данные"
        
        return data['formatted_text']
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def save_day_data_to_file(data, filename="day_data.json"):
    """Сохраняет данные в JSON файл"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"✅ Данные сохранены в {filename}")
        return True
    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")
        return False

# Тестовая функция
if __name__ == "__main__":
    print("🧪 Тестирую получение данных за сутки...")
    
    from mangabuff_auth import get_mangabuff_session
    
    driver = get_mangabuff_session(headless=False)
    
    if driver:
        try:
            print("\n" + "="*50)
            print("ТЕСТ ПОЛУЧЕНИЯ ДАННЫХ ЗА СУТКИ")
            print("="*50)
            
            # Получаем данные
            data = get_full_day_data(driver)
            
            if data and data.get('success'):
                print(f"\n✅ ДАННЫЕ ПОЛУЧЕНЫ!")
                print(f"\n📋 Сводка:")
                print(f"Время: {data['timestamp']}")
                print(f"Пользователей: {data['total_users']}")
                
                # Сохраняем в файл
                save_day_data_to_file(data)
                
                # Показываем форматированный список
                print(f"\n🏆 Форматированный список участников:")
                print("-"*50)
                for i, user in enumerate(data['top_users'][:15], 1):
                    print(f"{user['position']}. {user['name']} - {user['contribution']}")
                print("-"*50)
                
                # Показываем простой вывод для бота
                print(f"\n🤖 Вывод для Telegram бота:")
                print("-"*50)
                simple_output = get_simple_day_data(driver)
                print(simple_output[:500] + "..." if len(simple_output) > 500 else simple_output)
                print("-"*50)
                
            else:
                print("❌ Не получил данные")
        
        finally:
            input("\nНажмите Enter для закрытия браузера...")
            driver.quit()
    else:
        print("❌ Не удалось авторизоваться")