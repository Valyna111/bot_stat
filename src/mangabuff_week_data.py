"""
mangabuff_week_data.py - Получение данных за неделю с mangabuff.ru
Сравнение с полным списком участников для выявления нулевых вкладов
"""

import time
import json
import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# Константа для минимального количества вкладов
MIN_CONTRIBUTION_THRESHOLD = 15

def get_week_data(driver, compare_with_members=True):
    """
    Получает данные за неделю со страницы буста клуба
    Сравнивает с полным списком участников для выявления нулевых вкладов
    
    Параметры:
    - compare_with_members: если True, загружает members.json для сравнения
    
    Возвращает словарь с:
    - timestamp: время получения
    - top_users: список словарей с данными пользователей
    - zero_contributors: список участников с 0 вкладов
    - formatted_text: отформатированный текст для вывода
    - raw_html: сырой HTML для отладки
    """
    try:
        print("🚀 Начинаю получение данных за неделю...")
        
        # 1. Переходим на страницу буста
        boost_url = "https://mangabuff.ru/clubs/sumerechnyi-rassvet/boost"
        print(f"📍 Перехожу на: {boost_url}")
        driver.get(boost_url)
        time.sleep(3)
        
        # 2. Ищем кнопку "Неделя"
        print("🔍 Ищу кнопку 'Неделя'...")
        
        week_button = None
        selectors = [
            'button.tabs__item[data-page="week"]',
            '//button[contains(text(), "Неделя")]',
            '//button[contains(@class, "tabs__item") and contains(text(), "Неделя")]'
        ]
        
        for selector in selectors:
            try:
                if selector.startswith('//'):
                    week_button = driver.find_element(By.XPATH, selector)
                else:
                    week_button = driver.find_element(By.CSS_SELECTOR, selector)
                
                if week_button.is_displayed():
                    print(f"✅ Нашел кнопку по селектору: {selector}")
                    break
            except:
                continue
        
        if not week_button:
            print("❌ Не нашел кнопку 'Неделя'")
            return None
        
        # 3. Кликаем на кнопку "Неделя"
        print("🖱️  Кликаю на кнопку 'Неделя'...")
        week_button.click()
        time.sleep(2)
        
        # 4. Получаем активную вкладку с данными за неделю
        print("📊 Получаю активную вкладку...")
        
        active_tab = None
        try:
            active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active[data-page="week"]')
            print("✅ Нашел активную вкладку 'week'")
        except NoSuchElementException:
            try:
                active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active')
                print("⚠️  Нашел активную вкладку (но не week)")
            except:
                print("❌ Не нашел активную вкладку")
                return {
                    'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                    'top_users': [],
                    'zero_contributors': [],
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
                    
                    # Конвертируем вклад в число для проверки
                    try:
                        contribution_num = int(contribution)
                        # Проверяем, меньше ли вклад установленного порога
                        low_contribution = contribution_num < MIN_CONTRIBUTION_THRESHOLD
                    except:
                        contribution_num = 0
                        low_contribution = True  # Если не удалось преобразовать, считаем низким
                    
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
                        'contribution_num': contribution_num,
                        'low_contribution': low_contribution,  # Флаг для маркировки
                        'user_id': user_id,
                        'profile_url': profile_url
                    })
                    
                except Exception as e:
                    print(f"⚠️  Ошибка парсинга пользователя: {e}")
                    continue
                    
        except NoSuchElementException:
            print("❌ Не найден контейнер club-boost__top")
            top_users = []
        
        # 6. Загружаем полный список участников для сравнения
        all_members = []
        zero_contributors = []
        
        if compare_with_members:
            print("📋 Загружаю полный список участников для сравнения...")
            try:
                # Пробуем загрузить сохраненный файл members.json
                if os.path.exists('members.json'):
                    with open('members.json', 'r', encoding='utf-8') as f:
                        members_data = json.load(f)
                        all_members = members_data.get('members', [])
                        print(f"✅ Загружено {len(all_members)} участников из members.json")
                        
                        # Создаем множество имен участников с вкладами за неделю
                        week_names = {user['name'] for user in top_users}
                        
                        # Находим участников, которых нет в списке за неделю (нулевые вклады)
                        for member in all_members:
                            if member['name'] not in week_names:
                                zero_contributors.append({
                                    'name': member['name'],
                                    'status': member.get('status', ''),
                                    'total_contribution': member.get('contribution', '0'),
                                    'user_id': member.get('user_id')
                                })
                        
                        print(f"✅ Найдено {len(zero_contributors)} участников с нулевыми вкладами за неделю")
                else:
                    print("⚠️  Файл members.json не найден. Сначала получите полный список участников.")
                    
            except Exception as e:
                print(f"⚠️  Ошибка при загрузке members.json: {e}")
        
        # 7. Форматируем текст для вывода с маркировкой ❌
        print("📝 Форматируем результат...")
        
        formatted_lines = []
        
        # Добавляем участников с вкладами
        if top_users:
            formatted_lines.append(f"🏆 *УЧАСТНИКИ С ВКЛАДАМИ (норма: ≥{MIN_CONTRIBUTION_THRESHOLD}):*")
            for user in top_users:
                # Добавляем ❌ если вкладов меньше порога
                marker = f" ❌ (менее {MIN_CONTRIBUTION_THRESHOLD})" if user['low_contribution'] else " ✅"
                line = f"{user['position']}. {user['name']} - {user['contribution']}{marker}"
                formatted_lines.append(line)
        
        # Добавляем участников с нулевыми вкладами
        if zero_contributors:
            formatted_lines.append("")
            formatted_lines.append(f"📉 *УЧАСТНИКИ БЕЗ ВКЛАДОВ ({len(zero_contributors)}):*")
            
            # Сортируем по статусу (лидеры первыми)
            status_order = ["👑", "💵", "⚖️", "💼", "🥀", "📎", "🩸"]
            
            for status_emoji in status_order:
                for member in zero_contributors:
                    if status_emoji in member['status']:
                        # Убираем эмодзи из статуса для вывода
                        clean_status = member['status'].replace(status_emoji, "").strip()
                        line = f"• {member['name']} ({clean_status})"
                        formatted_lines.append(line)
            
            # Остальные участники
            for member in zero_contributors:
                if not any(emoji in member['status'] for emoji in status_order):
                    clean_status = member['status'].replace("👑", "").replace("💵", "").replace("⚖️", "").replace("💼", "").replace("🥀", "").replace("📎", "").replace("🩸", "").strip()
                    line = f"• {member['name']} ({clean_status})"
                    formatted_lines.append(line)
        
        if not formatted_lines:
            formatted_text = "Данные не найдены"
        else:
            formatted_text = "\n".join(formatted_lines)
        
        # 8. Статистика по низким вкладам
        low_contributors = [u for u in top_users if u['low_contribution']]
        
        # 9. Получаем сырой HTML для отладки
        raw_html = active_tab.get_attribute('innerHTML')
        
        # 10. Формируем результат
        result = {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'top_users': top_users,
            'zero_contributors': zero_contributors,
            'formatted_text': formatted_text,
            'raw_html': raw_html[:5000],
            'total_users': len(top_users) + len(zero_contributors),  # Всего участников
            'active_users': len(top_users),  # С вкладами
            'zero_users': len(zero_contributors),  # Без вкладов
            'low_contributors_count': len(low_contributors),  # С низким вкладом
            'low_contributors': low_contributors,  # Список пользователей с низким вкладом
            'min_contribution_threshold': MIN_CONTRIBUTION_THRESHOLD,  # Добавляем порог в результат
            'success': True
        }
        
        print(f"✅ Данные за неделю получены успешно!")
        print(f"   Время: {result['timestamp']}")
        print(f"   Участников с вкладами: {result['active_users']}")
        print(f"   Участников без вкладов: {result['zero_users']}")
        print(f"   Всего участников: {result['total_users']}")
        print(f"   С низким вкладом (<{MIN_CONTRIBUTION_THRESHOLD}): {result['low_contributors_count']}")
        
        return result
        
    except Exception as e:
        print(f"❌ Критическая ошибка при получении данных: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'top_users': [],
            'zero_contributors': [],
            'formatted_text': f"Ошибка: {str(e)}",
            'raw_html': '',
            'error': str(e),
            'success': False
        }

