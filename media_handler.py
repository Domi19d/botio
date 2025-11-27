import os
import aiofiles
from aiogram.types import Message, PhotoSize, Video
from config import MEDIA_FOLDER
from typing import List, Tuple
import re

class MediaHandler:
    def __init__(self):
        # Создаем папку media если её нет
        if not os.path.exists(MEDIA_FOLDER):
            os.makedirs(MEDIA_FOLDER)
    
    def sanitize_folder_name(self, title: str) -> str:
        """Очистить название папки от недопустимых символов"""
        # Удаляем недопустимые символы для имен папок
        sanitized = re.sub(r'[<>:"/\\|?*]', '', title)
        # Удаляем лишние пробелы
        sanitized = sanitized.strip()
        # Заменяем пробелы на подчеркивания
        sanitized = sanitized.replace(' ', '_')
        return sanitized
    
    async def create_post_folder(self, title: str) -> str:
        """Создать папку для поста"""
        folder_name = self.sanitize_folder_name(title)
        folder_path = os.path.join(MEDIA_FOLDER, folder_name)
        
        # Если папка уже существует, добавляем номер
        counter = 1
        original_path = folder_path
        while os.path.exists(folder_path):
            folder_path = f"{original_path}_{counter}"
            counter += 1
        
        os.makedirs(folder_path, exist_ok=True)
        return folder_path
    
    async def save_photo(self, photo: PhotoSize, folder_path: str, bot, filename: str = None) -> str:
        """Сохранить фотографию"""
        if not filename:
            filename = f"photo_{photo.file_id}.jpg"
        
        file_path = os.path.join(folder_path, filename)
        
        # Получаем файл от Telegram через бота
        file = await bot.get_file(photo.file_id)
        await bot.download_file(file.file_path, file_path)
        
        return file_path
    
    async def save_video(self, video: Video, folder_path: str, bot, filename: str = None) -> str:
        """Сохранить видео"""
        if not filename:
            filename = f"video_{video.file_id}.mp4"
        
        file_path = os.path.join(folder_path, filename)
        
        # Получаем файл от Telegram через бота
        file = await bot.get_file(video.file_id)
        await bot.download_file(file.file_path, file_path)
        
        return file_path
    
    async def save_media_from_message(self, message: Message, folder_path: str, bot) -> List[str]:
        """Сохранить все медиафайлы из сообщения"""
        saved_files = []
        
        # Получаем количество файлов в папке безопасно
        try:
            existing_files = len(os.listdir(folder_path))
        except (OSError, FileNotFoundError):
            existing_files = 0
        
        if message.photo:
            # Сохраняем фото в максимальном разрешении
            photo = message.photo[-1]  # Берем фото в наивысшем разрешении
            filename = f"photo_{existing_files + 1}.jpg"
            file_path = await self.save_photo(photo, folder_path, bot, filename)
            saved_files.append(file_path)
        
        elif message.video:
            filename = f"video_{existing_files + 1}.mp4"
            file_path = await self.save_video(message.video, folder_path, bot, filename)
            saved_files.append(file_path)
        
        return saved_files
    
    def get_media_files_from_folder(self, folder_path: str) -> List[str]:
        """Получить список всех медиафайлов из папки"""
        if not os.path.exists(folder_path):
            return []
        
        media_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.mp4', '.avi', '.mov', '.webm'}
        media_files = []
        
        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            if os.path.isfile(file_path):
                _, ext = os.path.splitext(filename.lower())
                if ext in media_extensions:
                    media_files.append(file_path)
        
        return sorted(media_files)
