import asyncio
import logging
import os
from datetime import datetime, date
from typing import Dict, Any

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, 
    InlineKeyboardButton, FSInputFile, ReplyKeyboardMarkup, 
    KeyboardButton, ReplyKeyboardRemove
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, ADMINS, DATA_FOLDER
from database import Database

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot_activity.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Инициализация базы данных
db = Database()

# Состояния для FSM
class AdminStates(StatesGroup):
    waiting_for_group_name = State()
    waiting_for_group_description = State()

class HomeworkStates(StatesGroup):
    waiting_for_date = State()
    waiting_for_groups_selection = State()
    waiting_for_comment = State()
    waiting_for_file = State()
    waiting_for_delete_number = State()
    waiting_for_delete_period_start = State()
    waiting_for_delete_period_end = State()
    waiting_for_delete_period_confirm = State()

class UserStates(StatesGroup):
    waiting_for_group_selection = State()
    waiting_for_homework_number = State()

# Функции проверки прав
def is_admin(user_id: int, username: str = None) -> bool:
    """Проверка, является ли пользователь админом"""
    return db.is_admin(user_id) or (username and username in ADMINS)

async def admin_required(message: Message):
    """Декоратор для проверки прав администратора"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return False
    return True

def log_user_activity(user_id: int, username: str, first_name: str, last_name: str, action: str, status: str = "SUCCESS", details: str = ""):
    """Логирование активности пользователей"""
    user_info = f"ID: {user_id}"
    if username:
        user_info += f", @{username}"
    if first_name:
        user_info += f", {first_name}"
    if last_name:
        user_info += f" {last_name}"
    
    log_message = f"USER_ACTIVITY - {user_info} - {action} - {status}"
    if details:
        log_message += f" - {details}"
    
    logger.info(log_message)

# Обработчики команд
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    # Инициализация админов в базе данных
    if username in ADMINS:
        db.add_admin(username, user_id)
        log_user_activity(user_id, username, first_name, last_name, "ADMIN_INIT", "SUCCESS", f"Admin {username} initialized")
    
    if is_admin(user_id, username):
        # Админ панель
        log_user_activity(user_id, username, first_name, last_name, "ADMIN_PANEL_ACCESS", "SUCCESS")
        
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="📚 Управление группами"), KeyboardButton(text="📝 Загрузить домашнее задание")],
                [KeyboardButton(text="👀 Просмотреть ДЗ"), KeyboardButton(text="🗑️ Удалить домашнее задание")],
                [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="⬅️ Главное меню")]
            ],
            resize_keyboard=True,
            one_time_keyboard=False
        )
        
        await message.answer(
            "🔧 <b>Панель администратора</b>\n\n"
            "Выберите действие:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    else:
        # Пользовательский интерфейс
        log_user_activity(user_id, username, first_name, last_name, "USER_START", "SUCCESS")
        
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="📚 Получить домашнее задание")],
                [KeyboardButton(text="❓ Помощь"), KeyboardButton(text="📞 Поддержка")]
            ],
            resize_keyboard=True,
            one_time_keyboard=False
        )
        
        await message.answer(
            "👋 <b>Добро пожаловать!</b>\n\n"
            "Этот бот поможет вам получить домашние задания.\n\n"
            "Выберите действие:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )

# АДМИН ПАНЕЛЬ
@dp.message(F.text == "📚 Управление группами")
async def admin_groups_reply(message: Message):
    """Управление группами через Reply кнопку"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    groups = db.get_all_groups()
    
    if not groups:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        await message.answer(
            "📚 <b>Управление группами</b>\n\n"
            "Группы не найдены.",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    else:
        # Создаем Inline кнопки для групп
        keyboard_buttons = []
        for group_id, name, description in groups:
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"📝 {name}", callback_data=f"edit_group_{group_id}")
            ])
        
        keyboard_buttons.extend([
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        groups_text = "\n".join([f"• {name}" for _, name, _ in groups])
        await message.answer(
            f"📚 <b>Управление группами</b>\n\n"
            f"<b>Список групп:</b>\n{groups_text}\n\n"
            f"Выберите группу для редактирования:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )

@dp.callback_query(F.data == "admin_groups")
async def admin_groups(callback: CallbackQuery):
    """Управление группами"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!", show_alert=True)
        return
    
    groups = db.get_all_groups()
    
    if not groups:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        await callback.message.edit_text(
            "📚 <b>Управление группами</b>\n\n"
            "Группы не найдены.",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    else:
        keyboard_buttons = []
        for group_id, name, description in groups:
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"📝 {name}", callback_data=f"edit_group_{group_id}")
            ])
        
        keyboard_buttons.extend([
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        groups_text = "\n".join([f"• {name}" for _, name, _ in groups])
        await callback.message.edit_text(
            f"📚 <b>Управление группами</b>\n\n"
            f"<b>Список групп:</b>\n{groups_text}",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    
    await callback.answer()

@dp.message(F.text == "📝 Загрузить домашнее задание")
async def upload_homework_reply(message: Message, state: FSMContext):
    """Загрузка домашнего задания через Reply кнопку"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    await message.answer(
        f"📝 <b>Загрузка домашнего задания</b>\n\n"
        f"Введите дату в формате ДД.ММ.ГГГГ (например: 25.09.2024):",
        parse_mode="HTML"
    )
    
    await state.set_state(HomeworkStates.waiting_for_date)

@dp.message(F.text == "👀 Просмотреть ДЗ")
async def view_homework_reply(message: Message):
    """Просмотр домашних заданий через Reply кнопку"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    groups = db.get_all_groups()
    
    if not groups:
        await message.answer(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Сначала добавьте группы в админ панели.",
            parse_mode="HTML"
        )
        return
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        # Получаем количество домашних заданий для группы
        homework_count = len(db.get_homework_list_for_group(group_id))
        button_text = f"📚 {name} ({homework_count} ДЗ)"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"view_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="📊 Все группы", callback_data="view_all_groups")])
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await message.answer(
        f"👀 <b>Просмотр домашних заданий</b>\n\n"
        f"Выберите группу для просмотра:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.message(F.text == "🗑️ Удалить домашнее задание")
async def delete_homework_reply(message: Message, state: FSMContext):
    """Удаление домашнего задания через Reply кнопку"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    groups = db.get_all_groups()
    
    if not groups:
        await message.answer(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Сначала добавьте группы в админ панели.",
            parse_mode="HTML"
        )
        return
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        # Получаем количество домашних заданий для группы
        homework_count = len(db.get_homework_list_for_group(group_id))
        button_text = f"📚 {name} ({homework_count} ДЗ)"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"delete_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="🗑️ Удалить все ДЗ", callback_data="delete_all_homework")])
    keyboard_buttons.append([InlineKeyboardButton(text="📅 Удалить ДЗ за период", callback_data="delete_period_homework")])
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await message.answer(
        f"🗑️ <b>Удаление домашнего задания</b>\n\n"
        f"Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.message(F.text == "📊 Статистика")
async def admin_stats_reply(message: Message):
    """Статистика через Reply кнопку"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    groups = db.get_all_groups()
    total_groups = len(groups)
    
    # Подсчитываем общее количество домашних заданий
    total_homework = 0
    for group_id, _, _ in groups:
        dates = db.get_available_dates_for_group(group_id)
        total_homework += len(dates)
    
    await message.answer(
        f"📊 <b>Статистика бота</b>\n\n"
        f"<b>Всего групп:</b> {total_groups}\n"
        f"<b>Всего домашних заданий:</b> {total_homework}\n"
        f"<b>Админов:</b> {len(ADMINS)}",
        parse_mode="HTML"
    )

@dp.message(F.text == "⬅️ Главное меню")
async def back_to_main_menu(message: Message, state: FSMContext):
    """Возврат в главное меню"""
    await state.clear()
    
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    if is_admin(user_id, username):
        # Админ панель
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="📚 Управление группами"), KeyboardButton(text="📝 Загрузить домашнее задание")],
                [KeyboardButton(text="👀 Просмотреть ДЗ"), KeyboardButton(text="🗑️ Удалить домашнее задание")],
                [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="⬅️ Главное меню")]
            ],
            resize_keyboard=True,
            one_time_keyboard=False
        )
        
        await message.answer(
            "🔧 <b>Панель администратора</b>\n\n"
            "Выберите действие:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    else:
        # Пользовательский интерфейс
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="📚 Получить домашнее задание")],
                [KeyboardButton(text="❓ Помощь"), KeyboardButton(text="📞 Поддержка")]
            ],
            resize_keyboard=True,
            one_time_keyboard=False
        )
        
        await message.answer(
            "👋 <b>Добро пожаловать!</b>\n\n"
            "Этот бот поможет вам получить домашние задания.\n\n"
            "Выберите действие:",
            reply_markup=keyboard,
            parse_mode="HTML"
        )

@dp.callback_query(F.data == "add_group")
async def add_group_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления группы"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!", show_alert=True)
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад к группам", callback_data="admin_groups")]
    ])
    
    await state.set_state(AdminStates.waiting_for_group_name)
    await callback.message.edit_text(
        "📝 <b>Добавление новой группы</b>\n\n"
        "Введите название группы:\n\n"
        "<i>Для отмены нажмите кнопку 'Назад к группам'</i>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.message(AdminStates.waiting_for_group_name)
async def add_group_name(message: Message, state: FSMContext):
    """Получение названия группы"""
    group_name = message.text.strip()
    
    # Проверка на существование группы
    groups = db.get_all_groups()
    if any(name.lower() == group_name.lower() for _, name, _ in groups):
        await message.answer("❌ Группа с таким названием уже существует!")
        return
    
    await state.update_data(group_name=group_name)
    await state.set_state(AdminStates.waiting_for_group_description)
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад к группам", callback_data="admin_groups")]
    ])
    
    await message.answer(
        f"📝 <b>Добавление группы: {group_name}</b>\n\n"
        "Введите описание группы (или отправьте '-', чтобы пропустить):\n\n"
        "<i>Для отмены нажмите кнопку 'Назад к группам'</i>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )

# Эти обработчики больше не нужны, так как выбор группы происходит через кнопки

@dp.message(AdminStates.waiting_for_group_description)
async def add_group_description(message: Message, state: FSMContext):
    """Получение описания группы и создание группы"""
    description = message.text.strip()
    if description == "-":
        description = ""
    
    data = await state.get_data()
    group_name = data["group_name"]
    
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    if db.add_group(group_name, description):
        log_user_activity(user_id, username, first_name, last_name, "GROUP_ADD", "SUCCESS", f"Added group: {group_name}")
        
        await message.answer(
            f"✅ <b>Группа успешно добавлена!</b>\n\n"
            f"<b>Название:</b> {group_name}\n"
            f"<b>Описание:</b> {description if description else 'Не указано'}",
            parse_mode="HTML"
        )
    else:
        log_user_activity(user_id, username, first_name, last_name, "GROUP_ADD", "FAILED", f"Failed to add group: {group_name}")
        
        await message.answer("❌ Ошибка при добавлении группы!")
    
    await state.clear()

# ЗАГРУЗКА ДОМАШНИХ ЗАДАНИЙ
@dp.callback_query(F.data == "upload_homework")
async def upload_homework_start(callback: CallbackQuery, state: FSMContext):
    """Начало загрузки домашнего задания"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!", show_alert=True)
        return
    
    groups = db.get_all_groups()
    
    if not groups:
        await callback.message.edit_text(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Сначала добавьте группы в админ панели.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    keyboard_buttons = []
    for group_id, name, description in groups:
        keyboard_buttons.append([
            InlineKeyboardButton(text=f"📚 {name}", callback_data=f"upload_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await state.set_state(HomeworkStates.waiting_for_group_selection)
    await callback.message.edit_text(
        "📝 <b>Загрузка домашнего задания</b>\n\n"
        "Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("upload_group_"))
async def upload_homework_group_selected(callback: CallbackQuery, state: FSMContext):
    """Выбор группы для загрузки домашнего задания"""
    group_id = int(callback.data.split("_")[2])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    await state.update_data(selected_group_id=group_id, selected_group_name=group_name)
    await state.set_state(HomeworkStates.waiting_for_date)
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад к выбору группы", callback_data="upload_homework")]
    ])
    
    await callback.message.edit_text(
        f"📝 <b>Загрузка домашнего задания</b>\n\n"
        f"<b>Группа:</b> {group_name}\n\n"
        f"Введите дату в формате ДД.ММ.ГГГГ (например: 25.09.2024):\n\n"
        f"<i>Для отмены нажмите кнопку 'Назад к выбору группы'</i>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

# Этот обработчик больше не нужен, так как выбор группы происходит через кнопки

@dp.message(HomeworkStates.waiting_for_date)
async def upload_homework_date(message: Message, state: FSMContext):
    """Получение даты для домашнего задания"""
    date_text = message.text.strip()
    
    try:
        # Парсинг даты
        date_obj = datetime.strptime(date_text, "%d.%m.%Y").date()
        date_str = date_obj.strftime("%Y-%m-%d")
        
        groups = db.get_all_groups()
        
        if not groups:
            await message.answer(
                "❌ <b>Нет доступных групп</b>\n\n"
                "Сначала добавьте группы в админ панели.",
                parse_mode="HTML"
            )
            return
        
        # Создаем Inline кнопки для выбора групп
        keyboard_buttons = []
        for group_id, name, description in groups:
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"📚 {name}", callback_data=f"select_group_{group_id}")
            ])
        
        keyboard_buttons.append([InlineKeyboardButton(text="✅ Завершить выбор", callback_data="finish_group_selection")])
        keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        await message.answer(
            f"📝 <b>Загрузка домашнего задания</b>\n\n"
            f"<b>Дата:</b> {date_text}\n\n"
            f"Выберите группы для загрузки (можно несколько):",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        await state.update_data(selected_date=date_str, selected_date_text=date_text, selected_groups=[])
        await state.set_state(HomeworkStates.waiting_for_groups_selection)
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат даты!</b>\n\n"
            "Введите дату в формате ДД.ММ.ГГГГ (например: 25.09.2024):",
            parse_mode="HTML"
        )

@dp.callback_query(F.data.startswith("select_group_"))
async def select_group_for_homework(callback: CallbackQuery, state: FSMContext):
    """Выбор группы для домашнего задания"""
    group_id = int(callback.data.split("_")[2])
    
    data = await state.get_data()
    selected_groups = data.get("selected_groups", [])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    if group_id in selected_groups:
        # Убираем группу из выбранных
        selected_groups.remove(group_id)
        status = "❌ Убрана"
    else:
        # Добавляем группу к выбранным
        selected_groups.append(group_id)
        status = "✅ Выбрана"
    
    await state.update_data(selected_groups=selected_groups)
    
    # Обновляем сообщение с выбранными группами
    selected_groups_names = [next((name for gid, name, desc in groups if gid == gid), "Неизвестная") for gid in selected_groups]
    selected_text = "\n".join([f"• {name}" for name in selected_groups_names]) if selected_groups_names else "Ни одной группы не выбрано"
    
    keyboard_buttons = []
    for gid, name, description in groups:
        if gid in selected_groups:
            button_text = f"✅ {name}"
        else:
            button_text = f"📚 {name}"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"select_group_{gid}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="✅ Завершить выбор", callback_data="finish_group_selection")])
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        f"📝 <b>Загрузка домашнего задания</b>\n\n"
        f"<b>Дата:</b> {data['selected_date_text']}\n\n"
        f"<b>Выбранные группы:</b>\n{selected_text}\n\n"
        f"Выберите группы для загрузки (можно несколько):",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    
    await callback.answer(f"{status}: {group_name}")

@dp.callback_query(F.data == "finish_group_selection")
async def finish_group_selection(callback: CallbackQuery, state: FSMContext):
    """Завершение выбора групп"""
    data = await state.get_data()
    selected_groups = data.get("selected_groups", [])
    
    if not selected_groups:
        await callback.answer("❌ Выберите хотя бы одну группу!", show_alert=True)
        return
    
    groups = db.get_all_groups()
    selected_groups_names = [next((name for gid, name, desc in groups if gid == gid), "Неизвестная") for gid in selected_groups]
    selected_text = "\n".join([f"• {name}" for name in selected_groups_names])
    
    await callback.message.edit_text(
        f"📝 <b>Загрузка домашнего задания</b>\n\n"
        f"<b>Дата:</b> {data['selected_date_text']}\n\n"
        f"<b>Выбранные группы:</b>\n{selected_text}\n\n"
        f"💬 <b>Введите комментарий к домашнему заданию:</b>\n"
        f"<i>(Можно оставить пустым, просто отправьте /skip)</i>",
        parse_mode="HTML"
    )
    
    await state.set_state(HomeworkStates.waiting_for_comment)
    await callback.answer("✅ Группы выбраны! Теперь введите комментарий.")

@dp.message(HomeworkStates.waiting_for_comment)
async def homework_comment_input(message: Message, state: FSMContext):
    """Обработка ввода комментария к домашнему заданию"""
    comment = message.text.strip()
    
    # Если пользователь отправил /skip, оставляем комментарий пустым
    if comment.lower() == "/skip":
        comment = None
    
    await state.update_data(comment=comment)
    
    data = await state.get_data()
    selected_groups = data.get("selected_groups", [])
    groups = db.get_all_groups()
    selected_groups_names = [next((name for gid, name, desc in groups if gid == gid), "Неизвестная") for gid in selected_groups]
    selected_text = "\n".join([f"• {name}" for name in selected_groups_names])
    
    comment_text = f"💬 {comment}" if comment else "💬 Без комментария"
    
    await message.answer(
        f"📝 <b>Загрузка домашнего задания</b>\n\n"
        f"<b>Дата:</b> {data['selected_date_text']}\n\n"
        f"<b>Выбранные группы:</b>\n{selected_text}\n\n"
        f"<b>Комментарий:</b> {comment_text}\n\n"
        f"Теперь отправьте файл (фото или документ):",
        parse_mode="HTML"
    )
    
    await state.set_state(HomeworkStates.waiting_for_file)

@dp.callback_query(F.data.startswith("view_group_"))
async def view_homework_group_selected(callback: CallbackQuery):
    """Просмотр домашних заданий конкретной группы"""
    group_id = int(callback.data.split("_")[2])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    # Получаем список домашних заданий с ID
    homework_list = db.get_homework_list_for_group_with_id(group_id)
    
    if not homework_list:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад к выбору группы", callback_data="view_homework_back")]
        ])
        
        await callback.message.edit_text(
            f"📚 <b>Группа: {group_name}</b>\n\n"
            f"❌ <b>В этой группе нет домашних заданий</b>\n\n"
            "Попробуйте другую группу.",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    # Формируем список домашних заданий
    homework_text = f"📚 <b>Домашние задания группы {group_name}</b>\n\n"
    homework_text += f"<b>Всего заданий:</b> {len(homework_list)}\n\n"
    
    for i, (homework_id, date_str, file_name, file_type, uploaded_by, comment) in enumerate(homework_list, 1):
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        date_text = date_obj.strftime("%d.%m.%Y")
        
        # Определяем иконку по типу файла
        icon = "📷" if file_type == "photo" else "📄"
        
        homework_text += f"<b>{i}.</b> {icon} <b>{date_text}</b>\n"
        homework_text += f"    📁 <i>{file_name}</i>\n"
        homework_text += f"    👤 Загружено: {uploaded_by}\n"
        
        # Добавляем комментарий если есть
        if comment:
            homework_text += f"    💬 {comment}\n"
        
        homework_text += "\n"
    
    # Создаем кнопки навигации
    keyboard_buttons = []
    if len(homework_list) > 5:
        keyboard_buttons.append([InlineKeyboardButton(text="📊 Подробная статистика", callback_data=f"stats_group_{group_id}")])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад к выбору группы", callback_data="view_homework_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        homework_text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "view_all_groups")
async def view_all_groups_homework(callback: CallbackQuery):
    """Просмотр домашних заданий всех групп"""
    groups = db.get_all_groups()
    
    if not groups:
        await callback.message.edit_text(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Сначала добавьте группы в админ панели.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    # Формируем общую статистику
    total_homework = 0
    homework_text = f"📊 <b>Обзор домашних заданий по всем группам</b>\n\n"
    
    for group_id, name, description in groups:
        homework_list = db.get_homework_list_for_group(group_id)
        homework_count = len(homework_list)
        total_homework += homework_count
        
        homework_text += f"📚 <b>{name}</b>\n"
        homework_text += f"    📋 Заданий: {homework_count}\n"
        
        if homework_count > 0:
            # Показываем последние 2 задания
            recent_homework = homework_list[:2]
            for date_str, file_name, file_type, uploaded_by, comment in recent_homework:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                date_text = date_obj.strftime("%d.%m.%Y")
                icon = "📷" if file_type == "photo" else "📄"
                homework_text += f"    {icon} {date_text} - {file_name}\n"
            
            if homework_count > 2:
                homework_text += f"    ... и еще {homework_count - 2} заданий\n"
        
        homework_text += "\n"
    
    homework_text += f"<b>📈 Общая статистика:</b>\n"
    homework_text += f"• Всего групп: {len(groups)}\n"
    homework_text += f"• Всего заданий: {total_homework}\n"
    homework_text += f"• Среднее на группу: {total_homework / len(groups):.1f}"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад к выбору группы", callback_data="view_homework_back")]
    ])
    
    await callback.message.edit_text(
        homework_text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("stats_group_"))
