import os
import openai
import logging
import asyncio
import tempfile
from aiogram import Bot, Dispatcher, Router, types, F
from aiogram.filters import Command
from aiogram.enums import ContentType
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ASSISTANT_ID = os.getenv("ASSISTANT_ID")

# Проверяем, загрузились ли переменные
if not TELEGRAM_BOT_TOKEN or not OPENAI_API_KEY or not ASSISTANT_ID:
    raise ValueError("❌ Ошибка: Проверь .env файл, некоторые переменные не загружены!")

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # Вывод в консоль
    ]
)

# Константы для аудио
MAX_AUDIO_SECONDS = 180  # Максимальная длительность аудио в секундах
MAX_FILE_SIZE_MB = 25    # Максимальный размер файла для OpenAI (в мегабайтах)
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024  # Максимальный размер в байтах

# Создаем объекты бота, диспетчера и роутера
bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()
router = Router()

# Хранение `thread_id` пользователей (контекст диалога)
user_threads = {}

def check_audio_duration(audio_obj):
    """Проверяет длительность аудио-сообщения."""
    duration = getattr(audio_obj, 'duration', None)
    if duration and duration > MAX_AUDIO_SECONDS:
        return False, f"⚠️ Аудио длиннее {MAX_AUDIO_SECONDS // 60} минут. Пожалуйста, разделите его на части."
    return True, None

async def get_or_create_thread(user_id):
    """Получает или создает новый thread_id для пользователя."""
    if user_id in user_threads:
        return user_threads[user_id]

    # Создаем новый поток БЕЗ project_id
    thread = openai.beta.threads.create()
    thread_id = thread.id  # ✅ Исправлено (ранее было thread["id"])

    user_threads[user_id] = thread_id
    return thread_id

async def download_audio_file(audio_file):
    """Скачивает аудио-файл во временную папку с правильным расширением."""
    tmp_file_path = None
    try:
        # Определяем расширение файла на основе типа
        file_extension = ".ogg"  # По умолчанию Telegram voice
        
        # Если это audio (не voice), может быть другой формат
        if hasattr(audio_file, 'mime_type'):
            if 'mp3' in audio_file.mime_type:
                file_extension = ".mp3"
            elif 'wav' in audio_file.mime_type:
                file_extension = ".wav"
            elif 'ogg' in audio_file.mime_type or 'opus' in audio_file.mime_type:
                file_extension = ".ogg"
        
        # Создаем временный файл с правильным расширением
        with tempfile.NamedTemporaryFile(suffix=file_extension, delete=False) as tmp_file:
            tmp_file_path = tmp_file.name
            
        # Проверяем, что file_path существует
        if not audio_file.file_path:
            raise ValueError("Файл не содержит корректного пути для скачивания")
            
        # Скачиваем файл
        await bot.download_file(audio_file.file_path, tmp_file_path)
        
        # Проверяем, что файл был скачан
        if not os.path.exists(tmp_file_path) or os.path.getsize(tmp_file_path) == 0:
            raise ValueError("Скачанный файл пуст или не существует")
            
        logging.info(f"Аудио-файл успешно скачан: {tmp_file_path} ({os.path.getsize(tmp_file_path)} байт)")
        return tmp_file_path
        
    except Exception as e:
        # Если произошла ошибка, удаляем временный файл
        if tmp_file_path and os.path.exists(tmp_file_path):
            try:
                os.remove(tmp_file_path)
            except OSError:
                pass
        
        logging.error(f"Ошибка скачивания аудио: {type(e).__name__}: {e}")
        raise RuntimeError(f"Не удалось скачать аудио-файл: {e}") from e

