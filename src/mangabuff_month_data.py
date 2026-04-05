"""
mangabuff_month_data.py - Получение данных за месяц с mangabuff.ru
Сравнение с полным списком участников для выявления нулевых вкладов
"""

import time
import json
import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

def get_full_month_data(driver, compare_with_members=True):
    """
    Получает данные за месяц со страницы буста клуба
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
        print("🚀 Начинаю получение данных за месяц...")
        
        # 1. Переходим на страницу буста
        boost_url = "https://mangabuff.ru/clubs/sumerechnyi-rassvet/boost"
        print(f"📍 Перехожу на: {boost_url}")
        driver.get(boost_url)
        time.sleep(3)
        
        # 2. Ищем кнопку "Месяц"
        print("🔍 Ищу кнопку 'Месяц'...")
        
        month_button = None
        selectors = [
            'button.tabs__item[data-page="month"]',
            '//button[contains(text(), "Месяц")]',
            '//button[contains(@class, "tabs__item") and contains(text(), "Месяц")]'
        ]
        
        for selector in selectors:
            try:
                if selector.startswith('//'):
                    month_button = driver.find_element(By.XPATH, selector)
                else:
                    month_button = driver.find_element(By.CSS_SELECTOR, selector)
                
                if month_button.is_displayed():
                    print(f"✅ Нашел кнопку по селектору: {selector}")
                    break
            except:
                continue
        
        if not month_button:
            print("❌ Не нашел кнопку 'Месяц'")
            return None
        
        # 3. Кликаем на кнопку "Месяц"
        print("🖱️  Кликаю на кнопку 'Месяц'...")
        month_button.click()
        time.sleep(2)
        
        # 4. Получаем активную вкладку с данными за месяц
        print("📊 Получаю активную вкладку...")
        
        active_tab = None
        try:
            active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active[data-page="month"]')
            print("✅ Нашел активную вкладку 'month'")
        except NoSuchElementException:
            try:
                active_tab = driver.find_element(By.CSS_SELECTOR, 'div.tabs__page--active')
                print("⚠️  Нашел активную вкладку (но не month)")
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
                        low_contribution = contribution_num < 40  # Меньше 40 вкладов за месяц
                    except:
                        contribution_num = 0
                        low_contribution = False
                    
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
                        'low_contribution': low_contribution,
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
                        
                        # Создаем множество имен участников с вкладами за месяц
                        month_names = {user['name'] for user in top_users}
                        
                        # Находим участников, которых нет в списке за месяц (нулевые вклады)
                        for member in all_members:
                            if member['name'] not in month_names:
                                # Очищаем статус от эмодзи
                                status_clean = member.get('status', '')
                                for emoji in ["👑", "💵", "⚖️", "💼", "🥀", "📎", "🩸"]:
                                    status_clean = status_clean.replace(emoji, "")
                                status_clean = status_clean.strip()
                                
                                zero_contributors.append({
                                    'name': member['name'],
                                    'status': member.get('status', ''),
                                    'status_clean': status_clean if status_clean else 'Участник',
                                    'total_contribution': member.get('contribution', '0'),
                                    'user_id': member.get('user_id'),
                                    'profile_url': member.get('profile_url')
                                })
                        
                        print(f"✅ Найдено {len(zero_contributors)} участников с нулевыми вкладами за месяц")
                else:
                    print("⚠️  Файл members.json не найден. Сначала получите полный список участников.")
                    
            except Exception as e:
                print(f"⚠️  Ошибка при загрузке members.json: {e}")
        
        # 7. Форматируем текст для вывода - ПОЛНЫЙ СПИСОК
        print("📝 Форматируем полный список...")
        
        formatted_lines = []
        
        # Добавляем статистику
        formatted_lines.append(f"📊 *ВКЛАДЫ ЗА МЕСЯЦ*")
        formatted_lines.append(f"⏰ *Обновлено:* {time.strftime('%Y-%m-%d %H:%M:%S')}")
        formatted_lines.append("")
        formatted_lines.append(f"📈 *СТАТИСТИКА:*")
        formatted_lines.append(f"👥 Всего участников: {len(all_members) if all_members else 'N/A'}")
        formatted_lines.append(f"✅ С вкладами: {len(top_users)}")
        formatted_lines.append(f"❌ Без вкладов: {len(zero_contributors)}")
        formatted_lines.append(f"⚠️ С низким вкладом (<40): {len([u for u in top_users if u['low_contribution']])}")
        formatted_lines.append("")
        
        # Добавляем ВСЕХ участников с вкладами
        if top_users:
            formatted_lines.append(f"🏆 *ВСЕ УЧАСТНИКИ С ВКЛАДАМИ ({len(top_users)}):*")
            for user in top_users:
                # Добавляем ❌ если вкладов меньше 40
                marker = " ❌" if user['low_contribution'] else ""
                line = f"{user['position']}. {user['name']} - {user['contribution']}{marker}"
                formatted_lines.append(line)
            formatted_lines.append("")
        
        # Добавляем ВСЕХ участников с нулевыми вкладами
        if zero_contributors:
            formatted_lines.append(f"📉 *ВСЕ УЧАСТНИКИ БЕЗ ВКЛАДОВ ({len(zero_contributors)}):*")
            
            # Группируем по статусам
            status_order = [
                ("👑   Крестный Отец", "👑 Крестный Отец"),
                ("💵 Казначей", "💵 Казначей"),
                ("⚖️ Советник", "⚖️ Советник"),
                ("💼 Авторитет", "💼 Авторитет"),
                ("🥀 Член Семьи", "🥀 Член Семьи"),
                ("🥀  Член Семьи", "🥀  Член Семьи"),
                ("📎  Исполнитель", "📎  Исполнитель"),
                ("📎 Исполнитель", "📎 Исполнитель"),
                ("🩸 Заместитель", "🩸 Заместитель"),
                ("Рап святого отца", "Рап святого отца"),
                ("Посвященный", "Посвященный"),
                ("Соучастник", "Соучастник"),
                ("Участник", "Участник")
            ]
            
            # Сортируем участников по статусу
            sorted_zero_contributors = []
            for status_with_emoji, status_name in status_order:
                for member in zero_contributors:
                    if status_with_emoji in member['status']:
                        sorted_zero_contributors.append({
                            'name': member['name'],
                            'status_display': status_name,
                            'status_clean': member['status_clean']
                        })
            
            # Добавляем остальных
            for member in zero_contributors:
                found = False
                for status_with_emoji, _ in status_order:
                    if status_with_emoji in member['status']:
                        found = True
                        break
                if not found and member['status_clean']:
                    sorted_zero_contributors.append({
                        'name': member['name'],
                        'status_display': f"📌 {member['status_clean']}",
                        'status_clean': member['status_clean']
                    })
            
            # Выводим всех
            for i, member in enumerate(sorted_zero_contributors, 1):
                line = f"{i}. {member['name']} ({member['status_display']})"
                formatted_lines.append(line)
            
            formatted_lines.append("")
        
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
            'total_members': len(all_members),
            'active_users': len(top_users),
            'zero_users': len(zero_contributors),
            'low_contributors_count': len(low_contributors),
            'low_contributors': low_contributors,
            'success': True
        }
        
        print(f"✅ Данные за месяц получены успешно!")
        print(f"   Время: {result['timestamp']}")
        print(f"   Участников с вкладами: {result['active_users']}")
        print(f"   Участников без вкладов: {result['zero_users']}")
        print(f"   Всего участников: {result['total_members']}")
        print(f"   С низким вкладом (<40): {result['low_contributors_count']}")
        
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

def get_simple_month_data(driver):
    """
    Упрощенная версия - только отформатированный текст для бота
    Сравнивает с полным списком участников
    """
    try:
        data = get_full_month_data(driver, compare_with_members=True)
        if not data:
            return "❌ Не удалось получить данные"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        # Форматируем для вывода в Telegram
        output = data['formatted_text']
        
        # Добавляем примечание
        output += "\n\n📝 *Примечание:*"
        output += "\n❌ - менее 40 вкладов за месяц"
        
        # Добавляем предупреждение, если много участников без вкладов
        if data['zero_users'] > 0 and data['active_users'] > 0:
            zero_percentage = (data['zero_users'] / (data['active_users'] + data['zero_users'])) * 100
            if zero_percentage > 70:
                output += f"\n\n🚨 *КРИТИЧЕСКАЯ СИТУАЦИЯ:* {zero_percentage:.1f}% участников без вкладов за месяц!"
            elif zero_percentage > 50:
                output += f"\n\n⚠️ *СЕРЬЕЗНАЯ ПРОБЛЕМА:* {zero_percentage:.1f}% участников без вкладов за месяц"
            elif zero_percentage > 30:
                output += f"\n\n📊 *НИЗКАЯ АКТИВНОСТЬ:* {zero_percentage:.1f}% участников без вкладов за месяц"
        
        # Если много участников с низкими вкладами
        low_percentage = (data['low_contributors_count'] / max(data['active_users'], 1)) * 100
        if low_percentage > 50:
            output += f"\n\n⚠️ *НИЗКАЯ ЭФФЕКТИВНОСТЬ:* {low_percentage:.1f}% активных участников имеют менее 40 вкладов"
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def get_month_data_only_active(driver):
    """
    Получает только активных участников (без сравнения с полным списком)
    """
    try:
        data = get_full_month_data(driver, compare_with_members=False)
        if not data:
            return "❌ Не удалось получить данные"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        # Формируем упрощенный вывод
        output = f"""