async def detailed_group_stats(callback: CallbackQuery):
    """Подробная статистика по группе"""
    group_id = int(callback.data.split("_")[2])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    # Получаем все домашние задания группы
    homework_list = db.get_homework_list_for_group_with_id(group_id)
    
    if not homework_list:
        await callback.answer("❌ Нет данных для статистики!")
        return
    
    # Анализируем данные
    total_homework = len(homework_list)
    photo_count = sum(1 for _, _, _, file_type, _, _ in homework_list if file_type == "photo")
    document_count = total_homework - photo_count
    
    # Группируем по загрузившим
    uploaders = {}
    for _, _, _, _, uploaded_by, _ in homework_list:
        uploaders[uploaded_by] = uploaders.get(uploaded_by, 0) + 1
    
    # Формируем статистику
    stats_text = f"📊 <b>Подробная статистика группы {group_name}</b>\n\n"
    stats_text += f"<b>📈 Общая информация:</b>\n"
    stats_text += f"• Всего заданий: {total_homework}\n"
    stats_text += f"• Фотографии: {photo_count}\n"
    stats_text += f"• Документы: {document_count}\n\n"
    
    stats_text += f"<b>👥 По загрузившим:</b>\n"
    for uploader, count in sorted(uploaders.items(), key=lambda x: x[1], reverse=True):
        stats_text += f"• {uploader}: {count} заданий\n"
    
    stats_text += f"\n<b>📅 Последние задания:</b>\n"
    recent_homework = homework_list[:3]
    for _, date_str, file_name, file_type, uploaded_by, comment in recent_homework:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        date_text = date_obj.strftime("%d.%m.%Y")
        icon = "📷" if file_type == "photo" else "📄"
        stats_text += f"{icon} {date_text} - {file_name}\n"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад к группе", callback_data=f"view_group_{group_id}")]
    ])
    
    await callback.message.edit_text(
        stats_text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "view_homework_back")