async def transcribe_audio(file_path):
    """Транскрибирует аудио-файл через OpenAI Whisper."""
    try:
        # Проверяем, что файл существует и не пуст
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Аудио-файл не найден: {file_path}")
            
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            raise ValueError("Аудио-файл пуст")
            
        # Проверяем максимальный размер файла (25MB для OpenAI)
        if file_size > MAX_FILE_SIZE_BYTES:
            size_mb = file_size // (1024*1024)
            raise ValueError(f"Файл слишком большой: {size_mb}MB (максимум {MAX_FILE_SIZE_MB}MB)")
        
        logging.info(f"Начинаем транскрипцию файла: {file_path} ({file_size} байт)")
        
        # Создаем OpenAI клиент для транскрипции
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        
        # Открываем файл и отправляем на транскрипцию
        with open(file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",      # Модель Whisper
                file=audio_file,        # Аудио-файл
                language="ru",          # Язык по умолчанию - русский
                response_format="text"  # Возвращаем просто текст
            )
        
        # Проверяем результат транскрипции
        if not transcript or not transcript.strip():
            raise ValueError("Транскрипция вернула пустой результат")
            
        logging.info(f"Транскрипция завершена успешно. Длина текста: {len(transcript)} символов")
        return transcript.strip()  # Убираем лишние пробелы
        
    except openai.OpenAIError as e:
        # Специфичные ошибки OpenAI API
        logging.error(f"Ошибка OpenAI API при транскрипции: {type(e).__name__}: {e}")
        raise RuntimeError(f"Сервис транскрипции недоступен: {e}") from e
    except (FileNotFoundError, ValueError) as e:
        # Ошибки файлов и валидации
        logging.error(f"Ошибка файла при транскрипции: {e}")
        raise
    except Exception as e:
        # Все остальные ошибки
        logging.error(f"Неожиданная ошибка при транскрипции: {type(e).__name__}: {e}")
        raise RuntimeError(f"Не удалось транскрибировать аудио: {e}") from e

async def chat_with_assistant(user_id, user_message):
    """Отправляет сообщение ассистенту и получает ответ."""
    thread_id = await get_or_create_thread(user_id)

    # Отправляем сообщение в поток
    openai.beta.threads.messages.create(
        thread_id=thread_id,
        role="user",
        content=user_message
    )

    # Запускаем ассистента
    run = openai.beta.threads.runs.create(
        thread_id=thread_id,
        assistant_id=ASSISTANT_ID
    )

    # Ждем завершения обработки с таймаутом
    max_attempts = 60  # Максимум 60 попыток (2 минуты)
    attempt = 0
    while attempt < max_attempts:
        run_status = openai.beta.threads.runs.retrieve(
            thread_id=thread_id,
            run_id=run.id
        )
        if run_status.status in ["completed", "failed", "cancelled", "expired"]:
            break
        
        # Пауза между проверками (2 секунды)
        await asyncio.sleep(2)
        attempt += 1
    
    # Проверка таймаута
    if attempt >= max_attempts:
        logging.error(f"Timeout: Assistant не ответил за {max_attempts * 2} секунд")
        return "⏱️ Извините, обработка запроса заняла слишком много времени. Попробуйте упростить запрос или повторите позже."

    # Получаем ответ от ассистента
    messages = openai.beta.threads.messages.list(thread_id=thread_id)

    if messages and len(messages.data) > 0:  # ✅ Исправлено
        return messages.data[0].content[0].text.value  # ✅ Исправлено

    return "Ошибка: не удалось получить ответ от ассистента."

@router.message(Command("start"))
async def start_command(message: types.Message):
    """Приветственное сообщение при старте."""
    await message.answer("👋 Привет! Я готов переделать твое голосовое сообщение в продажный текст 🚀\n\n🎤 Отправь мне голосовое сообщение или 📝 текст — и получи убедительный продающий контент!\n\nГотов творить продажи! 💰")

@router.message(Command("reset"))
async def reset_command(message: types.Message):
    """Сброс треда и получение новых инструкций от ассистента."""
    user_id = message.from_user.id
    username = message.from_user.username or f"user_{user_id}"
    
    try:
        # Удаляем старый тред пользователя
        if user_id in user_threads:
            old_thread_id = user_threads[user_id]
            logging.info(f"🔄 Сброс треда для пользователя {username}: удаляем {old_thread_id}")
            del user_threads[user_id]
        
        # Создаем новый тред (функция get_or_create_thread создаст новый)
        new_thread_id = await get_or_create_thread(user_id)
        logging.info(f"✨ Создан новый тред для пользователя {username}: {new_thread_id}")
        
        await message.answer("🔄 Готово! Я обновил свои инструкции и готов к работе с новыми настройками ассистента!\n\n✨ Контекст диалога сброшен — можешь начинать заново!")
        
    except Exception as e:
        logging.error(f"Ошибка при сбросе треда для пользователя {username}: {e}")
        await message.answer("❌ Произошла ошибка при сбросе. Попробуйте ещё раз.")

