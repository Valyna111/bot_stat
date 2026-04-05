"""
mangabuff_members.py - Получение списка всех участников клуба с mangabuff.ru
"""

import time
import json
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.action_chains import ActionChains

def get_all_members(driver):
    """
    Получает полный список всех участников клуба
    
    Возвращает словарь с:
    - timestamp: время получения
    - members: список словарей с данными участников
    - total_members: общее количество участников
    - formatted_text: отформатированный текст для вывода
    """
    try:
        print("🚀 Начинаю получение списка всех участников клуба...")
        
        # 1. Переходим на главную страницу клуба
        club_url = "https://mangabuff.ru/clubs/sumerechnyi-rassvet"
        print(f"📍 Перехожу на: {club_url}")
        driver.get(club_url)
        time.sleep(3)
        
        # 2. Прокручиваем страницу до блока участников
        print("📜 Прокручиваю страницу...")
        driver.execute_script("window.scrollTo(0, 800);")
        time.sleep(2)
        
        # 3. Ищем кнопку "Показать всех"
        print("🔍 Ищу кнопку 'Показать всех'...")
        
        show_all_button = None
        try:
            show_all_button = driver.find_element(By.CSS_SELECTOR, 'button.club__show-all-btn')
            print("✅ Нашел кнопку 'Показать всех'")
        except NoSuchElementException:
            print("⚠️  Кнопка 'Показать всех' не найдена, возможно список уже открыт")
        
        # 4. Если кнопка найдена, кликаем на нее
        if show_all_button and show_all_button.is_displayed():
            print("🖱️  Кликаю на кнопку 'Показать всех'...")
            try:
                # Используем JavaScript для клика, если обычный клик не работает
                driver.execute_script("arguments[0].click();", show_all_button)
                time.sleep(2)
                
                # Ждем загрузки всех участников
                print("⏳ Жду загрузки всех участников...")
                time.sleep(3)
                
                # Прокручиваем вниз чтобы подгрузить всех участников
                for i in range(3):
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(1)
                
            except Exception as e:
                print(f"⚠️  Ошибка при клике на кнопку: {e}")
        
        # 5. Парсим список участников
        print("🎯 Парсим список участников...")
        
        members = []
        try:
            # Ищем контейнер с участниками
            members_container = driver.find_element(By.CLASS_NAME, 'club__members')
            member_items = members_container.find_elements(By.CLASS_NAME, 'club__member')
            
            print(f"✅ Найдено {len(member_items)} участников")
            
            for index, item in enumerate(member_items, 1):
                try:
                    # Имя и ссылка на профиль
                    name_elem = item.find_element(By.CLASS_NAME, 'club__member-name')
                    name = name_elem.text.strip()
                    profile_url = name_elem.get_attribute('href')
                    
                    # Статус/роль
                    status_elem = item.find_element(By.CLASS_NAME, 'club__member-status')
                    status = status_elem.text.strip()
                    
                    # Вклад (есть не у всех)
                    contribution = "0"
                    try:
                        contribution_elem = item.find_element(By.CLASS_NAME, 'club__member-contribution')
                        contribution = contribution_elem.text.strip()
                    except:
                        pass
                    
                    # ID пользователя из URL
                    user_id = None
                    if profile_url and '/users/' in profile_url:
                        user_id = profile_url.split('/users/')[-1].split('/')[0]
                    
                    # Проверяем, есть ли корона (статус лидера)
                    has_crown = False
                    try:
                        crown_elem = item.find_element(By.CLASS_NAME, 'club__member-crown')
                        has_crown = True
                    except:
                        pass
                    
                    members.append({
                        'index': index,
                        'name': name,
                        'user_id': user_id,
                        'status': status,
                        'contribution': contribution,
                        'has_crown': has_crown,
                        'profile_url': profile_url
                    })
                    
                except Exception as e:
                    print(f"⚠️  Ошибка парсинга участника {index}: {e}")
                    continue
                    
        except NoSuchElementException:
            print("❌ Не найден контейнер club__members")
            members = []
        
        # 6. Форматируем текст для вывода
        print("📝 Форматируем результат...")
        
        if members:
            formatted_lines = []
            for member in members:
                # Добавляем эмодзи в зависимости от статуса
                status_emoji = ""
                if "👑" in member['status']:
                    status_emoji = "👑"
                elif "💵" in member['status']:
                    status_emoji = "💵"
                elif "⚖️" in member['status']:
                    status_emoji = "⚖️"
                elif "💼" in member['status']:
                    status_emoji = "💼"
                elif "🥀" in member['status']:
                    status_emoji = "🥀"
                elif "📎" in member['status']:
                    status_emoji = "📎"
                elif "🩸" in member['status']:
                    status_emoji = "🩸"
                
                # Берем только текст статуса без эмодзи
                status_text = member['status'].replace("👑", "").replace("💵", "").replace("⚖️", "").replace("💼", "").replace("🥀", "").replace("📎", "").replace("🩸", "").strip()
                
                line = f"{member['index']}. {status_emoji} {member['name']} - {status_text} (вклад: {member['contribution']})"
                formatted_lines.append(line)
            
            formatted_text = "\n".join(formatted_lines)
        else:
            formatted_text = "Участники не найдены"
        
        # 7. Группируем по статусам для статистики
        status_stats = {}
        for member in members:
            status = member['status']
            if status not in status_stats:
                status_stats[status] = 0
            status_stats[status] += 1
        
        # 8. Формируем результат
        result = {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'members': members,
            'total_members': len(members),
            'formatted_text': formatted_text,
            'status_stats': status_stats,
            'success': True
        }
        
        print(f"✅ Список участников получен успешно!")
        print(f"   Время: {result['timestamp']}")
        print(f"   Участников: {result['total_members']}")
        print(f"   Статистика по статусам:")
        for status, count in status_stats.items():
            print(f"     {status}: {count}")
        
        return result
        
    except Exception as e:
        print(f"❌ Критическая ошибка при получении списка участников: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
            'members': [],
            'total_members': 0,
            'formatted_text': f"Ошибка: {str(e)}",
            'status_stats': {},
            'error': str(e),
            'success': False
        }

