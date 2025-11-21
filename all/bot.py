import os
import re
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

# Получаем токен из переменных окружения Railway
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8253812999:AAHa4HCsleakwNoFoaiofKatr_Hm1b2z0vo")

# Папка для временных файлов
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Паттерны для распознавания ссылок
URL_PATTERNS = [
    r'(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+',
    r'(https?://)?(www\.)?(tiktok\.com|vm\.tiktok\.com)/.+',
    r'(https?://)?(www\.)?instagram\.com/(p|reel|reels)/.+',
]

def is_supported_url(text: str) -> bool:
    for pattern in URL_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False

def extract_url(text: str) -> str | None:
    url_pattern = r'https?://[^\s]+'
    match = re.search(url_pattern, text)
    return match.group(0) if match else None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = (
        "👋 Привет! Я бот для скачивания видео.\n\n"
        "📹 Поддерживаемые платформы:\n"
        "• YouTube\n"
        "• TikTok\n"
        "• Instagram (Reels)\n\n"
        "Просто отправь мне ссылку на видео!"
    )
    await update.message.reply_text(welcome)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "📖 Как пользоваться:\n\n"
        "1. Скопируй ссылку на видео\n"
        "2. Отправь её мне\n"
        "3. Подожди немного\n"
        "4. Получи видео!\n\n"
        "Команды:\n"
        "/start - Начать\n"
        "/help - Помощь"
    )
    await update.message.reply_text(help_text)

async def download_video(url: str, chat_id: int) -> tuple[str | None, str | None]:
    output_template = os.path.join(DOWNLOAD_DIR, f"{chat_id}_%(id)s.%(ext)s")
    
    ydl_opts = {
        'format': 'best[filesize<50M]/best',
        'outtmpl': output_template,
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'socket_timeout': 30,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            title = info.get('title', 'Видео')
            return filename, title
    except Exception as e:
        print(f"Ошибка загрузки: {e}")
        return None, None

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    chat_id = update.message.chat_id
    
    if not is_supported_url(text):
        await update.message.reply_text(
            "❌ Не могу распознать ссылку.\n"
            "Отправь ссылку с YouTube, TikTok или Instagram."
        )
        return
    
    url = extract_url(text)
    if not url:
        await update.message.reply_text("❌ Не удалось извлечь ссылку.")
        return
    
    status_msg = await update.message.reply_text("⏳ Скачиваю видео, подожди...")
    
    try:
        filepath, title = await asyncio.to_thread(download_video, url, chat_id)
        
        if filepath and os.path.exists(filepath):
            file_size = os.path.getsize(filepath)
            
            # Telegram лимит 50MB для ботов
            if file_size > 50 * 1024 * 1024:
                await status_msg.edit_text(
                    "❌ Видео слишком большое (>50MB).\n"
                    "Попробуй другое видео."
                )
                os.remove(filepath)
                return
            
            await status_msg.edit_text("📤 Отправляю видео...")
            
            with open(filepath, 'rb') as video_file:
                await update.message.reply_video(
                    video=video_file,
                    caption=f"📹 {title[:200] if title else 'Видео'}",
                    supports_streaming=True
                )
            
            await status_msg.delete()
            os.remove(filepath)
        else:
            await status_msg.edit_text(
                "❌ Не удалось скачать видео.\n"
                "Проверь ссылку или попробуй позже."
            )
    except Exception as e:
        print(f"Ошибка: {e}")
        await status_msg.edit_text("❌ Произошла ошибка. Попробуй позже.")

def main():
    # Проверяем, есть ли токен
    if not BOT_TOKEN or BOT_TOKEN == "8253812999:AAHa4HCsleakwNoFoaiofKatr_Hm1b2z0vo":
        print("❌ Ошибка: BOT_TOKEN не установлен!")
        print("Добавьте BOT_TOKEN в переменные окружения Railway")
        return
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🤖 Бот запущен!")
    
    # Для Railway используем polling (самый простой способ)
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True
    )

if __name__ == "__main__":
    main()