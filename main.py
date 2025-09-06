# Импорт стандартных библиотек
import os
import logging
import asyncio
import sys

# Импорт библиотеки для работы с переменными окружения
from dotenv import load_dotenv

# Импорт библиотек для асинхронных HTTP-запросов
import aiohttp
from asyncio_throttle import Throttler

# Настраиваем логирование ПЕРЕД всеми импортами
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Импорт компонентов aiogram для работы с Telegram Bot API
from aiogram import Bot, Dispatcher, F
from aiogram.fsm.context import FSMContext
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BotCommand


# Загрузка токена из файла .env
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Проверка наличия токена
if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не найден в переменных окружения")

# Инициализация бота и диспетчера
bot = Bot(token=TOKEN)
dp = Dispatcher()

# Инициализация throttler для ограничения частоты запросов (1 запрос в секунду)
throttler = Throttler(rate_limit=1, period=1.0)

# Заголовки для HTTP-запросов к внешнему API
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/114.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

async def get_answer(session: aiohttp.ClientSession, headers: dict):
    """
    Получает случайный ответ YES/NO с изображением от внешнего API.
    
    Args:
        session (aiohttp.ClientSession): Сессия для HTTP-запросов
        headers (dict): HTTP-заголовки для запроса
        
    Returns:
        dict: Словарь с ключами 'answer' и 'image', или None в случае ошибки
    """
    url = "https://yesno.wtf/api"
    try:
        async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
            if response.status == 200:
                return await response.json()
            else:
                logging.error(f"Ошибка API: статус код {response.status}")
                return None
    except aiohttp.ClientError as e:
        logging.error(f"Ошибка при запросе к API: {e}")
        return None
    except asyncio.TimeoutError:
        logging.error("Таймаут при запросе к API")
        return None

# Обработчик команды /start
@dp.message(CommandStart())
async def start_command(message: Message, state: FSMContext):
    """
    Обрабатывает команду /start.
    Отправляет приветственное сообщение с инструкциями по использованию бота.
    """
    # Отправляем приветственное сообщение
    await message.answer(
        f'''Привет, {message.from_user.username}!
Добро пожаловать в бот, который отвечает YES/NO GIF-анимациями на любое сообщение 
Задай любой вопрос, и я отвечу анимированной картинкой - YES/NO''',
    )

# Обработчик команды /help
@dp.message(Command("help"))
async def help_command(message: Message):
    """
    Обрабатывает команду /help.
    Отправляет справочную информацию о боте.
    """
    await message.answer('''Я бот для демонстрации работы с внешним API.
Для начала работы, пожалуйста, введите команду /start.''')

# Обработчик всех текстовых сообщений (кроме команд)
@dp.message()
async def get_answer_command(message: Message):
    """
    Обрабатывает любое текстовое сообщение пользователя.
    Отправляет случайную GIF-анимацию YES/NO в ответ на вопрос.
    """
    # Применяем throttling для ограничения частоты запросов
    async with throttler:
        # Создаем HTTP-сессию для запроса
        async with aiohttp.ClientSession() as session:
            # Получаем ответ от внешнего API
            answer = await get_answer(session, HEADERS)
            
            if answer:
                # Отправляем GIF-анимацию с подписью
                await message.answer_animation(answer['image'], caption=answer['answer'])
            else:
                # В случае ошибки отправляем текстовое сообщение
                await message.answer(
                    "Извините, произошла ошибка при получении ответа. Попробуйте позже."
                )



# Обработчик запуска бота
@dp.startup()
async def on_startup(bot: Bot):
    """
    Обработчик события запуска бота.
    Устанавливает меню команд для бота.
    """
    # Устанавливаем меню команд, которое будет отображаться в интерфейсе Telegram
    await bot.set_my_commands([
        BotCommand(command="start", description="Начать работу с ботом"),
        BotCommand(command="help", description="Справка"),
    ])

# Основная функция для запуска бота
async def main():
    """
    Основная асинхронная функция для запуска бота.
    Обрабатывает исключения и корректно закрывает соединения.
    """
    try:
        # Запускаем polling с таймаутом 30 секунд
        await dp.start_polling(bot, polling_timeout=30)
    except Exception as e:
        logging.error(f"Ошибка при запуске бота: {e}")
        # Закрываем соединение с ботом при ошибке
        await bot.close()


# Точка входа в программу
if __name__ == "__main__":
    """
    Точка входа в программу.
    Запускает бота и обрабатывает прерывания.
    """
    logging.info("Бот запущен!")
    try:
        # Запускаем асинхронную функцию main()
        asyncio.run(main())
    except KeyboardInterrupt:
        # Обрабатываем прерывание клавиатурой (Ctrl+C)
        logging.info("Бот остановлен пользователем!")
        asyncio.run(bot.close())
        sys.exit()