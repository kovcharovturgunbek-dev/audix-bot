import asyncio
import logging
import os
import html
import time
import sqlite3
import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode, ChatAction
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup, FSInputFile, CallbackQuery
import yt_dlp

TOKEN = os.getenv("TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", 0))  # <-- O'z Telegram ID raqamingizni shu yerga yozing (masalan: 123456789)

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

active_sessions = {}
search_sessions = {}

# --- DATABASE (BAZA) BILAN ISHLASH ---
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
    
    # Umumiy foydalanuvchilar soni
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    
    # Oxirgi 30 kun (30 * 24 * 60 * 60 sekund = 2592000 sekund oldin)
    thirty_days_ago = int(time.time()) - 2592000
    cursor.execute("SELECT COUNT(*) FROM users WHERE last_active >= ?", (thirty_days_ago,))
    active_month = cursor.fetchone()[0]
    
    conn.close()
    return total_users, active_month


@router.message(Command("start"))
async def cmd_start(message: Message):
    # Foydalanuvchini bazaga saqlash/yangilash
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    
    print(f"[LOG] {message.from_user.full_name} /start buyrug'ini bosdi.")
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
        "<b>AUDIX</b> botiga xush kelibsiz. Qo'shiq nomini yuboring, yoki Instagram / YouTube havolasini tashlang!",
        reply_markup=keyboard
    )

@router.callback_query(F.data == "bot_stats")
async def bot_stats_callback(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("❌ Bu tugma faqat bot egasi uchun!", show_alert=True)
        return
    
    # Bazadan statistikani hisoblab olish
    total, active_30d = get_statistics()
    
    stats_text = (
        "📊 <b>Bot Statistikasi:</b>\n\n"
        f"👥 Umumiy foydalanuvchilar: <b>{total}</b> ta\n"
        f"📈 Oxirgi 1 oyda (30 kunda) faol bo'lganlar: <b>{active_30d}</b> ta"
    )
    
    await callback.message.edit_text(stats_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]
    ]))
    await callback.answer()