def get_simple_week_data(driver):
    """
    Упрощенная версия - только отформатированный текст для бота
    Сравнивает с полным списком участников
    """
    try:
        data = get_week_data(driver, compare_with_members=True)
        if not data:
            return "❌ Не удалось получить данные"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        # Форматируем для вывода в Telegram
        output = f"""
📊 *ВКЛАДЫ ЗА НЕДЕЛЮ*
⏰ *Обновлено:* {data['timestamp']}
🎯 *Норма вкладов:* ≥{MIN_CONTRIBUTION_THRESHOLD}

📈 *СТАТИСТИКА:*
👥 Всего участников: {data['total_users']}
✅ С вкладами: {data['active_users']}
❌ Без вкладов: {data['zero_users']}
⚠️ С низким вкладом (<{MIN_CONTRIBUTION_THRESHOLD}): {data['low_contributors_count']}

{data['formatted_text']}

📝 *Примечание:*
❌ - менее {MIN_CONTRIBUTION_THRESHOLD} вкладов за неделю
✅ - норма выполнена (≥{MIN_CONTRIBUTION_THRESHOLD})
"""
        
        # Добавляем предупреждение, если много участников без вкладов
        if data['zero_users'] > data['active_users'] * 0.3:  # Если больше 30% без вкладов
            output += "\n\n🚨 *ВНИМАНИЕ:* Большой процент участников без вкладов!"
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def get_week_data_only_active(driver):
    """
    Получает только активных участников (без сравнения с полным списком)
    """
    try:
        data = get_week_data(driver, compare_with_members=False)
        if not data:
            return "❌ Не удалось получить данные"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        # Форматируем для вывода в Telegram
        output = f"""
📊 *ВКЛАДЫ ЗА НЕДЕЛЮ*
⏰ *Обновлено:* {data['timestamp']}
🎯 *Норма вкладов:* ≥{MIN_CONTRIBUTION_THRESHOLD}
👥 *Участников с вкладами:* {data['active_users']}
⚠️ *С низким вкладом (<{MIN_CONTRIBUTION_THRESHOLD}):* {data['low_contributors_count']}

🏆 *ТОП УЧАСТНИКОВ:*
{data['formatted_text']}

📝 *Примечание:* ❌ - менее {MIN_CONTRIBUTION_THRESHOLD} вкладов за неделю, ✅ - норма выполнена
"""
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def save_week_data_to_file(data, filename="week_data.json"):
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
    print(f"🧪 Тестирую получение данных за неделю с нулевыми вкладами...")
    print(f"📌 Минимальный порог вкладов: {MIN_CONTRIBUTION_THRESHOLD}")
    
    from mangabuff_auth import get_mangabuff_session
    
    driver = get_mangabuff_session(headless=False)
    
    if driver:
        try:
            print("\n" + "="*50)
            print("ТЕСТ ПОЛУЧЕНИЯ ДАННЫХ ЗА НЕДЕЛЮ")
            print("="*50)
            
            # Получаем данные с сравнением
            data = get_week_data(driver, compare_with_members=True)
            
            if data and data.get('success'):
                print(f"\n✅ ДАННЫЕ ПОЛУЧЕНЫ!")
                print(f"\n📋 Сводка:")
                print(f"Время: {data['timestamp']}")
                print(f"Норма вкладов: ≥{MIN_CONTRIBUTION_THRESHOLD}")
                print(f"Участников с вкладами: {data['active_users']}")
                print(f"Участников без вкладов: {data['zero_users']}")
                print(f"Всего участников: {data['total_users']}")
                print(f"С низким вкладом (<{MIN_CONTRIBUTION_THRESHOLD}): {data['low_contributors_count']}")
                
                # Сохраняем в файл
                save_week_data_to_file(data)
                
                # Показываем участников с вкладами
                if data['top_users']:
                    print(f"\n🏆 Участники с вкладами (первые 10):")
                    print("-"*60)
                    for i, user in enumerate(data['top_users'][:10], 1):
                        if user['low_contribution']:
                            marker = f" ❌ (менее {MIN_CONTRIBUTION_THRESHOLD})"
                        else:
                            marker = " ✅"
                        print(f"{user['position']}. {user['name']} - {user['contribution']}{marker}")
                    print("-"*60)
                
                # Показываем участников с нулевыми вкладами
                if data['zero_contributors']:
                    print(f"\n📉 Участники без вкладов (первые 10):")
                    print("-"*60)
                    for i, member in enumerate(data['zero_contributors'][:10], 1):
                        status_clean = member['status'].replace("👑", "").replace("💵", "").replace("⚖️", "").replace("💼", "").replace("🥀", "").replace("📎", "").replace("🩸", "").strip()
                        print(f"{i}. {member['name']} ({status_clean})")
                    print("-"*60)
                
                # Показываем простой вывод для бота
                print(f"\n🤖 Вывод для Telegram бота (первые 800 символов):")
                print("-"*80)
                simple_output = get_simple_week_data(driver)
                print(simple_output[:800] + "..." if len(simple_output) > 800 else simple_output)
                print("-"*80)
                
            else:
                print("❌ Не получил данные")
        
        finally:
            input("\nНажмите Enter для закрытия браузера...")
            driver.quit()
    else:
        print("❌ Не удалось авторизоваться")