📊 *ВКЛАДЫ ЗА МЕСЯЦ*
⏰ *Обновлено:* {data['timestamp']}
👥 *Участников с вкладами:* {data['active_users']}
⚠️ *С низким вкладом (<40):* {data['low_contributors_count']}

🏆 *ВСЕ УЧАСТНИКИ С ВКЛАДАМИ:*
"""
        
        # Добавляем ВСЕХ участников с вкладами
        if data['top_users']:
            for user in data['top_users']:
                marker = " ❌" if user['low_contribution'] else ""
                output += f"{user['position']}. {user['name']} - {user['contribution']}{marker}\n"
        else:
            output += "Данные не найдены\n"
        
        output += "\n📝 *Примечание:* ❌ - менее 40 вкладов за месяц"
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def get_compact_month_data(driver):
    """
    Компактная версия - только топ участников
    """
    try:
        data = get_full_month_data(driver, compare_with_members=False)
        if not data or not data.get('success', False):
            return "❌ Не удалось получить данные"
        
        compact_lines = []
        for user in data['top_users']:
            marker = " ❌" if user['low_contribution'] else ""
            line = f"{user['position']}. {user['name']} - {user['contribution']}{marker}"
            compact_lines.append(line)
        
        return "\n".join(compact_lines)
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def save_month_data_to_file(data, filename="month_data.json"):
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
    print("🧪 Тестирую получение данных за месяц с нулевыми вкладами...")
    
    from mangabuff_auth import get_mangabuff_session
    
    driver = get_mangabuff_session(headless=False)
    
    if driver:
        try:
            print("\n" + "="*50)
            print("ТЕСТ ПОЛУЧЕНИЯ ДАННЫХ ЗА МЕСЯЦ")
            print("="*50)
            
            # Получаем данные с сравнением
            data = get_full_month_data(driver, compare_with_members=True)
            
            if data and data.get('success'):
                print(f"\n✅ ДАННЫЕ ПОЛУЧЕНЫ!")
                print(f"\n📋 Сводка:")
                print(f"Время: {data['timestamp']}")
                print(f"Участников с вкладами: {data['active_users']}")
                print(f"Участников без вкладов: {data['zero_users']}")
                print(f"Всего участников: {data['total_members']}")
                print(f"С низким вкладом (<40): {data['low_contributors_count']}")
                
                # Сохраняем в файл
                save_month_data_to_file(data)
                
                # Показываем простой вывод для бота
                print(f"\n🤖 Вывод для Telegram бота (первые 1500 символов):")
                print("-"*80)
                simple_output = get_simple_month_data(driver)
                print(simple_output[:1500] + "..." if len(simple_output) > 1500 else simple_output)
                print("-"*80)
                
            else:
                print("❌ Не получил данные")
        
        finally:
            input("\nНажмите Enter для закрытия браузера...")
            driver.quit()
    else:
        print("❌ Не удалось авторизоваться")