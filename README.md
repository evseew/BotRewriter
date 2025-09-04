# 🎤 Voice-to-Sales Bot

Telegram-бот для преобразования голосовых сообщений в продающие тексты с использованием OpenAI Assistant и Whisper.

## 🚀 Возможности

- **📝 Текстовые сообщения** — обработка обычного текста
- **🎤 Голосовые сообщения** — автоматическая транскрипция и обработка
- **🎵 Аудио-файлы** — поддержка MP3, WAV, OGG/OPUS
- **🤖 OpenAI Assistant** — интеллектуальная обработка контента
- **💬 Контекст диалога** — сохранение истории беседы
- **🛡️ Надежность** — многоуровневая обработка ошибок

## 📋 Требования

- Python 3.8+
- Telegram Bot Token
- OpenAI API Key
- OpenAI Assistant ID

## 🛠️ Установка

1. **Клонировать репозиторий:**
```bash
git clone <repository-url>
cd BotRewriter
```

2. **Установить зависимости:**
```bash
pip install -r requirements.txt
```

3. **Создать файл `.env`:**
```env
TELEGRAM_BOT_TOKEN=ваш_telegram_токен
OPENAI_API_KEY=ваш_openai_ключ
ASSISTANT_ID=ваш_assistant_id
```

4. **Запустить бота:**
```bash
python bot.py
```

## ⚙️ Настройки

- **Максимальная длительность аудио:** 180 секунд (3 минуты)
- **Максимальный размер файла:** 25MB
- **Поддерживаемые форматы:** OGG/OPUS, MP3, WAV
- **Язык транскрипции:** Русский (по умолчанию)

## 🔧 Архитектура

```
Пользователь → 🎤 Голосовое сообщение
         ↓
Проверка лимитов (время/размер)
         ↓
Скачивание во временный файл
         ↓
Транскрипция через OpenAI Whisper
         ↓  
Обработка через OpenAI Assistant
         ↓
Продающий текст → Пользователь
```

## 🛡️ Обработка ошибок

- ✅ Валидация входных данных
- ✅ Проверка лимитов времени и размера
- ✅ Специфичная обработка ошибок API
- ✅ Автоматическая очистка временных файлов
- ✅ Детализированное логирование

## 📊 Статистика

- **Код:** ~291 строка
- **Функций:** 10
- **Хендлеров:** 3
- **Уровней защиты:** 5

## 🤝 Вклад в проект

1. Fork репозитория
2. Создайте feature branch (`git checkout -b feature/amazing-feature`)
3. Commit изменения (`git commit -m 'Add amazing feature'`)
4. Push в branch (`git push origin feature/amazing-feature`)
5. Откройте Pull Request

## 📄 Лицензия

Проект распространяется под лицензией MIT.

## 🔗 Полезные ссылки

- [Telegram Bot API](https://core.telegram.org/bots/api)
- [OpenAI API](https://platform.openai.com/docs)
- [aiogram Documentation](https://docs.aiogram.dev/)