@router.message(Command("about"))
async def cmd_about(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await message.answer(
        "<b>ℹ️ Bot haqida:</b>\n\n"
        "🎵 Istalgan qo'shiq va artistlarning musiqalarini topib beradi.\n"
        "📱 Instagram va YouTube'dan video hamda audiolar yuklaydi.", 
        reply_markup=keyboard
    )

@router.message(Command("help"))
async def cmd_help(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await message.answer(
        "<b>🛠 Yordam:</b>\n\n"
        "🎵 <b>Musiqa qidirish:</b> Qo'shiq yoki artist nomini yuboring.\n"
        "📥 <b>Havolalar:</b> Instagram yoki YouTube (video/pleylist) havolasini yuboring.", 
        reply_markup=keyboard
    )

@router.callback_query(F.data == "about_bot")
async def about_bot_callback(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await callback.message.edit_text(
        "<b>ℹ️ Bot haqida:</b>\n\n"
        "🎵 Istalgan qo'shiq va artistlarning musiqalarini topib beradi.\n"
        "📱 Instagram va YouTube'dan video hamda audiolar yuklaydi.", 
        reply_markup=keyboard
    )
    await callback.answer()

@router.callback_query(F.data == "help_bot")
async def help_bot_callback(callback: CallbackQuery):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Ortga", callback_data="back_to_start")]])
    await callback.message.edit_text(
        "<b>🛠 Yordam:</b>\n\n"
        "🎵 <b>Musiqa qidirish:</b> Qo'shiq yoki artist nomini yuboring.\n"
        "📥 <b>Havolalar:</b> Instagram yoki YouTube (video/pleylist) havolasini yuboring.", 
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
        "<b>AUDIX</b> botiga xush kelibsiz. Qo'shiq nomini yuboring, yoki Instagram / YouTube havolasini tashlang!", 
        reply_markup=keyboard
    )
    await callback.answer()

# --- Instagram qismi ---
@router.message(F.text.regexp(r"https?://(www\.)?instagram\.com/"))
async def process_insta_link(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    print(f"[INSTAGRAM] Havola qabul qilindi: {message.text}")
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    url = message.text.strip()
    wait_msg = await message.answer("⚡️ Yuklanmoqda...")
    
    direct_video_url = None
    audio_url = None
    title = "Instagram Video"

    ydl_opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True}
    try:
        def get_ytdl_data():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                v_url = info.get('url')
                a_url = None
                for f in info.get('formats', []):
                    if f.get('acodec') != 'none' and f.get('vcodec') == 'none':
                        a_url = f.get('url')
                        break
                return v_url, a_url, info.get('title', 'Instagram Video')
        
        loop = asyncio.get_running_loop()
        ytdl_v, ytdl_a, ytdl_title = await loop.run_in_executor(None, get_ytdl_data)
        direct_video_url = ytdl_v
        if ytdl_a: audio_url = ytdl_a
        if ytdl_title: title = ytdl_title
    except Exception as e:
        print(f"[YTDLP ERROR] {e}")

    try:
        if direct_video_url:
            vid_path = os.path.join(DOWNLOAD_DIR, f"video_{message.from_user.id}_{int(time.time())}.mp4")
            async with aiohttp.ClientSession() as session:
                async with session.get(direct_video_url) as v_resp:
                    if v_resp.status == 200:
                        with open(vid_path, 'wb') as f: f.write(await v_resp.read())

            active_sessions[message.from_user.id] = {'filepath': vid_path, 'audio_url': audio_url, 'title': title, 'is_youtube': False}
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎧 Audioni olish", callback_data="get_vid_audio")]])
            await message.answer_video(video=direct_video_url, caption=f"🎥 <b>{html.escape(title[:50])}</b>\n\n@audix_bot", reply_markup=keyboard)
            print(f"[INSTAGRAM] Video yuborildi.")
        else:
            await message.answer("⚠️ Videoni topib bo'lmadi.")
    except Exception as e:
        print(f"[SEND ERROR] {e}")
        await message.answer(f"❌ Xatolik: {e}")
    finally:
        try: await wait_msg.delete()
        except: pass

@router.callback_query(F.data == "get_vid_audio")
async def get_vid_audio(callback: CallbackQuery):
    session = active_sessions.get(callback.from_user.id)
    if not session: 
        return await callback.answer("❌ Ma'lumot eskirgan!", show_alert=True)
    
    await callback.answer("⚡️ Audio yuklanmoqda...", show_alert=False)
    wait_msg = await callback.message.answer("🎵 Iltimos, kuting, audio yuklanmoqda...")
    
    try:
        audio_path = os.path.join(DOWNLOAD_DIR, f"audio_{callback.from_user.id}_{int(time.time())}.mp3")
        
        if session.get('is_youtube'):
            url_to_dl = session.get('url')
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join(DOWNLOAD_DIR, f'audio_yt_{callback.from_user.id}_%(id)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'socket_timeout': 60,
                'retries': 20,
                'fragment_retries': 20,
                'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
            }
            def dl_yt():
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url_to_dl, download=True)
                    return ydl.prepare_filename(info)
            
            loop = asyncio.get_running_loop()
            res_path = await loop.run_in_executor(None, dl_yt)
            
            base_path, _ = os.path.splitext(res_path)
            potential_mp3 = base_path + ".mp3"
            if os.path.exists(potential_mp3):
                audio_path = potential_mp3
            elif os.path.exists(res_path):
                audio_path = res_path
        else:
            source = session.get('audio_url') if session.get('audio_url') else session.get('filepath')
            async with aiohttp.ClientSession() as s:
                async with s.get(source) as resp:
                    if resp.status == 200:
                        with open(audio_path, 'wb') as f: f.write(await resp.read())

        if os.path.exists(audio_path):
            clean_title = "".join(c for c in session.get('title', 'Audio') if c.isalnum() or c in (' ', '-', '_')).strip()
            if not clean_title:
                clean_title = "audio"
            custom_filename = f"{clean_title}.mp3"
            
            await callback.message.answer_audio(
                audio=FSInputFile(audio_path, filename=custom_filename), 
                caption=f"🎵 <b>{html.escape(session.get('title', 'Audio')[:50])}</b>\n\n@audix_bot"
            )
            print(f"[AUDIO] Audio yuborildi.")
            try: os.remove(audio_path)
            except: pass
        else:
            await callback.message.answer("❌ Yuklashda xatolik yuz berdi.")
            
    except Exception as e:
        print(f"[AUDIO ERROR] {e}")
        await callback.message.answer(f"❌ Xatolik: {e}")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- YouTube Havola / Pleylist qismi ---
@router.message(F.text.regexp(r"https?://(www\.)?(youtube\.com|youtu\.be)/"))
async def process_youtube_link(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    url = message.text.strip()
    print(f"[YOUTUBE LINK] Qabul qilindi: {url}")
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    wait_msg = await message.answer("📥 YouTube havolasi tekshirilmoqda...")

    try:
        loop = asyncio.get_running_loop()
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'socket_timeout': 30,
            'retries': 10,
            'fragment_retries': 10,
            'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
        }

        def get_info():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                return ydl.extract_info(url, download=False)

        info_data = await loop.run_in_executor(None, get_info)
        
        if not info_data:
            return await message.answer("⚠️ Ma'lumotlarni olib bo'lmadi.")

        if 'entries' in info_data:
            await wait_msg.edit_text("📁 Pleylist aniqlandi, musiqalar yuklanmoqda...")
            
            dl_opts_pl = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join(DOWNLOAD_DIR, f'yt_{message.from_user.id}_%(id)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'socket_timeout': 30,
                'retries': 10,
                'fragment_retries': 10,
                'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
            }
            def download_playlist():
                with yt_dlp.YoutubeDL(dl_opts_pl) as ydl:
                    return ydl.extract_info(url, download=True)

            pl_data = await loop.run_in_executor(None, download_playlist)
            playlist_title = pl_data.get('title', 'YouTube Playlist')
            entries = pl_data.get('entries', [])
            success_count = 0
            
            for entry in entries:
                if not entry:
                    continue
                audio_path = os.path.join(DOWNLOAD_DIR, f"yt_{message.from_user.id}_{entry.get('id')}.mp3")
                song_title = entry.get('title', 'Audio')
                
                if os.path.exists(audio_path):
                    clean_title = "".join(c for c in song_title if c.isalnum() or c in (' ', '-', '_')).strip()
                    custom_filename = f"{clean_title}.mp3"
                    try:
                        await message.answer_audio(
                            audio=FSInputFile(audio_path, filename=custom_filename),
                            caption=f"🎵 <b>{html.escape(song_title)}</b>\n📁 Pleylist: {html.escape(playlist_title)}\n\n@audix_bot"
                        )
                        success_count += 1
                        os.remove(audio_path)
                    except Exception as ex:
                        print(f"[PLAYLIST SEND ERROR] {ex}")
            
            await message.answer(f"✅ Pleylistdan <b>{success_count}</b> ta qo'shiq yuborildi!")
        
        else:
            video_title = info_data.get('title', 'YouTube Video')
            
            await wait_msg.edit_text("📥 YouTube videosi yuklab olinmoqda...")
            
            ydl_video_opts = {
                'format': 'best[ext=mp4]/best',
                'outtmpl': os.path.join(DOWNLOAD_DIR, f'yt_video_{message.from_user.id}_%(id)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'socket_timeout': 60,
                'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
            }
            
            def download_yt_video():
                with yt_dlp.YoutubeDL(ydl_video_opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    return ydl.prepare_filename(info)

            video_path = await loop.run_in_executor(None, download_yt_video)

            if video_path and os.path.exists(video_path):
                active_sessions[message.from_user.id] = {
                    'filepath': video_path,
                    'url': url,
                    'title': video_title,
                    'is_youtube': True
                }
                
                keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎧 Audioni olish", callback_data="get_vid_audio")]])
                
                await message.answer_video(
                    video=FSInputFile(video_path),
                    caption=f"🎥 <b>{html.escape(video_title[:50])}</b>\n\n@audix_bot",
                    reply_markup=keyboard
                )
                print(f"[YOUTUBE] Video yuborildi.")
            else:
                await message.answer("⚠️ Videoni yuklab bo'lmadi.")

    except Exception as e:
        print(f"[YOUTUBE LINK ERROR] {e}")
        await message.answer(f"❌ Xatolik yuz berdi: {e}")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- QO'SHIQ QIDIRISH VA SAHIFALASH ---
def generate_search_markup(entries_page, page_num, total_entries):
    row1, row2 = [], []
    for i in range(1, 6):
        idx = (page_num - 1) * 10 + i - 1
        if idx < len(entries_page):
            entry = entries_page[idx]
            vid = entry.get('id')
            row1.append(InlineKeyboardButton(text=str(i), callback_data=f"dl_{vid}"))
            
    for i in range(6, 11):
        idx = (page_num - 1) * 10 + i - 1
        if idx < len(entries_page):
            entry = entries_page[idx]
            vid = entry.get('id')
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
    end_idx = start_idx + 10
    current_entries = entries[start_idx:end_idx]
    
    text = f"🎵 <b>Natijalar (Sahifa {page_num}):</b>\n\n"
    for idx, entry in enumerate(current_entries, start=1):
        title = html.escape(entry.get('title', 'Nomaʼlum'))
        duration_sec = entry.get('duration', 0)
        if duration_sec:
            mins, secs = divmod(int(duration_sec), 60)
            dur_str = f"{mins}:{secs:02d}"
            text += f"<b>{idx}.</b> {title} <code>{dur_str}</code>\n"
        else:
            text += f"<b>{idx}.</b> {title}\n"
    return text

@router.message(F.text & ~F.text.startswith("/"))
async def search_music(message: Message):
    save_user(message.from_user.id, message.from_user.full_name or "Noma'lum")
    query = message.text.strip()
    if "instagram.com" in query or "youtube.com" in query or "youtu.be" in query: return

    print(f"[QIDIRUV] So'rov: '{query}' ({message.from_user.full_name})")
    start_time = time.time()

    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    wait_msg = await message.answer("🔍 Qidirilmoqda...")
    
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'format': 'bestaudio/best',
        'extract_flat': False,
        'socket_timeout': 15,
        'retries': 10,
        'fragment_retries': 10,
        'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
    }
    
    try:
        loop = asyncio.get_running_loop()
        def search_yt():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                res = ydl.extract_info(f"ytsearch20:{query}", download=False)
                entries = res.get('entries', []) if res else []
                if not entries:
                    res = ydl.extract_info(f"ytsearch20:{query} audio", download=False)
                    entries = res.get('entries', []) if res else []
                return entries
        
        raw_entries = await loop.run_in_executor(None, search_yt)
        entries = [e for e in raw_entries if e and e.get('id') and not e.get('is_live')]
        
        elapsed = round(time.time() - start_time, 2)
        print(f"[QIDIRUV] Topildi: {len(entries)} ta. Vaqt: {elapsed}s")

        if not entries:
            safe_query = query.replace(" ", "+")
            fallback_keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🌐 Youtubedan qidirish", url=f"https://www.youtube.com/results?search_query={safe_query}")]
            ])
            await message.answer(
                f"⚠️ <b>{html.escape(query)}</b> bo'yicha trek topilmadi:", 
                reply_markup=fallback_keyboard
            )
            return
        
        search_sessions[message.from_user.id] = entries
        text = get_page_text(entries, 1)
        keyboard = generate_search_markup(entries, 1, len(entries))
        
        await message.answer(text, reply_markup=keyboard)
    except Exception as e:
        print(f"[XATOLIK] {e}")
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
        
    max_pages = (len(entries) + 9) // 10
    if page_num > max_pages:
        await callback.answer("Natijalar tugadi.", show_alert=True)
        return
        
    text = get_page_text(entries, page_num)
    keyboard = generate_search_markup(entries, page_num, len(entries))
    
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except Exception:
        pass
    await callback.answer()

def my_hook(d):
    if d['status'] == 'downloading':
        p = d.get('_percent_str', '0.0%').strip()
        speed = d.get('_speed_str', 'N/A').strip()
        eta = d.get('_eta_str', 'N/A').strip()
        print(f"📥 Yuklanmoqda: {p} | Tezlik: {speed} | Qoldi: {eta}")
    elif d['status'] == 'finished':
        print("[YUKLASH] Fayl yuklab bo'lindi, qayta ishlanmoqda...")

@router.callback_query(F.data.startswith("dl_"))
async def download_selected_song(callback: CallbackQuery):
    video_id = callback.data.split("_")[1]
    song_url = f"https://www.youtube.com/watch?v={video_id}"
    
    print(f"\n[YUKLASH BOSHLANDI] Video ID: {video_id}")
    dl_start = time.time()

    unique_id = f"{callback.from_user.id}_{int(time.time())}"
    
    await callback.answer(f"📥 Yuklanmoqda...", show_alert=False)
    await bot.send_chat_action(callback.message.chat.id, ChatAction.UPLOAD_DOCUMENT)
    wait_msg = await callback.message.answer(f"🎵 Audio tayyorlanmoqda...")
    
    try:
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(DOWNLOAD_DIR, f'audio_{unique_id}.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'progress_hooks': [my_hook],
            'socket_timeout': 30,
            'retries': 10,
            'fragment_retries': 10,
            'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
        }
        loop = asyncio.get_running_loop()
        def download_audio():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(song_url, download=True)
                return ydl.prepare_filename(info), info.get('title', 'Audio')
                
        audio_path, song_title = await loop.run_in_executor(None, download_audio)
        dl_elapsed = round(time.time() - dl_start, 2)
        print(f"[YUKLASH] Muvaffaqiyatli yakunlandi. Sarflangan vaqt: {dl_elapsed}s")

        if audio_path and os.path.exists(audio_path):
            clean_title = "".join(c for c in song_title if c.isalnum() or c in (' ', '-', '_')).strip()
            custom_filename = f"{clean_title}.mp3"
            
            await callback.message.answer_audio(
                audio=FSInputFile(audio_path, filename=custom_filename), 
                caption=f"🎵 <b>{html.escape(song_title)}</b>\n\n@audix_bot"
            )
            print(f"[YUBORISH] Foydalanuvchiga yuborildi.")
            try: os.remove(audio_path)
            except: pass
        else:
            await callback.message.answer("😔 Musiqani yuklab bo'lmadi.")
    except Exception as e:
        print(f"[YUKLASH XATOLIGI] {e}")
        await callback.message.answer("❌ Yuklash vaqtida xatolik yuz berdi.")
    finally:
        try: await wait_msg.delete()
        except: pass

# --- WEB SERVER (PORT OCHISH) ---
async def web_server():
    app = web.Application()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(app, '0.0.0.0', int(os.getenv("PORT", 8080)))
    await site.start()
    print("🌐 Veb-server ishga tushdi (Render uchun).")

async def main():
    logging.basicConfig(level=logging.ERROR)
    # Bazani ishga tushirish
    init_db()
    
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    
    # Veb-serverni hamda botni barobar ishga tushirish
    await web_server()
    print("🚀 Bot tayyor!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