async def view_homework_back(callback: CallbackQuery):
    """Возврат к выбору группы для просмотра"""
    groups = db.get_all_groups()
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        # Получаем количество домашних заданий для группы
        homework_count = len(db.get_homework_list_for_group(group_id))
        button_text = f"📚 {name} ({homework_count} ДЗ)"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"view_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="📊 Все группы", callback_data="view_all_groups")])
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        f"👀 <b>Просмотр домашних заданий</b>\n\n"
        f"Выберите группу для просмотра:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "delete_all_homework")
async def delete_all_homework_confirm(callback: CallbackQuery):
    """Подтверждение удаления всех домашних заданий"""
    groups = db.get_all_groups()
    total_homework = 0
    
    # Подсчитываем общее количество домашних заданий
    for group_id, name, description in groups:
        homework_count = len(db.get_homework_list_for_group(group_id))
        total_homework += homework_count
    
    if total_homework == 0:
        await callback.answer("❌ Нет домашних заданий для удаления!", show_alert=True)
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, удалить все", callback_data="confirm_delete_all")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_homework_back")]
    ])
    
    await callback.message.edit_text(
        f"⚠️ <b>ВНИМАНИЕ! Массовое удаление</b>\n\n"
        f"Вы собираетесь удалить <b>ВСЕ</b> домашние задания:\n\n"
        f"📊 <b>Статистика:</b>\n"
        f"• Всего групп: {len(groups)}\n"
        f"• Всего заданий: {total_homework}\n\n"
        f"🗑️ <b>Будут удалены:</b>\n"
        f"• Все файлы домашних заданий\n"
        f"• Все записи в базе данных\n"
        f"• Восстановление невозможно!\n\n"
        f"<b>Вы уверены, что хотите продолжить?</b>",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "confirm_delete_all")