def get_compact_members_text(data):
    """
    Создает компактный текст списка участников для Telegram
    """
    if not data or not data.get('success', False):
        return "❌ Не удалось получить список участников"
    
    # Группируем участников по статусам
    members_by_status = {}
    for member in data['members']:
        status = member['status']
        if status not in members_by_status:
            members_by_status[status] = []
        members_by_status[status].append(member)
    
    # Формируем вывод
    output_lines = []
    
    # Статистика
    output_lines.append(f"👥 *СПИСОК УЧАСТНИКОВ КЛУБА*")
    output_lines.append(f"⏰ *Обновлено:* {data['timestamp']}")
    output_lines.append(f"📊 *Всего участников:* {data['total_members']}")
    output_lines.append("")
    
    # Проходим по статусам в порядке важности
    status_order = [
        "👑   Крестный Отец",
        "💵 Казначей", 
        "⚖️ Советник",
        "💼 Авторитет",
        "🥀 Член Семьи",
        "🥀  Член Семьи",
        "📎  Исполнитель",
        "📎 Исполнитель",
        "🩸 Заместитель",
        "Рап святого отца",
        "Посвященный",
        "Соучастник",
        "Участник"
    ]
    
    for status in status_order:
        if status in members_by_status and members_by_status[status]:
            members = members_by_status[status]
            output_lines.append(f"*{status} ({len(members)}):*")
            
            for member in members:
                # Компактный формат: только имя и вклад
                line = f"  • {member['name']} ({member['contribution']})"
                output_lines.append(line)
            
            output_lines.append("")  # Пустая строка между группами
    
    # Добавляем оставшиеся статусы, которых нет в порядке
    for status, members in members_by_status.items():
        if status not in status_order and members:
            output_lines.append(f"*{status} ({len(members)}):*")
            
            for member in members:
                line = f"  • {member['name']} ({member['contribution']})"
                output_lines.append(line)
            
            output_lines.append("")
    
    return "\n".join(output_lines)

def get_numbered_members_list(data):
    """
    Простой нумерованный список всех участников (самый компактный)
    """
    if not data or not data.get('success', False):
        return "❌ Не удалось получить список участников"
    
    output_lines = []
    
    output_lines.append(f"👥 *СПИСОК ВСЕХ УЧАСТНИКОВ ({data['total_members']})*")
    output_lines.append(f"⏰ {data['timestamp']}")
    output_lines.append("")
    
    for member in data['members']:
        # Упрощенный формат: номер и имя
        status_emoji = ""
        if "👑" in member['status']:
            status_emoji = "👑"
        elif "💵" in member['status']:
            status_emoji = "💵"
        elif "⚖️" in member['status']:
            status_emoji = "⚖️"
        elif "💼" in member['status']:
            status_emoji = "💼"
        
        line = f"{member['index']}. {status_emoji} {member['name']}"
        output_lines.append(line)
    
    return "\n".join(output_lines)

def get_simple_members_list(driver, format_type="numbered"):
    """
    Упрощенная версия - только отформатированный текст для бота
    Параметры:
    - format_type: "numbered" - нумерованный список
                   "compact" - группированный по статусам
    """
    try:
        data = get_all_members(driver)
        if not data:
            return "❌ Не удалось получить список участников"
        
        if not data.get('success', False):
            return f"❌ Ошибка: {data.get('error', 'Неизвестная ошибка')}"
        
        if format_type == "numbered":
            output = get_numbered_members_list(data)
        elif format_type == "compact":
            output = get_compact_members_text(data)
        else:
            output = get_numbered_members_list(data)  # По умолчанию нумерованный
        
        return output
        
    except Exception as e:
        return f"❌ Ошибка: {str(e)}"

def save_members_to_file(data, filename="members.json"):
    """Сохраняет данные участников в JSON файл"""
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
    print("🧪 Тестирую получение списка участников...")
    
    from mangabuff_auth import get_mangabuff_session
    
    driver = get_mangabuff_session(headless=False)
    
    if driver:
        try:
            print("\n" + "="*50)
            print("ТЕСТ ПОЛУЧЕНИЯ СПИСКА УЧАСТНИКОВ")
            print("="*50)
            
            # Получаем данные
            data = get_all_members(driver)
            
            if data and data.get('success'):
                print(f"\n✅ ДАННЫЕ ПОЛУЧЕНЫ!")
                print(f"\n📋 Сводка:")
                print(f"Время: {data['timestamp']}")
                print(f"Участников: {data['total_members']}")
                
                # Сохраняем в файл
                save_members_to_file(data)
                
                # Тестируем разные форматы
                print(f"\n📝 Нумерованный список (первые 10):")
                print("-"*60)
                numbered = get_numbered_members_list(data)
                lines = numbered.split('\n')
                for line in lines[:15]:
                    print(line)
                print("-"*60)
                
            else:
                print("❌ Не получил данные")
        
        finally:
            input("\nНажмите Enter для закрытия браузера...")
            driver.quit()
    else:
        print("❌ Не удалось авторизоваться")