@router.message(Command("help"))
async def help_command(message: types.Message):
    """Показать список доступных команд."""
    help_text = """
🤖 **Команды бота:**

📝 **Основные функции:**
• Отправь текст — получи продающий контент
• Отправь голосовое — автоматическая транскрипция + обработка

🎛️ **Управление:**
• `/start` — приветствие и инструкции
• `/reset` — сброс контекста и обновление промта ассистента
• `/help` — это сообщение

⚙️ **Поддерживаемые форматы аудио:**
• 🎤 Голосовые сообщения Telegram
• 🎵 MP3, WAV, OGG/OPUS файлы
• ⏱️ Максимум 3 минуты

💡 **Совет:** Используй `/reset` после изменения промта в OpenAI Assistant!
    """
    await message.answer(help_text)

def cleanup_temp_file(file_path):
    """Безопасное удаление временного файла."""
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
            logging.info(f"Временный файл удален: {file_path}")
        except OSError as e:
            logging.warning(f"Не удалось удалить временный файл {file_path}: {e}")

@router.message(F.content_type.in_([ContentType.VOICE, ContentType.AUDIO]))
async def handle_voice_message(message: types.Message):
    """Обрабатывает голосовые и аудио сообщения."""
    user_id = message.from_user.id
    username = message.from_user.username or f"user_{user_id}"
    local_file_path = None
    
    logging.info(f"🎤 Получено голосовое сообщение от пользователя {username} (ID: {user_id})")
    
    try:
        # Определяем тип медиа (voice или audio)
        media = message.voice or message.audio
        if not media:
            await message.reply("❌ Не удалось получить аудио-файл.")
            return
        
        # Проверяем длительность аудио
        is_valid, error_msg = check_audio_duration(media)
        if not is_valid:
            await message.reply(error_msg)
            return
        
        # Получаем информацию о файле
        try:
            file_info = await bot.get_file(media.file_id)
        except Exception as e:
            logging.error(f"Не удалось получить информацию о файле: {e}")
            await message.reply("❌ Не удалось получить файл. Попробуйте ещё раз.")
            return
        
        # Скачиваем файл во временную папку
        try:
            local_file_path = await download_audio_file(file_info)
        except RuntimeError as e:
            await message.reply(f"❌ Ошибка при скачивании: {e}")
            return
        except Exception as e:
            logging.error(f"Неожиданная ошибка при скачивании: {e}")
            await message.reply("❌ Не удалось скачать аудио-файл.")
            return
        
        # Транскрибируем аудио в текст
        try:
            transcribed_text = await transcribe_audio(local_file_path)
        except RuntimeError as e:
            await message.reply(f"❌ Ошибка транскрипции: {e}")
            return
        except Exception as e:
            logging.error(f"Неожиданная ошибка при транскрипции: {e}")
            await message.reply("❌ Не удалось распознать речь в аудио.")
            return
        
        # Отправляем транскрибированный текст ассистенту
        try:
            logging.info(f"📝 Отправляем транскрибированный текст ассистенту (длина: {len(transcribed_text)} символов)")
            response = await chat_with_assistant(user_id, transcribed_text)
            await message.reply(response)
            logging.info(f"✅ Успешно обработано голосовое сообщение для пользователя {username}")
        except Exception as e:
            logging.error(f"Ошибка при обращении к ассистенту: {e}")
            await message.reply("❌ Ошибка при обработке запроса. Попробуйте ещё раз.")
            
    except Exception as e:
        # Глобальная обработка непредвиденных ошибок
        logging.error(f"Критическая ошибка в handle_voice_message: {type(e).__name__}: {e}")
        await message.reply("❌ Произошла системная ошибка. Попробуйте позже или отправьте текстовое сообщение.")
        
    finally:
        # Всегда очищаем временный файл
        cleanup_temp_file(local_file_path)

@router.message()
async def handle_message(message: types.Message):
    """Обрабатывает входящее текстовое сообщение пользователя."""
    user_id = message.from_user.id
    user_input = message.text

    response = await chat_with_assistant(user_id, user_input)
    await message.reply(response)

async def main():
    """Запуск бота (aiogram 3.x)"""
    dp.include_router(router)  # Подключаем router
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())  # Новый формат запуска для aiogram 3.x