async def confirm_delete_all_homework(callback: CallbackQuery):
    """Подтверждение удаления всех домашних заданий"""
    user_id = callback.from_user.id
    username = callback.from_user.username
    first_name = callback.from_user.first_name
    last_name = callback.from_user.last_name
    
    deleted_count, file_paths = db.delete_all_homework()
    
    if deleted_count > 0:
        log_user_activity(user_id, username, first_name, last_name, "MASS_DELETE_ALL", "SUCCESS", 
                        f"Deleted {deleted_count} homework assignments")
        
        await callback.message.edit_text(
            f"✅ <b>Все домашние задания удалены!</b>\n\n"
            f"📊 <b>Результат:</b>\n"
            f"• Удалено заданий: {deleted_count}\n"
            f"• Удалено файлов: {len(file_paths)}\n\n"
            f"🗑️ Все данные безвозвратно удалены.",
            parse_mode="HTML"
        )
    else:
        log_user_activity(user_id, username, first_name, last_name, "MASS_DELETE_ALL", "FAILED", 
                        "No homework found to delete")
        
        await callback.message.edit_text(
            "❌ <b>Не удалось удалить домашние задания</b>\n\n"
            "Возможно, их уже нет в системе.",
            parse_mode="HTML"
        )
    
    await callback.answer()

@dp.callback_query(F.data == "delete_period_homework")
async def delete_period_homework_start(callback: CallbackQuery, state: FSMContext):
    """Начало процесса удаления домашних заданий за период"""
    groups = db.get_all_groups()
    
    if not groups:
        await callback.answer("❌ Нет доступных групп!", show_alert=True)
        return
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        # Получаем количество домашних заданий для группы
        homework_count = len(db.get_homework_list_for_group(group_id))
        button_text = f"📚 {name} ({homework_count} ДЗ)"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"delete_period_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="delete_homework_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        f"📅 <b>Удаление домашних заданий за период</b>\n\n"
        f"Сначала выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("delete_period_group_"))
