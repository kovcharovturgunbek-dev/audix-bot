import asyncio
import logging
import os
import html
import time
import sqlite3
import yt_dlp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode, ChatAction
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup, FSInputFile, CallbackQuery
from aiohttp import web

TOKEN = "8260098549:AAECakwgQRfNt4eO1UmZR9KZCbbBKmm_4fY"
ADMIN_ID = 8727214154

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

active_sessions = {}
search_sessions = {}

# --- DATABASE ---
def init_db():
    conn = sqlite3.connect("bot_stats.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            last_active INTEGER
        )
    """)
    conn.commit()
    conn.close()

def save_user(user_id: int, full_name: str):
    conn = sqlite3.connect("bot_stats.db")
    cursor = conn.cursor()
    current_time = int(time.time())
    cursor.execute("""
        INSERT INTO users (user_id, full_name, last_active) 
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) 
        DO UPDATE SET last_active=?, full_name=?
    """, (user_id, full_name, current_time, current_time, full_name))
    conn.commit()
    conn.close()

def get_statistics():
    conn = sqlite3.connect("bot_stats.db")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    thirty_days_ago = int(time.time()) - 2592000
    cursor.execute("SELECT COUNT(*) FROM users WHERE last_active >= ?", (thirty_days_ago,))
    active_month = cursor.fetchone()[0]
    conn.close()
    return total_users, active_month


# YTDLP uchun Render serverlarida bloklanmaslik sozlamalari
YTDLP_COMMON_OPTS = {
    'quiet': True,
    'no_warnings': True,
    'nocheckcertificate': True,
    'socket_timeout': 30,
    'retries': 10,
    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'extractor_args': {
        'youtube': {
            'player_client': ['ios', 'android', 'web']
        }
    }
}

@router.message(Command("start"))
async def cmd_start(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="ℹ️ Bot haqida", callback_data="about_bot"),
            InlineKeyboardButton(text="🛠 Yordam", callback_data="help_bot")
        ],
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="bot_stats")
        ]
    ])
    await message.answer(
        "<b>👋 Assalomu alaykum!</b>\n\n"
        "<b>AUDIX</b> botiga xush kelibsiz. Qo'shiq nomini yuboring, yoki Instagram / YouTube havolasini tashlang!\n\n"
        "<i>Ko'charov Turg'unbek tomonidan tayyorlandi, cheklovlarsiz bepul foydalaning!</i>",
        reply_markup=keyboard
    )

@router.callback_query(F.data == "bot_stats")
async def bot_stats_callback(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("❌ Bu tugma faqat bot egasi uchun!", show_alert=True)
        return
    
    total, active_30d = get_statistics()
    stats_text = (
        "📊 <b>Bot Statistikasi:</b>\n\n"
        f"👥 Umumiy foydalanuvchilar: <b>{total}</b> ta\n"
        f"📈 Oxirgi 1 oyda faol: <b>{active_30d}</b> ta"
    )
    await callback.message.edit_text(stats_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]
    ]))
    await callback.answer()

@router.callback_query(F.data == "about_bot")
async def about_bot_callback(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await callback.message.edit_text(
        "<b>ℹ️ Bot haqida:</b>\n\n"
        "🎵 Istalgan qo'shiq va artistlarning musiqalarini topib beradi.\n"
        "📱 Instagram va YouTube'dan video hamda audiolar yuklaydi.\n\n"
        "<i>Ko'charov Turg'unbek tomonidan tayyorlandi, cheklovlarsiz bepul foydalaning!</i>", 
        reply_markup=keyboard
    )
    await callback.answer()

@router.callback_query(F.data == "help_bot")
async def help_bot_callback(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await callback.message.edit_text(
        "<b>🛠 Yordam:</b>\n\n"
        "🎵 <b>Musiqa qidirish:</b> Qo'shiq yoki artist nomini yuboring.\n"
        "📥 <b>Havolalar:</b> Instagram yoki YouTube havolasini yuboring.\n\n"
        "<i>Ko'charov Turg'unbek tomonidan tayyorlandi, cheklovlarsiz bepul foydalaning!</i>", 
        reply_markup=keyboard
    )
    await callback.answer()

@router.callback_query(F.data == "back_to_start")
async def back_to_start_callback(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="ℹ️ Bot haqida", callback_data="about_bot"),
            InlineKeyboardButton(text="🛠 Yordam", callback_data="help_bot")
        ],
        [
            InlineKeyboardButton(text="📊 Statistika", callback_data="bot_stats")
        ]
    ])
    await callback.message.edit_text(
        "<b>👋 Assalomu alaykum!</b>\n\n"
        "<b>AUDIX</b> botiga xush kelibsiz. Qo'shiq nomini yuboring, yoki Instagram / YouTube havolasini tashlang!\n\n"
        "<i>Ko'charov Turg'unbek tomonidan tayyorlandi, cheklovlarsiz bepul foydalaning!</i>", 
        reply_markup=keyboard
    )
    await callback.answer()

# --- INSTAGRAM YUKLASH ---
@router.message(F.text.regexp(r"https?://(www\.)?instagram\.com/"))
async def process_insta_link(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    url = message.text.strip()
    wait_msg = await message.answer("⚡️ Instagram'dan yuklanmoqda...")

    ydl_opts = {
        **YTDLP_COMMON_OPTS,
        'format': 'best[ext=mp4]/best',
        'outtmpl': os.path.join(DOWNLOAD_DIR, f'insta_{message.from_user.id}_%(id)s.%(ext)s')
    }

    try:
        loop = asyncio.get_running_loop()
        def dl_insta():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return ydl.prepare_filename(info), info.get('title', 'Instagram Video')

        video_path, title = await loop.run_in_executor(None, dl_insta)

        if video_path and os.path.exists(video_path):
            active_sessions[message.from_user.id] = {
                'filepath': video_path, 
                'title': title, 
                'is_youtube': False
            }
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎧 Audioni olish", callback_data="get_vid_audio")]])
            await message.answer_video(
                video=FSInputFile(video_path), 
                caption=f"🎥 <b>{html.escape(title[:50])}</b>\n\n@audix_bot", 
                reply_markup=keyboard
            )
        else:
            await message.answer("⚠️ Videoni topib bo'lmadi. Havola ochiq (public) ekanligini tekshiring.")
    except Exception as e:
        print(f"[INSTAGRAM ERROR] {e}")
        await message.answer("❌ Instagram yuklashda xatolik yuz berdi. Server IP bloklangan bo'lishi mumkin.")
    finally:
        try: await wait_msg.delete()
        except: pass

@router.callback_query(F.data == "get_vid_audio")
async def get_vid_audio(callback: CallbackQuery):
    session = active_sessions.get(callback.from_user.id)
    if not session: 
        return await callback.answer("❌ Ma'lumot eskirgan!", show_alert=True)
    
    await callback.answer("⚡️ Audio ajratib olinmoqda...", show_alert=False)
    wait_msg = await callback.message.answer("🎵 Audio yuklanmoqda...")
    
    try:
        video_path = session.get('filepath')
        if video_path and os.path.exists(video_path):
            clean_title = "".join(c for c in session.get('title', 'Audio') if c.isalnum() or c in (' ', '-', '_')).strip() or "audio"
            await callback.message.answer_audio(
                audio=FSInputFile(video_path, filename=f"{clean_title}.mp3"),
                caption=f"🎵 <b>{html.escape(session.get('title', 'Audio')[:50])}</b>\n\n@audix_bot"
            )
        else:
            await callback.message.answer("❌ Fayl topilmadi.")
    except Exception as e:
        await callback.message.answer(f"❌ Xatolik: {e}")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- YOUTUBE LINK ---
@router.message(F.text.regexp(r"https?://(www\.)?(youtube\.com|youtu\.be)/"))
async def process_youtube_link(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    url = message.text.strip()
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    wait_msg = await message.answer("📥 YouTube havolasi tekshirilmoqda...")

    try:
        loop = asyncio.get_running_loop()
        ydl_opts = {
            **YTDLP_COMMON_OPTS,
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(DOWNLOAD_DIR, f'yt_{message.from_user.id}_%(id)s.%(ext)s')
        }

        def download_yt():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return ydl.prepare_filename(info), info.get('title', 'Audio')

        audio_path, title = await loop.run_in_executor(None, download_yt)

        if audio_path and os.path.exists(audio_path):
            clean_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip() or "audio"
            await message.answer_audio(
                audio=FSInputFile(audio_path, filename=f"{clean_title}.mp3"),
                caption=f"🎵 <b>{html.escape(title)}</b>\n\n@audix_bot"
            )
            try: os.remove(audio_path)
            except: pass
        else:
            await message.answer("⚠️ Yuklab bo'lmadi.")
    except Exception as e:
        print(f"[YOUTUBE ERROR] {e}")
        await message.answer(f"❌ Xatolik yuz berdi: {e}")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- QIDIRUV VA SAHIFALASH ---
def generate_search_markup(entries_page, page_num, total_entries):
    row1, row2 = [], []
    for i in range(1, 6):
        idx = (page_num - 1) * 10 + i - 1
        if idx < len(entries_page):
            vid = entries_page[idx].get('id')
            row1.append(InlineKeyboardButton(text=str(i), callback_data=f"dl_{vid}"))
            
    for i in range(6, 11):
        idx = (page_num - 1) * 10 + i - 1
        if idx < len(entries_page):
            vid = entries_page[idx].get('id')
            row2.append(InlineKeyboardButton(text=str(i), callback_data=f"dl_{vid}"))
    
    keyboard_buttons = []
    if row1: keyboard_buttons.append(row1)
    if row2: keyboard_buttons.append(row2)
    
    nav_buttons = []
    if page_num > 1:
        nav_buttons.append(InlineKeyboardButton(text="◀️ Orqaga", callback_data=f"page_{page_num-1}"))
    if page_num * 10 < total_entries:
        nav_buttons.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"page_{page_num+1}"))
        
    if nav_buttons:
        keyboard_buttons.append(nav_buttons)
        
    return InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)

def get_page_text(entries, page_num):
    start_idx = (page_num - 1) * 10
    current_entries = entries[start_idx:start_idx + 10]
    
    text = f"🎵 <b>Natijalar (Sahifa {page_num}):</b>\n\n"
    for idx, entry in enumerate(current_entries, start=1):
        title = html.escape(entry.get('title', 'Nomaʼlum'))
        duration_sec = entry.get('duration', 0)
        dur_str = f"{int(duration_sec)//60}:{int(duration_sec)%60:02d}" if duration_sec else ""
        text += f"<b>{idx}.</b> {title} <code>{dur_str}</code>\n" if dur_str else f"<b>{idx}.</b> {title}\n"
    return text

@router.message(F.text & ~F.text.startswith("/"))
async def search_music(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    query = message.text.strip()
    if "instagram.com" in query or "youtube.com" in query or "youtu.be" in query: return

    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    wait_msg = await message.answer("🔍 Qidirilmoqda...")
    
    ydl_opts = {
        **YTDLP_COMMON_OPTS,
        'extract_flat': True,
        'skip_download': True
    }
    
    try:
        loop = asyncio.get_running_loop()
        def search_yt():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                res = ydl.extract_info(f"ytsearch20:{query}", download=False)
                return res.get('entries', []) if res else []
        
        raw_entries = await loop.run_in_executor(None, search_yt)
        entries = [e for e in raw_entries if e and e.get('id')]

        if not entries:
            safe_query = query.replace(" ", "+")
            fallback_keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🌐 Youtubedan qidirish", url=f"https://www.youtube.com/results?search_query={safe_query}")]
            ])
            await message.answer(f"⚠️ <b>{html.escape(query)}</b> bo'yicha musiqa topilmadi.", reply_markup=fallback_keyboard)
            return
        
        search_sessions[message.from_user.id] = entries
        text = get_page_text(entries, 1)
        keyboard = generate_search_markup(entries, 1, len(entries))
        
        await message.answer(text, reply_markup=keyboard)
    except Exception as e:
        print(f"[QIDIRUV XATOSI] {e}")
        safe_query = query.replace(" ", "+")
        fallback_keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🌐 Youtubedan qidirish", url=f"https://www.youtube.com/results?search_query={safe_query}")]
        ])
        await message.answer("⚠️ Qidirishda xatolik yuz berdi:", reply_markup=fallback_keyboard)
    finally:
        try: await wait_msg.delete()
        except: pass

@router.callback_query(F.data.startswith("page_"))
async def change_page_callback(callback: CallbackQuery):
    page_num = int(callback.data.split("_")[1])
    entries = search_sessions.get(callback.from_user.id)
    
    if not entries:
        return await callback.answer("❌ Ma'lumot eskirgan!", show_alert=True)
        
    text = get_page_text(entries, page_num)
    keyboard = generate_search_markup(entries, page_num, len(entries))
    
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except Exception:
        pass
    await callback.answer()

@router.callback_query(F.data.startswith("dl_"))
async def download_selected_song(callback: CallbackQuery):
    video_id = callback.data.split("_")[1]
    song_url = f"https://www.youtube.com/watch?v={video_id}"
    unique_id = f"{callback.from_user.id}_{int(time.time())}"
    
    await callback.answer("📥 Yuklanmoqda...", show_alert=False)
    await bot.send_chat_action(callback.message.chat.id, ChatAction.UPLOAD_DOCUMENT)
    wait_msg = await callback.message.answer("🎵 Audio yuklab olinmoqda...")
    
    try:
        ydl_opts = {
            **YTDLP_COMMON_OPTS,
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(DOWNLOAD_DIR, f'audio_{unique_id}.%(ext)s')
        }
        loop = asyncio.get_running_loop()
        def download_audio():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(song_url, download=True)
                return ydl.prepare_filename(info), info.get('title', 'Audio')
                
        audio_path, song_title = await loop.run_in_executor(None, download_audio)

        if audio_path and os.path.exists(audio_path):
            clean_title = "".join(c for c in song_title if c.isalnum() or c in (' ', '-', '_')).strip() or "audio"
            await callback.message.answer_audio(
                audio=FSInputFile(audio_path, filename=f"{clean_title}.mp3"), 
                caption=f"🎵 <b>{html.escape(song_title)}</b>\n\n@audix_bot"
            )
            try: os.remove(audio_path)
            except: pass
        else:
            await callback.message.answer("😔 Musiqani yuklab bo'lmadi.")
    except Exception as e:
        print(f"[DL ERROR] {e}")
        await callback.message.answer("❌ Yuklash vaqtida xatolik yuz berdi.")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- WEB SERVER (Uxlab qolmaslik uchun so'rovlarni qabul qiladi) ---
async def handle_ping(request):
    return web.Response(text="Bot is running and alive!")

async def web_server():
    app = web.Application()
    app.router.add_get('/', handle_ping)
    app.router.add_get('/health', handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()

async def main():
    logging.basicConfig(level=logging.ERROR)
    init_db()
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(web_server())
    print("🚀 Bot tayyor va uxlamaslik rejimi yoqildi!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
