import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from config import BOT_TOKEN
from handlers import router





# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

import os
from aiohttp import web

# --- НАЧАЛО ВСТАВКИ фейк render ---
async def keep_alive(request):
    return web.Response(text="Bot is alive")

async def start_render_server():
    app = web.Application()
    app.router.add_get('/', keep_alive)
    runner = web.AppRunner(app)
    await runner.setup()
    # Render обязательно требует слушать этот порт
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
# --- КОНЕЦ ВСТАВКИ ---



async def main():
    """Основная функция запуска бота"""
    # Проверяем наличие токена
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не найден! Проверьте файл .env")
        return
    
    # Создаем экземпляры бота и диспетчера
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    
    # Подключаем роутеры
    dp.include_router(router)
    
    # Устанавливаем меню команд при запуске
    commands = [
        {"command": "start", "description": "🚀 Запустить бота и показать главное меню"},
        {"command": "help", "description": "❓ Показать справку по командам"},
        {"command": "add", "description": "➕ Добавить новый пост"},
        {"command": "view", "description": "👀 Просмотреть случайный пост"}
    ]
    await bot.set_my_commands(commands)
    
    try:
        logger.info("Бот запускается...")
        await start_render_server()  # Запуск фейкового сервера для Render
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()

if __name__ == '__main__':
    asyncio.run(main())