async def delete_period_group_selected(callback: CallbackQuery, state: FSMContext):
    """Выбор группы для удаления за период"""
    group_id = int(callback.data.split("_")[3])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    await state.update_data(delete_period_group_id=group_id, delete_period_group_name=group_name)
    
    await callback.message.edit_text(
        f"📅 <b>Удаление домашних заданий за период</b>\n\n"
        f"<b>Группа:</b> {group_name}\n\n"
        f"💡 <b>Введите начальную дату в формате ДД.ММ.ГГГГ:</b>\n"
        f"<i>(например: 01.09.2024)</i>",
        parse_mode="HTML"
    )
    
    await state.set_state(HomeworkStates.waiting_for_delete_period_start)
    await callback.answer()

@dp.message(HomeworkStates.waiting_for_delete_period_start)
async def delete_period_start_date(message: Message, state: FSMContext):
    """Обработка ввода начальной даты для удаления за период"""
    date_text = message.text.strip()
    
    try:
        # Парсинг даты
        date_obj = datetime.strptime(date_text, "%d.%m.%Y").date()
        date_str = date_obj.strftime("%Y-%m-%d")
        
        await state.update_data(delete_period_start=date_str, delete_period_start_text=date_text)
        
        data = await state.get_data()
        group_name = data["delete_period_group_name"]
        
        await message.answer(
            f"📅 <b>Удаление домашних заданий за период</b>\n\n"
            f"<b>Группа:</b> {group_name}\n"
            f"<b>Начальная дата:</b> {date_text}\n\n"
            f"💡 <b>Введите конечную дату в формате ДД.ММ.ГГГГ:</b>\n"
            f"<i>(например: 30.09.2024)</i>",
            parse_mode="HTML"
        )
        
        await state.set_state(HomeworkStates.waiting_for_delete_period_end)
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат даты!</b>\n\n"
            "Введите дату в формате ДД.ММ.ГГГГ (например: 01.09.2024):",
            parse_mode="HTML"
        )

@dp.message(HomeworkStates.waiting_for_delete_period_end)
async def delete_period_end_date(message: Message, state: FSMContext):
    """Обработка ввода конечной даты для удаления за период"""
    date_text = message.text.strip()
    
    try:
        # Парсинг даты
        date_obj = datetime.strptime(date_text, "%d.%m.%Y").date()
        date_str = date_obj.strftime("%Y-%m-%d")
        
        data = await state.get_data()
        start_date = data["delete_period_start"]
        start_text = data["delete_period_start_text"]
        group_id = data["delete_period_group_id"]
        group_name = data["delete_period_group_name"]
        
        # Проверяем, что конечная дата не раньше начальной
        if date_str < start_date:
            await message.answer(
                "❌ <b>Конечная дата не может быть раньше начальной!</b>\n\n"
                f"Начальная дата: {start_text}\n"
                f"Введите корректную конечную дату:",
                parse_mode="HTML"
            )
            return
        
        # Получаем домашние задания в этом периоде для предварительного просмотра
        homework_list = db.get_homework_list_for_group_with_id(group_id)
        period_homework = []
        
        for homework_id, hw_date_str, file_name, file_type, uploaded_by, comment in homework_list:
            if start_date <= hw_date_str <= date_str:
                period_homework.append((homework_id, hw_date_str, file_name, file_type, uploaded_by, comment))
        
        if not period_homework:
            await message.answer(
                f"❌ <b>В указанном периоде нет домашних заданий</b>\n\n"
                f"<b>Группа:</b> {group_name}\n"
                f"<b>Период:</b> {start_text} - {date_text}\n\n"
                "Попробуйте другой период.",
                parse_mode="HTML"
            )
            await state.clear()
            return
        
        # Сохраняем данные и показываем подтверждение
        await state.update_data(
            delete_period_end=date_str, 
            delete_period_end_text=date_text,
            delete_period_homework=period_homework
        )
        
        # Формируем список для подтверждения
        confirm_text = f"📅 <b>Подтверждение удаления за период</b>\n\n"
        confirm_text += f"<b>Группа:</b> {group_name}\n"
        confirm_text += f"<b>Период:</b> {start_text} - {date_text}\n"
        confirm_text += f"<b>Найдено заданий:</b> {len(period_homework)}\n\n"
        
        confirm_text += f"<b>🗑️ Будут удалены:</b>\n"
        for i, (_, hw_date_str, file_name, file_type, uploaded_by, comment) in enumerate(period_homework[:5], 1):
            date_obj = datetime.strptime(hw_date_str, "%Y-%m-%d").date()
            date_display = date_obj.strftime("%d.%m.%Y")
            icon = "📷" if file_type == "photo" else "📄"
            confirm_text += f"{i}. {icon} {date_display} - {file_name}\n"
        
        if len(period_homework) > 5:
            confirm_text += f"... и еще {len(period_homework) - 5} заданий\n"
        
        confirm_text += f"\n⚠️ <b>Восстановление невозможно!</b>\n\n"
        confirm_text += f"<b>Продолжить удаление?</b>"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, удалить", callback_data="confirm_delete_period")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="delete_homework_back")]
        ])
        
        await message.answer(
            confirm_text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        await state.set_state(HomeworkStates.waiting_for_delete_period_confirm)
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат даты!</b>\n\n"
            "Введите дату в формате ДД.ММ.ГГГГ (например: 30.09.2024):",
            parse_mode="HTML"
        )

@dp.callback_query(F.data == "confirm_delete_period")
async def confirm_delete_period_homework(callback: CallbackQuery, state: FSMContext):
    """Подтверждение удаления домашних заданий за период"""
    data = await state.get_data()
    group_id = data["delete_period_group_id"]
    group_name = data["delete_period_group_name"]
    start_date = data["delete_period_start"]
    end_date = data["delete_period_end"]
    start_text = data["delete_period_start_text"]
    end_text = data["delete_period_end_text"]
    
    user_id = callback.from_user.id
    username = callback.from_user.username
    first_name = callback.from_user.first_name
    last_name = callback.from_user.last_name
    
    deleted_count, file_paths = db.delete_homework_by_period(group_id, start_date, end_date)
    
    if deleted_count > 0:
        log_user_activity(user_id, username, first_name, last_name, "MASS_DELETE_PERIOD", "SUCCESS", 
                        f"Group: {group_name}, Period: {start_text}-{end_text}, Deleted: {deleted_count}")
        
        await callback.message.edit_text(
            f"✅ <b>Домашние задания за период удалены!</b>\n\n"
            f"📊 <b>Результат:</b>\n"
            f"• Группа: {group_name}\n"
            f"• Период: {start_text} - {end_text}\n"
            f"• Удалено заданий: {deleted_count}\n"
            f"• Удалено файлов: {len(file_paths)}\n\n"
            f"🗑️ Данные безвозвратно удалены.",
            parse_mode="HTML"
        )
    else:
        log_user_activity(user_id, username, first_name, last_name, "MASS_DELETE_PERIOD", "FAILED", 
                        f"Group: {group_name}, Period: {start_text}-{end_text}")
        
        await callback.message.edit_text(
            f"❌ <b>Не удалось удалить домашние задания</b>\n\n"
            f"<b>Группа:</b> {group_name}\n"
            f"<b>Период:</b> {start_text} - {end_text}\n\n"
            "Возможно, задания уже были удалены.",
            parse_mode="HTML"
        )
    
    await state.clear()
    await callback.answer()

