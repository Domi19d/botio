from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, InputMediaPhoto, InputMediaVideo, ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import DatabaseManager
from media_handler import MediaHandler
import os
import logging
import asyncio
from typing import List

logger = logging.getLogger(__name__)

# Состояния для FSM
class PostStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_media = State()
    waiting_for_text = State()

# Инициализация
router = Router()
db = DatabaseManager()
media_handler = MediaHandler()

# Кнопки главного меню
def get_main_menu():
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить шлюху", callback_data="add_post")],
        [InlineKeyboardButton(text="👀 Смотреть шлюх", callback_data="view_posts")]
    ])
    return keyboard

# Клавиатура для загрузки медиа
def get_media_upload_keyboard():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Готово")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return keyboard

# Кнопки оценок
def get_rating_keyboard(post_id: int, ratings: dict, user_rating: str = None, current_media_index: int = 0, total_media: int = 1):
    keyboard_buttons = []
    
    # Кнопки оценок
    keyboard_buttons.append([
        InlineKeyboardButton(
            text=f"🍌 {ratings.get('🍌', 0)}", 
            callback_data=f"rate_{post_id}_🍌"
        ),
        InlineKeyboardButton(
            text=f"🤑 {ratings.get('🤑', 0)}", 
            callback_data=f"rate_{post_id}_🤑"
        ),
        InlineKeyboardButton(
            text=f"🤮 {ratings.get('🤮', 0)}", 
            callback_data=f"rate_{post_id}_🤮"
        )
    ])
    
    # Кнопки навигации по медиа (показываем всегда, если больше 1 файла)
    if total_media > 1:
        nav_buttons = []
        if current_media_index > 0:
            nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"nav_{post_id}_{current_media_index - 1}"))
        
        nav_buttons.append(InlineKeyboardButton(text=f"{current_media_index + 1}/{total_media}", callback_data="noop"))
        
        if current_media_index < total_media - 1:
            nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"nav_{post_id}_{current_media_index + 1}"))
        
        keyboard_buttons.append(nav_buttons)
    
    # Кнопка случайного поста
    keyboard_buttons.append([InlineKeyboardButton(text="🔄 Случайная тварь", callback_data="view_posts")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    return keyboard

@router.message(Command("start"))
async def cmd_start(message: Message, bot):
    """Обработчик команды /start"""
    # Устанавливаем меню команд
    commands = [
        {"command": "start", "description": "🚀 Запустить бота и показать главное меню"},
        {"command": "help", "description": "❓ Что означают оценки"},
        {"command": "add", "description": "➕ Добавить новый пост"},
        {"command": "view", "description": "👀 Просмотреть случайную тварь"}
    ]
    
    await bot.set_my_commands(commands)
    
    await message.answer(
        "👋 Добро пожаловать в бот для постов!\n\n"
        "Выберите действие:",
        reply_markup=get_main_menu()
    )

@router.callback_query(F.data == "add_post")
async def start_add_post(callback: CallbackQuery, state: FSMContext):
    """Начать процесс добавления поста"""
    await callback.message.edit_text(
        "📝 Введите заголовок поста (имя и фамилию):"
    )
    await state.set_state(PostStates.waiting_for_title)
    await callback.answer()

@router.message(PostStates.waiting_for_title)
async def process_title(message: Message, state: FSMContext):
    """Обработать заголовок поста"""
    title = message.text.strip()
    
    if len(title) < 2:
        await message.answer("❌ Заголовок должен содержать минимум 2 символа. Попробуйте еще раз:")
        return
    
    # Создаем папку для поста
    folder_path = await media_handler.create_post_folder(title)
    
    await state.update_data(title=title, folder_path=folder_path, media_files=[])
    
    await message.answer(
        f"✅ Заголовок сохранен: {title}\n\n"
        f"📸 Теперь отправьте фотографии или видео для этого поста.\n"
        f"Можете отправить несколько файлов подряд.\n"
        f"Когда закончите, нажмите кнопку 'Готово'",
        reply_markup=get_media_upload_keyboard()
    )
    
    await state.set_state(PostStates.waiting_for_media)

@router.message(PostStates.waiting_for_media, F.photo | F.video)
async def process_media(message: Message, state: FSMContext, bot):
    """Обработать медиафайлы"""
    data = await state.get_data()
    folder_path = data['folder_path']
    
    # Проверяем, является ли это частью медиагруппы
    if message.media_group_id:
        # Если это медиагруппа, ждем все сообщения группы
        media_group_data = data.get('media_group_data', {})
        if message.media_group_id not in media_group_data:
            media_group_data[message.media_group_id] = []
        
        media_group_data[message.media_group_id].append(message)
        await state.update_data(media_group_data=media_group_data)
        
        # Отправляем подтверждение только для первого сообщения в группе
        if len(media_group_data[message.media_group_id]) == 1:
            file_type = "фото" if message.photo else "видео"
            await message.answer(f"✅ {file_type} получено! Обрабатываю группу...", reply_markup=get_media_upload_keyboard())
            
            # Запускаем отложенную обработку группы
            asyncio.create_task(process_media_group_delayed(message, state, bot))
    else:
        # Обычное сообщение с одним медиафайлом
        saved_files = await media_handler.save_media_from_message(message, folder_path, bot)
        
        # Обновляем список файлов
        current_files = data.get('media_files', [])
        current_files.extend(saved_files)
        await state.update_data(media_files=current_files)
        
        file_type = "фото" if message.photo else "видео"
        await message.answer(f"✅ {file_type} сохранено! Отправьте еще файлы или нажмите кнопку 'Готово' для завершения.", reply_markup=get_media_upload_keyboard())

# Обработчик медиагрупп с задержкой
async def process_media_group_delayed(message: Message, state: FSMContext, bot):
    """Обработать медиагруппу с задержкой"""
    await asyncio.sleep(2)  # Ждем 2 секунды для получения всех сообщений группы
    
    data = await state.get_data()
    folder_path = data['folder_path']
    media_group_data = data.get('media_group_data', {})
    
    if message.media_group_id in media_group_data:
        # Обрабатываем все сообщения группы
        for group_message in media_group_data[message.media_group_id]:
            saved_files = await media_handler.save_media_from_message(group_message, folder_path, bot)
            current_files = data.get('media_files', [])
            current_files.extend(saved_files)
            await state.update_data(media_files=current_files)
        
        # Удаляем обработанную группу
        del media_group_data[message.media_group_id]
        await state.update_data(media_group_data=media_group_data)
        
        # Отправляем подтверждение
        file_type = "фото" if message.photo else "видео"
        await message.answer(f"✅ {file_type} группа сохранена! Отправьте еще файлы или нажмите кнопку 'Готово' для завершения.", reply_markup=get_media_upload_keyboard())

@router.message(PostStates.waiting_for_media, F.text == "✅ Готово")
async def finish_media_upload(message: Message, state: FSMContext, bot):
    """Завершить загрузку медиафайлов"""
    data = await state.get_data()
    folder_path = data['folder_path']
    media_files = data.get('media_files', [])
    media_group_data = data.get('media_group_data', {})
    
    # Обрабатываем все накопленные медиагруппы
    for group_id, group_messages in media_group_data.items():
        for group_message in group_messages:
            saved_files = await media_handler.save_media_from_message(group_message, folder_path, bot)
            media_files.extend(saved_files)
    
    if not media_files:
        await message.answer("❌ Вы не отправили ни одного медиафайла. Отправьте фото или видео:", reply_markup=get_media_upload_keyboard())
        return
    
    # Очищаем данные медиагрупп
    await state.update_data(media_group_data={}, media_files=media_files)
    
    await message.answer(
        f"✅ Загружено {len(media_files)} медиафайлов.\n\n"
        f"📝 Теперь введите текст поста (описание):",
        reply_markup=None  # Убираем клавиатуру
    )
    
    await state.set_state(PostStates.waiting_for_text)

@router.message(PostStates.waiting_for_media)
async def invalid_media_message(message: Message):
    """Обработчик некорректных сообщений при загрузке медиа"""
    await message.answer(
        "❌ Пожалуйста, отправьте фотографию или видео, либо нажмите кнопку 'Готово' для завершения загрузки.",
        reply_markup=get_media_upload_keyboard()
    )

@router.message(PostStates.waiting_for_text)
async def process_text(message: Message, state: FSMContext):
    """Обработать текст поста"""
    text = message.text.strip()
    
    if len(text) < 5:
        await message.answer("❌ Текст поста должен содержать минимум 5 символов. Попробуйте еще раз:")
        return
    
    data = await state.get_data()
    title = data['title']
    folder_path = data['folder_path']
    media_files = data['media_files']
    
    # Сохраняем пост в базу данных
    post = await db.create_post(title, text, folder_path, message.from_user.id)
    
    if post:
        await message.answer(
            f"🎉 Пост успешно добавлен!\n\n"
            f"📝 Заголовок: {title}\n"
            f"📁 Медиафайлов: {len(media_files)}\n"
            f"📄 Текст: {text[:100]}{'...' if len(text) > 100 else ''}\n\n"
            f"Выберите действие:",
            reply_markup=get_main_menu()
        )
    else:
        await message.answer(
            "❌ Ошибка при сохранении поста. Попробуйте еще раз.",
            reply_markup=get_main_menu()
        )
    
    await state.clear()

@router.callback_query(F.data == "view_posts")
async def show_random_post(callback: CallbackQuery):
    """Показать случайный пост"""
    post = await db.get_random_post()
    
    if not post:
        await callback.message.edit_text(
            "😔 Пока нет постов в базе данных.\n\nВыберите действие:",
            reply_markup=get_main_menu()
        )
        await callback.answer()
        return
    
    # Получаем медиафайлы из папки
    media_files = media_handler.get_media_files_from_folder(post['media_path'])
    
    if not media_files:
        await callback.message.edit_text(
            f"❌ Ошибка: медиафайлы для поста не найдены.\n\n"
            f"Выберите действие:",
            reply_markup=get_main_menu()
        )
        await callback.answer()
        return
    
    # Показываем первый медиафайл
    await show_media_at_index(callback, post, media_files, 0)
    await callback.answer()

async def show_media_at_index(callback: CallbackQuery, post: dict, media_files: list, index: int):
    """Показать медиафайл по индексу"""
    if index < 0 or index >= len(media_files):
        return
    
    file_path = media_files[index]
    _, ext = os.path.splitext(file_path.lower())
    
    # Получаем статистику оценок
    ratings = await db.get_post_ratings(post['id'])
    user_rating = await db.get_user_rating_for_post(post['id'], callback.from_user.id)
    
    caption = f"📝 {post['title']}\n\n{post['text']}"
    keyboard = get_rating_keyboard(post['id'], ratings, user_rating, index, len(media_files))
    
    try:
        if ext in ['.jpg', '.jpeg', '.png', '.gif']:
            photo_file = FSInputFile(file_path)
            await callback.message.edit_media(
                media=InputMediaPhoto(media=photo_file, caption=caption),
                reply_markup=keyboard
            )
        else:
            video_file = FSInputFile(file_path)
            await callback.message.edit_media(
                media=InputMediaVideo(media=video_file, caption=caption),
                reply_markup=keyboard
            )
    except Exception as e:
        logger.error(f"Failed to update media: {e}")
        # Если не удалось обновить, отправляем новое сообщение
        if ext in ['.jpg', '.jpeg', '.png', '.gif']:
            photo_file = FSInputFile(file_path)
            await callback.message.answer_photo(
                photo=photo_file,
                caption=caption,
                reply_markup=keyboard
            )
        else:
            video_file = FSInputFile(file_path)
            await callback.message.answer_video(
                video=video_file,
                caption=caption,
                reply_markup=keyboard
            )

@router.callback_query(F.data.startswith("nav_"))
async def handle_media_navigation(callback: CallbackQuery):
    """Обработать навигацию по медиафайлам"""
    try:
        # Парсим callback_data: nav_POSTID_INDEX
        parts = callback.data.split('_')
        if len(parts) != 3:
            await callback.answer("❌ Ошибка в данных")
            return
        
        post_id = int(parts[1])
        media_index = int(parts[2])
        
        # Получаем пост из базы данных
        post = await db.get_post_by_id(post_id)
        if not post:
            await callback.answer("❌ Пост не найден")
            return
        
        # Получаем медиафайлы из папки
        media_files = media_handler.get_media_files_from_folder(post['media_path'])
        
        if not media_files or media_index >= len(media_files):
            await callback.answer("❌ Медиафайл не найден")
            return
        
        # Показываем медиафайл по индексу
        await show_media_at_index(callback, post, media_files, media_index)
        await callback.answer()
        
    except Exception as e:
        logger.error(f"Error handling media navigation: {e}")
        await callback.answer("❌ Ошибка при навигации")

@router.callback_query(F.data == "noop")
async def handle_noop(callback: CallbackQuery):
    """Обработчик для кнопок без действия"""
    await callback.answer()

@router.callback_query(F.data.startswith("rate_"))
async def handle_rating(callback: CallbackQuery):
    """Обработать оценку поста"""
    try:
        # Парсим callback_data: rate_POSTID_RATING
        parts = callback.data.split('_')
        if len(parts) != 3:
            await callback.answer("❌ Ошибка в данных")
            return
        
        post_id = int(parts[1])
        rating = parts[2]
        
        # Добавляем оценку в базу данных
        success = await db.add_rating(post_id, callback.from_user.id, rating)
        
        if success:
            # Получаем обновленную статистику
            ratings = await db.get_post_ratings(post_id)
            user_rating = await db.get_user_rating_for_post(post_id, callback.from_user.id)
            
            # Получаем пост и медиафайлы для определения текущего индекса
            post = await db.get_post_by_id(post_id)
            if post:
                media_files = media_handler.get_media_files_from_folder(post['media_path'])
                
                # Определяем текущий индекс из существующей клавиатуры
                current_index = 0
                if callback.message.reply_markup and len(media_files) > 1:
                    # Ищем кнопку с номером страницы (например, "1/5")
                    for row in callback.message.reply_markup.inline_keyboard:
                        for button in row:
                            if button.text and "/" in button.text and button.callback_data == "noop":
                                # Ищем кнопку вида "1/5" для определения текущего индекса
                                try:
                                    current_index = int(button.text.split('/')[0]) - 1
                                    break
                                except (ValueError, IndexError):
                                    pass
                        if current_index != 0:  # Если нашли индекс, выходим из цикла
                            break
                
                # Обновляем только кнопки оценок, сохраняя текущий медиафайл
                await callback.message.edit_reply_markup(
                    reply_markup=get_rating_keyboard(post_id, ratings, user_rating, current_index, len(media_files))
                )
            else:
                # Если не удалось получить пост, используем старую логику
                await callback.message.edit_reply_markup(
                    reply_markup=get_rating_keyboard(post_id, ratings, user_rating)
                )
            
            await callback.answer(f"✅ Оценка {rating} поставлена!")
        else:
            await callback.answer("❌ Ошибка при сохранении оценки")
    
    except Exception as e:
        await callback.answer("❌ Ошибка при обработке оценки")
        print(f"Error handling rating: {e}")

@router.message(Command("help"))
async def cmd_help(message: Message):
    """Обработчик команды /help"""
    help_text = """

**Оценки:**
🍌 - Ебал бы каждый день
🤑 - Сделал б секс рабыню для заработка  
🤮 - Уродка
    """
    
    await message.answer(help_text, reply_markup=get_main_menu())

@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext):
    """Обработчик команды /add"""
    await message.answer(
        "📝 Введите заголовок поста (имя и фамилию):"
    )
    await state.set_state(PostStates.waiting_for_title)

@router.message(Command("view"))
async def cmd_view(message: Message):
    """Обработчик команды /view"""
    # Создаем фиктивный callback для переиспользования логики
    class MockCallback:
        def __init__(self, message):
            self.message = message
            self.from_user = message.from_user
    
    mock_callback = MockCallback(message)
    await show_random_post(mock_callback)

@router.message()
async def handle_other_messages(message: Message):
    """Обработчик всех остальных сообщений"""
    await message.answer(
        "🤔 Не понимаю эту команду.\n\n"
        "Используйте кнопки меню или команду /start",
        reply_markup=get_main_menu()
    )