@dp.callback_query(F.data == "delete_homework_back")
async def delete_homework_back(callback: CallbackQuery):
    """Возврат к выбору группы для удаления"""
    groups = db.get_all_groups()
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        # Получаем количество домашних заданий для группы
        homework_count = len(db.get_homework_list_for_group(group_id))
        button_text = f"📚 {name} ({homework_count} ДЗ)"
        keyboard_buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"delete_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="🗑️ Удалить все ДЗ", callback_data="delete_all_homework")])
    keyboard_buttons.append([InlineKeyboardButton(text="📅 Удалить ДЗ за период", callback_data="delete_period_homework")])
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        f"🗑️ <b>Удаление домашнего задания</b>\n\n"
        f"Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("delete_group_"))
async def delete_homework_group_selected(callback: CallbackQuery, state: FSMContext):
    """Выбор группы для удаления домашнего задания"""
    group_id = int(callback.data.split("_")[2])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    # Получаем список домашних заданий с ID
    homework_list = db.get_homework_list_for_group_with_id(group_id)
    
    if not homework_list:
        await callback.message.edit_text(
            f"❌ <b>Для группы {group_name} нет домашних заданий</b>\n\n"
            "Попробуйте другую группу.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    await state.update_data(delete_group_id=group_id, delete_group_name=group_name, delete_homework_list=homework_list)
    
    # Формируем список домашних заданий с номерами
    homework_text = f"🗑️ <b>Удаление домашних заданий</b>\n\n"
    homework_text += f"<b>Группа:</b> {group_name}\n\n"
    homework_text += f"<b>Доступные задания для удаления:</b>\n\n"
    
    for i, (homework_id, date_str, file_name, file_type, uploaded_by, comment) in enumerate(homework_list, 1):
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        date_text = date_obj.strftime("%d.%m.%Y")
        
        # Определяем иконку по типу файла
        icon = "📷" if file_type == "photo" else "📄"
        
        homework_text += f"<b>{i}.</b> {icon} <b>{date_text}</b> - {file_name}\n"
        homework_text += f"    <i>Загружено: {uploaded_by}</i>\n"
        
        # Добавляем комментарий если есть
        if comment:
            homework_text += f"    💬 <i>{comment}</i>\n"
        
        homework_text += "\n"
    
    homework_text += "💡 <b>Введите номер домашнего задания для удаления:</b>\n"
    homework_text += "<i>⚠️ Внимание! Удаление необратимо!</i>"
    
    await callback.message.edit_text(
        homework_text,
        parse_mode="HTML"
    )
    
    await state.set_state(HomeworkStates.waiting_for_delete_number)
    await callback.answer()

@dp.message(HomeworkStates.waiting_for_delete_number)
async def delete_homework_by_number(message: Message, state: FSMContext):
    """Обработка ввода номера домашнего задания для удаления"""
    try:
        number = int(message.text.strip())
        data = await state.get_data()
        homework_list = data.get("delete_homework_list", [])
        group_id = data["delete_group_id"]
        group_name = data["delete_group_name"]
        
        if not homework_list:
            await message.answer("❌ Список домашних заданий не найден. Попробуйте выбрать группу заново.")
            await state.clear()
            return
        
        if number < 1 or number > len(homework_list):
            await message.answer(
                f"❌ <b>Неверный номер!</b>\n\n"
                f"Введите число от 1 до {len(homework_list)}",
                parse_mode="HTML"
            )
            return
        
        # Получаем выбранное домашнее задание
        selected_homework = homework_list[number - 1]
        homework_id, date_str, file_name, file_type, uploaded_by, comment = selected_homework
        
        user_id = message.from_user.id
        username = message.from_user.username
        first_name = message.from_user.first_name
        last_name = message.from_user.last_name
        
        # Удаляем домашнее задание
        if db.delete_homework(homework_id):
            date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            date_text = date_obj.strftime("%d.%m.%Y")
            
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_DELETE", "SUCCESS", 
                            f"Group: {group_name}, Date: {date_text}, File: {file_name}")
            
            result_text = f"✅ <b>Домашнее задание успешно удалено!</b>\n\n"
            result_text += f"<b>Группа:</b> {group_name}\n"
            result_text += f"<b>Дата:</b> {date_text}\n"
            result_text += f"<b>Файл:</b> {file_name}\n"
            result_text += f"<b>Загружено было:</b> {uploaded_by}\n"
            
            if comment:
                result_text += f"<b>Комментарий был:</b> {comment}"
            
            await message.answer(result_text, parse_mode="HTML")
        else:
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_DELETE", "FAILED", 
                            f"Database error for homework_id: {homework_id}")
            
            await message.answer("❌ Ошибка при удалении домашнего задания!")
        
        await state.clear()
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат!</b>\n\n"
            "Введите число - номер домашнего задания для удаления.",
            parse_mode="HTML"
        )

@dp.message(HomeworkStates.waiting_for_file)
async def upload_homework_file(message: Message, state: FSMContext):
    """Обработка загруженного файла"""
    data = await state.get_data()
    selected_groups = data["selected_groups"]
    date_str = data["selected_date"]
    date_text = data["selected_date_text"]
    comment = data.get("comment")
    
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    # Определяем тип файла
    if message.photo:
        file_info = await bot.get_file(message.photo[-1].file_id)
        file_extension = ".jpg"
        file_type = "photo"
    elif message.document:
        file_info = await bot.get_file(message.document.file_id)
        file_name = message.document.file_name or "document"
        file_extension = os.path.splitext(file_name)[1] or ".bin"
        file_type = "document"
    else:
        log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_UPLOAD", "FAILED", "Unsupported file type")
        await message.answer("❌ Поддерживаются только фото и документы!")
        return
    
    # Создаем уникальное имя файла
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_file_name = f"homework_{date_str}_{timestamp}{file_extension}"
    file_path = os.path.join(DATA_FOLDER, "groups", base_file_name)
    
    # Скачиваем файл
    try:
        await bot.download_file(file_info.file_path, file_path)
        
        # Сохраняем в базу данных для каждой выбранной группы
        uploaded_by = message.from_user.username or f"user_{message.from_user.id}"
        groups = db.get_all_groups()
        successful_groups = []
        failed_groups = []
        
        for group_id in selected_groups:
            group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
            
            if db.add_homework(group_id, date_str, file_path, file_type, uploaded_by, base_file_name, comment):
                successful_groups.append(group_name)
            else:
                failed_groups.append(group_name)
        
        # Логируем результат
        comment_info = f", Comment: {comment}" if comment else ""
        if successful_groups:
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_UPLOAD", "SUCCESS", 
                            f"Groups: {', '.join(successful_groups)}, Date: {date_text}, File: {base_file_name}{comment_info}")
        
        if failed_groups:
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_UPLOAD", "FAILED", 
                            f"Failed groups: {', '.join(failed_groups)}")
        
        # Отправляем результат
        result_text = f"✅ <b>Домашнее задание загружено!</b>\n\n"
        result_text += f"<b>Дата:</b> {date_text}\n"
        result_text += f"<b>Тип файла:</b> {file_type}\n"
        result_text += f"<b>Файл:</b> {base_file_name}\n"
        
        if comment:
            result_text += f"<b>Комментарий:</b> {comment}\n"
        
        result_text += "\n"
        
        if successful_groups:
            result_text += f"<b>✅ Загружено для групп:</b>\n" + "\n".join([f"• {name}" for name in successful_groups]) + "\n\n"
        
        if failed_groups:
            result_text += f"<b>❌ Ошибка для групп:</b>\n" + "\n".join([f"• {name}" for name in failed_groups])
        
        await message.answer(result_text, parse_mode="HTML")
        
        if not successful_groups:
            os.remove(file_path)  # Удаляем файл если ни одна группа не обработалась
    
    except Exception as e:
        log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_UPLOAD", "FAILED", 
                        f"File download error: {str(e)}")
        
        await message.answer(f"❌ Ошибка при загрузке файла: {str(e)}")
        logger.error(f"Ошибка загрузки файла: {e}")
    
    await state.clear()

# ПОЛЬЗОВАТЕЛЬСКИЙ ИНТЕРФЕЙС
@dp.message(F.text == "📚 Получить домашнее задание")
async def get_homework_reply(message: Message, state: FSMContext):
    """Получение домашнего задания через Reply кнопку"""
    groups = db.get_all_groups()
    
    if not groups:
        await message.answer(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Группы пока не добавлены администратором.",
            parse_mode="HTML"
        )
        return
    
    # Создаем Inline кнопки для выбора группы
    keyboard_buttons = []
    for group_id, name, description in groups:
        keyboard_buttons.append([
            InlineKeyboardButton(text=f"📚 {name}", callback_data=f"user_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="user_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await message.answer(
        f"📚 <b>Получение домашнего задания</b>\n\n"
        f"Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.message(F.text == "❓ Помощь")
async def help_reply(message: Message):
    """Помощь через Reply кнопку"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    log_user_activity(user_id, username, first_name, last_name, "HELP_ACCESS", "SUCCESS")
    
    help_text = """
📚 <b>Помощь по боту</b>

<b>Для обычных пользователей:</b>
• Нажмите "📚 Получить домашнее задание"
• Введите название группы
• Введите дату в формате ДД.ММ.ГГГГ
• Скачайте файл с заданием

<b>Для администраторов:</b>
• Управление группами
• Загрузка домашних заданий
• Просмотр статистики

<b>Поддерживаемые форматы файлов:</b>
• Фотографии (JPG, PNG)
• Документы (PDF, DOC, TXT)

<b>Если возникли проблемы:</b>
Обратитесь к администратору через кнопку "📞 Поддержка"
"""
    
    await message.answer(help_text, parse_mode="HTML")

@dp.message(F.text == "📞 Поддержка")
async def support_reply(message: Message):
    """Поддержка через Reply кнопку"""
    await message.answer(
        "📞 <b>Поддержка</b>\n\n"
        "Если у вас возникли проблемы или вопросы, обратитесь к администратору:\n\n"
        "🔗 https://t.me/sophiepiepie",
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "get_homework")
async def get_homework_start(callback: CallbackQuery, state: FSMContext):
    """Начало получения домашнего задания"""
    groups = db.get_all_groups()
    
    if not groups:
        await callback.message.edit_text(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Группы пока не добавлены администратором.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    keyboard_buttons = []
    for group_id, name, description in groups:
        keyboard_buttons.append([
            InlineKeyboardButton(text=f"📚 {name}", callback_data=f"user_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="user_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await state.set_state(UserStates.waiting_for_group_selection)
    await callback.message.edit_text(
        "📚 <b>Получение домашнего задания</b>\n\n"
        "Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("user_group_"))
async def get_homework_group_selected(callback: CallbackQuery, state: FSMContext):
    """Выбор группы пользователем"""
    group_id = int(callback.data.split("_")[2])
    
    # Получаем информацию о группе
    groups = db.get_all_groups()
    group_name = next((name for gid, name, desc in groups if gid == group_id), "Неизвестная группа")
    
    # Получаем список домашних заданий
    homework_list = db.get_homework_list_for_group(group_id)
    
    if not homework_list:
        await callback.message.edit_text(
            f"❌ <b>Для группы {group_name} нет домашних заданий</b>\n\n"
            "Попробуйте другую группу или обратитесь к администратору.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    await state.update_data(selected_group_id=group_id, selected_group_name=group_name, homework_list=homework_list)
    
    # Формируем список домашних заданий с номерами
    homework_text = f"📚 <b>Домашние задания для группы {group_name}</b>\n\n"
    
    for i, (date_str, file_name, file_type, uploaded_by, comment) in enumerate(homework_list, 1):
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        date_text = date_obj.strftime("%d.%m.%Y")
        
        # Определяем иконку по типу файла
        icon = "📷" if file_type == "photo" else "📄"
        
        homework_text += f"<b>{i}.</b> {icon} <b>{date_text}</b> - {file_name}\n"
        homework_text += f"    <i>Загружено: {uploaded_by}</i>\n"
        
        # Добавляем комментарий если есть
        if comment:
            homework_text += f"    💬 <i>{comment}</i>\n"
        
        homework_text += "\n"
    
    homework_text += "💡 <b>Введите номер домашнего задания для скачивания:</b>"
    
    await callback.message.edit_text(
        homework_text,
        parse_mode="HTML"
    )
    
    await state.set_state(UserStates.waiting_for_homework_number)
    await callback.answer()

@dp.message(UserStates.waiting_for_homework_number)
async def get_homework_by_number(message: Message, state: FSMContext):
    """Обработка ввода номера домашнего задания"""
    try:
        number = int(message.text.strip())
        data = await state.get_data()
        homework_list = data.get("homework_list", [])
        group_id = data["selected_group_id"]
        group_name = data["selected_group_name"]
        
        if not homework_list:
            await message.answer("❌ Список домашних заданий не найден. Попробуйте выбрать группу заново.")
            await state.clear()
            return
        
        if number < 1 or number > len(homework_list):
            await message.answer(
                f"❌ <b>Неверный номер!</b>\n\n"
                f"Введите число от 1 до {len(homework_list)}",
                parse_mode="HTML"
            )
            return
        
        # Получаем выбранное домашнее задание
        selected_homework = homework_list[number - 1]
        date_str, file_name, file_type, uploaded_by, comment = selected_homework
        
        user_id = message.from_user.id
        username = message.from_user.username
        first_name = message.from_user.first_name
        last_name = message.from_user.last_name
        
        # Получаем полную информацию о домашнем задании из базы
        homework = db.get_homework_by_group_and_date(group_id, date_str)
        
        if not homework:
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_DOWNLOAD", "FAILED", 
                            f"Homework not found for group_id: {group_id}, date: {date_str}")
            
            await message.answer("❌ Домашнее задание не найдено!")
            return
        
        homework_id, file_path, file_type_db, uploaded_by_db, created_at, file_name_db, comment_db = homework
        
        # Формируем подпись для файла
        caption = f"📚 <b>Домашнее задание</b>\n\n"
        caption += f"<b>Группа:</b> {group_name}\n"
        caption += f"<b>Дата:</b> {datetime.strptime(date_str, '%Y-%m-%d').strftime('%d.%m.%Y')}\n"
        caption += f"<b>Файл:</b> {file_name_db}\n"
        caption += f"<b>Загружено:</b> {uploaded_by_db}\n"
        
        if comment_db:
            caption += f"<b>Комментарий:</b> {comment_db}"
        
        # Отправляем файл
        try:
            if file_type_db == "photo":
                await message.answer_photo(
                    FSInputFile(file_path),
                    caption=caption,
                    parse_mode="HTML"
                )
            else:
                await message.answer_document(
                    FSInputFile(file_path, filename=file_name_db),
                    caption=caption,
                    parse_mode="HTML"
                )
            
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_DOWNLOAD", "SUCCESS", 
                            f"Group: {group_name}, Date: {datetime.strptime(date_str, '%Y-%m-%d').strftime('%d.%m.%Y')}, File: {file_name_db}")
            
            await message.answer("✅ Файл отправлен!")
            
        except Exception as e:
            log_user_activity(user_id, username, first_name, last_name, "HOMEWORK_DOWNLOAD", "FAILED", 
                            f"Send error: {str(e)}")
            
            await message.answer(f"❌ Ошибка при отправке файла: {str(e)}")
            logger.error(f"Ошибка отправки файла: {e}")
        
        await state.clear()
        
    except ValueError:
        await message.answer(
            "❌ <b>Неверный формат!</b>\n\n"
            "Введите число - номер домашнего задания.",
            parse_mode="HTML"
        )

# Старый обработчик удален - теперь используется ввод номера

# СИСТЕМА ПОМОЩИ
@dp.callback_query(F.data == "help")
async def help_command(callback: CallbackQuery):
    """Помощь по боту"""
    user_id = callback.from_user.id
    username = callback.from_user.username
    first_name = callback.from_user.first_name
    last_name = callback.from_user.last_name
    
    log_user_activity(user_id, username, first_name, last_name, "HELP_ACCESS", "SUCCESS")
    
    help_text = """
📚 <b>Помощь по боту</b>

<b>Для обычных пользователей:</b>
• Нажмите "Получить домашнее задание"
• Выберите свою группу
• Выберите дату
• Скачайте файл с заданием

<b>Для администраторов:</b>
• Управление группами
• Загрузка домашних заданий
• Просмотр статистики

<b>Поддерживаемые форматы файлов:</b>
• Фотографии (JPG, PNG)
• Документы (PDF, DOC, TXT)

<b>Если возникли проблемы:</b>
Обратитесь к администратору через кнопку "Поддержка"
"""
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="user_back")]
    ])
    
    await callback.message.edit_text(help_text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()

# НАВИГАЦИЯ
@dp.callback_query(F.data == "admin_back")
async def admin_back(callback: CallbackQuery, state: FSMContext):
    """Возврат в админ панель"""
    await state.clear()
    
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📚 Управление группами"), KeyboardButton(text="📝 Загрузить домашнее задание")],
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="⬅️ Главное меню")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )
    
    await callback.message.answer(
        "🔧 <b>Панель администратора</b>\n\n"
        "Выберите действие:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "admin_groups")
async def admin_groups_back(callback: CallbackQuery, state: FSMContext):
    """Возврат к управлению группами"""
    await state.clear()
    groups = db.get_all_groups()
    
    if not groups:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        await callback.message.edit_text(
            "📚 <b>Управление группами</b>\n\n"
            "Группы не найдены.",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    else:
        keyboard_buttons = []
        for group_id, name, description in groups:
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"📝 {name}", callback_data=f"edit_group_{group_id}")
            ])
        
        keyboard_buttons.extend([
            [InlineKeyboardButton(text="➕ Добавить группу", callback_data="add_group")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        groups_text = "\n".join([f"• {name}" for _, name, _ in groups])
        await callback.message.edit_text(
            f"📚 <b>Управление группами</b>\n\n"
            f"<b>Список групп:</b>\n{groups_text}",
            reply_markup=keyboard,
            parse_mode="HTML"
        )
    
    await callback.answer()

@dp.callback_query(F.data == "upload_homework")
async def upload_homework_back(callback: CallbackQuery, state: FSMContext):
    """Возврат к загрузке домашних заданий"""
    await state.clear()
    groups = db.get_all_groups()
    
    if not groups:
        await callback.message.edit_text(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Сначала добавьте группы в админ панели.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    keyboard_buttons = []
    for group_id, name, description in groups:
        keyboard_buttons.append([
            InlineKeyboardButton(text=f"📚 {name}", callback_data=f"upload_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        "📝 <b>Загрузка домашнего задания</b>\n\n"
        "Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "get_homework")
async def get_homework_back(callback: CallbackQuery, state: FSMContext):
    """Возврат к получению домашних заданий"""
    await state.clear()
    groups = db.get_all_groups()
    
    if not groups:
        await callback.message.edit_text(
            "❌ <b>Нет доступных групп</b>\n\n"
            "Группы пока не добавлены администратором.",
            parse_mode="HTML"
        )
        await callback.answer()
        return
    
    keyboard_buttons = []
    for group_id, name, description in groups:
        keyboard_buttons.append([
            InlineKeyboardButton(text=f"📚 {name}", callback_data=f"user_group_{group_id}")
        ])
    
    keyboard_buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="user_back")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    await callback.message.edit_text(
        "📚 <b>Получение домашнего задания</b>\n\n"
        "Выберите группу:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "user_back")
async def user_back(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню пользователя"""
    await state.clear()
    
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📚 Получить домашнее задание")],
            [KeyboardButton(text="❓ Помощь"), KeyboardButton(text="📞 Поддержка")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )
    
    await callback.message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Этот бот поможет вам получить домашние задания.\n\n"
        "Выберите действие:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await callback.answer()

# Обработчик отмены
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    """Отмена текущего действия"""
    await state.clear()
    await message.answer("❌ Действие отменено.")

async def main():
    """Основная функция запуска бота"""
    logger.info("Запуск бота...")
    
    # Инициализация админов
    for admin_username in ADMINS:
        db.add_admin(admin_username, 0)  # ID будет обновлен при первом запуске
    
    try:
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
