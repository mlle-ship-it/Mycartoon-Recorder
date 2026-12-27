import os
import asyncio
import threading
import json
import requests
import subprocess
import logging
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = "9232576787:AAF0OVTS6bEXASQeLhASBS6zuAlRZWgivxs"
CHANNEL_ID = "-1003855454152"
MIXDROP_API_KEY = "7XWBFLVG92gjsKnc"
MIXDROP_EMAIL = "mllegend249@gmail.com"
PORT = 10000

LINKS = [
    "https://chaturbate.com/manuela_anderson",
" https://chaturbate.com/luci_naughty_",

"https://chaturbate.com/lara_giraldo",

"https://chaturbate.com/imlis",

"https://chaturbate.com/juanita_tay",

"https://chaturbate.com/luciana_hunters",

"https://chaturbate.com/im_yours_01",

"https://chaturbate.com/tati__rosse",

"https://chaturbate.com/_natasha18_",

"https://chaturbate.com/katesunder",

"https://chaturbate.com/roxanne_summers2",

"https://www.cam4.com/boby_brown2023",

"https://chaturbate.com/ahbby",

"https://chaturbate.com/newjadedelux",

"https://bongacams.com/MiaRoberts1",

"https://bongacams.com/AshleyJhonson",

"https://chaturbate.com/college_girl_",

"https://chaturbate.com/minnie_jin",

"https://chaturbate.com/asianqueen93",

"https://chaturbate.com/liaglamour",

"https://chaturbate.com/_milkyway",

"https://chaturbate.com/jennycutey",

"https://chaturbate.com/monika_reed1",

"https://chaturbate.com/enna__miller",

"https://chaturbate.com/honeyyykate",

"https://chaturbate.com/amelia_lov3",

 "https://chaturbate.com/aisha_funny",

"https://chaturbate.com/scarlet_miller_1",

"https://www.cam4.com/gelai20",

"https://chaturbate.com/pamelacullen",
         
"https://chaturbate.com/chlooee_",
         
"https://chaturbate.com/pucca7",

"https://chaturbate.com/skinny_laura"

]
WATCH_FILE = "watchlist.json"
recording_tasks = {}
bot_app = None

app_web = Flask(__name__)
@app_web.route('/')
def home(): return "Bot is Alive!"
@app_web.route('/health')
def health(): return "OK", 200
@app_web.route('/ping')
def ping(): return "Pong! Bot Alive!", 200
def run_web(): app_web.run(host="0.0.0.0", port=PORT)

def load_watchlist():
    data = []; seen = set()
    if os.path.exists(WATCH_FILE):
        try:
            with open(WATCH_FILE, 'r') as f:
                data = json.load(f)
                for item in data: seen.add(item['url'])
        except: data = []
    for url in LINKS:
        if url and url not in seen and "example.com" not in url:
            data.append({'url': url, 'title': 'Live'}); seen.add(url)
    return data

def save_watchlist(data):
    with open(WATCH_FILE, 'w') as f: json.dump(data, f, indent=2)

def get_m3u8_link(url):
    try:
        result = subprocess.run(['yt-dlp', '-g', '--no-warnings', '--no-playlist','-S', 'res:480', url], capture_output=True, text=True, timeout=30)
        out = result.stdout.strip()
        if not out: return None
        m3u8 = out.split('\n')[0]
        return m3u8 if m3u8.startswith('http') else None
    except: return None

def get_title(url):
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'noplaylist': True}) as ydl:
            info = ydl.extract_info(url, download=False)
            return info.get('title', 'Live'), info.get('thumbnail', None)
    except: return "Live", None

def download_thumb(thumb_url, title):
    if not thumb_url: return None
    try:
        os.makedirs('downloads', exist_ok=True)
        safe = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()[:30]
        path = f"downloads/{safe}_thumb.jpg"
        r = requests.get(thumb_url, timeout=20)
        if r.status_code == 200:
            with open(path, 'wb') as f: f.write(r.content)
            return path
    except Exception as e: print(f"Thumb Failed: {e}")
    return None

def upload_to_mixdrop(file_path):
    try:
        url = "https://ul.mixdrop.ag/api"
        with open(file_path, 'rb') as f:
            files = {'file': (os.path.basename(file_path), f)}
            data = {'email': MIXDROP_EMAIL, 'key': MIXDROP_API_KEY}
            r = requests.post(url, files=files, data=data, timeout=None)
            print(f"MixDrop Response: {r.text}")
            res = r.json()
            if res.get('success'):
                return f"https://mixdrop.ag/f/{res['result']['fileref']}"
            return None
    except Exception as e:
        print(f"Upload Failed: {e}"); return None

def get_duration(file_path):
    try:
        result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', file_path], capture_output=True, text=True)
        return float(result.stdout.strip())
    except: return 0

async def split_and_send_telegram(bot, full_file, title, part_label):
    part_num = 0; offset = 0
    total_duration = await asyncio.to_thread(get_duration, full_file)
    print(f"Splitting {part_label} ({total_duration}s) into 45MB...")
    base_name = os.path.splitext(full_file)[0]
    while True:
        part_num += 1
        part_file = f"{base_name}_tg{part_num}.mp4"
        cmd = ['ffmpeg', '-y', '-ss', str(offset), '-i', full_file, '-fs', '45M', '-c', 'copy', '-bsf:a', 'aac_adtstoasc', part_file]
        await asyncio.to_thread(subprocess.run, cmd, capture_output=True)
        if not os.path.exists(part_file) or os.path.getsize(part_file) < 100000:
            if os.path.exists(part_file):
                try: os.remove(part_file)
                except: pass
            break
        try:
            with open(part_file, 'rb') as vid:
                await bot.send_video(chat_id=CHANNEL_ID, video=vid, caption=f"{title}\n\n{part_label} - Part {part_num}\n45MB | LIVE RECORD\n\nEnjoy!")
        except:
            try:
                with open(part_file, 'rb') as doc:
                    await bot.send_document(chat_id=CHANNEL_ID, document=doc, caption=f"{title} - {part_label} Part {part_num}")
            except: pass
        part_dur = await asyncio.to_thread(get_duration, part_file)
        try: os.remove(part_file)
        except: pass
        if part_dur <= 0: break
        offset += part_dur
        if offset >= total_duration - 1: break
        await asyncio.sleep(5)
    return part_num

async def record_live(url, title, thumb_url=None):
    os.makedirs('downloads', exist_ok=True)
    print(f"Recording Started (FULL): {title}")

    if not thumb_url:
        _, thumb_url = await asyncio.to_thread(get_title, url)
    thumb_path = await asyncio.to_thread(download_thumb, thumb_url, title) if thumb_url else None

    if bot_app:
        try: await bot_app.bot.send_message(chat_id=CHANNEL_ID, text=f"LIVE STARTED!\n\n{title}\n\nFull Recording Started...\nFull MixDrop + 45MB Parts Channel!")
        except: pass

    safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()[:30]
    all_mix_links = []
    total_tg_parts = 0
    full_part_no = 0

    while True:
        m3u8 = await asyncio.to_thread(get_m3u8_link, url)
        if not m3u8:
            print(f"Live Ended: {title}")
            break

        full_part_no += 1
        label = f"FULL Part {full_part_no}"
        if full_part_no > 1 and bot_app:
            try: await bot_app.bot.send_message(chat_id=CHANNEL_ID, text=f"Live Reconnected!\n{title}\n{label} Recording Started...")
            except: pass

        full_file = f"downloads/{safe_title}_{label.replace(' ','_')}.mp4"
        cmd = ['ffmpeg', '-y', '-reconnect', '1', '-reconnect_streamed', '1', '-reconnect_delay_max', '3', '-i', m3u8, '-t', '3600', '-c', 'copy', '-bsf:a', 'aac_adtstoasc', full_file]
        print(f"Recording {label}...")
        try:
            await asyncio.to_thread(subprocess.run, cmd, capture_output=True, timeout=3700)
        except Exception as e:
            print(f"{label} Timeout/Error: {e}")

        if not os.path.exists(full_file) or os.path.getsize(full_file) < 100000:
            try: os.remove(full_file)
            except: pass
            await asyncio.sleep(3)
            if await asyncio.to_thread(get_m3u8_link, url):
                continue
            else:
                break

        size_mb = os.path.getsize(full_file) / (1024*1024)
        print(f"{label} Recorded: {size_mb:.1f} MB")

        if bot_app:
            try: await bot_app.bot.send_message(chat_id=CHANNEL_ID, text=f"Uploading {label} to MixDrop...\n{title}\n{size_mb:.1f} MB")
            except: pass
        mix_link = await asyncio.to_thread(upload_to_mixdrop, full_file)
        if mix_link: all_mix_links.append((label, mix_link))

        if bot_app:
            try: await bot_app.bot.send_message(chat_id=CHANNEL_ID, text=f"Splitting {label} into 45MB Parts...\n{title}")
            except: pass
        tg_parts = await split_and_send_telegram(bot_app.bot, full_file, title, label)
        total_tg_parts += tg_parts

        try: os.remove(full_file)
        except: pass

        await asyncio.sleep(3)
        if not await asyncio.to_thread(get_m3u8_link, url):
            break

    if bot_app:
        text = f"LIVE ENDED!\n\n{title}\n\nTotal Telegram Parts: {total_tg_parts}\n45MB Each\n\n"
        if all_mix_links:
            text += "MixDrop FULL Links:\n\n"
            for label, link in all_mix_links:
                text += f"{label}: {link}\n"
        text += "\nRecording Complete!\nThanks for Watching!"

        try:
            if thumb_path and os.path.exists(thumb_path):
                with open(thumb_path, 'rb') as photo:
                    sent = await bot_app.bot.send_photo(chat_id=CHANNEL_ID, photo=photo, caption=text)
                try: os.remove(thumb_path)
                except: pass
            else:
                sent = await bot_app.bot.send_message(chat_id=CHANNEL_ID, text=text)
            try:
                await bot_app.bot.pin_chat_message(chat_id=CHANNEL_ID, message_id=sent.message_id, disable_notification=True)
                print(f"Pinned: {title}")
            except Exception as e:
                print(f"Pin Failed (Bot Admin?): {e}")
        except Exception as e:
            print(f"Final Msg Failed: {e}")

    print(f"Finished: {title} - {total_tg_parts} Parts - Links: {all_mix_links}")

async def monitor_loop():
    await asyncio.sleep(10)
    while True:
        try:
            watchlist = load_watchlist()
            for item in watchlist:
                url = item['url']; title = item.get('title', 'Live')
                if url in recording_tasks: continue
                m3u8 = await asyncio.to_thread(get_m3u8_link, url)
                if m3u8:
                    real_title, thumb = await asyncio.to_thread(get_title, url)
                    if real_title and real_title != "Live": title = real_title
                    task = asyncio.create_task(record_live(url, title, thumb))
                    recording_tasks[url] = task
                    task.add_done_callback(lambda t, u=url: recording_tasks.pop(u, None))
        except Exception as e: print(f"Monitor Error: {e}")
        await asyncio.sleep(30)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg: return
    await msg.reply_text("Welcome!\n\nCartoon Live Auto Record Bot!\n\nCommands:\n/add <link> - Add Site\n/list - List Sites\n/remove <link> - Remove Site\n/live - Check Live\n/record <link> - Record if Live\n\nLive Started = Full Record!\nFull -> MixDrop\nFull -> 45MB Parts -> Channel!\nThumbnail + MixDrop Pin!\nLive Part 2 Auto!\nLive End = Auto Stop!\n\nReady! Send /add to Start!")

async def add_site(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not context.args:
        await msg.reply_text("Usage: /add <link>\n\nEx: /add https://example.com/live"); return
    url = context.args[0].strip()
    watchlist = load_watchlist()
    for item in watchlist:
        if item['url'] == url:
            await msg.reply_text("Already Added!"); return
    title, _ = await asyncio.to_thread(get_title, url)
    watchlist.append({'url': url, 'title': title}); save_watchlist(watchlist)
    await msg.reply_text(f"Added Successfully!\n\n{title}\n{url}\n\nRecord only when Live!\nFor instant start: /record {url}")

async def list_sites(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    watchlist = load_watchlist()
    if not watchlist:
        await msg.reply_text("No Sites Added Yet!\n\n/add <link> to Add!"); return
    text = "Watchlist:\n\n"
    for i, item in enumerate(watchlist, 1):
        status = "RECORDING" if item['url'] in recording_tasks else "Waiting..."
        text += f"{i}. {item.get('title','Live')}\n{status}\n{item['url']}\n\n"
    await msg.reply_text(text)

async def remove_site(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not context.args:
        await msg.reply_text("Usage: /remove <link>"); return
    url = context.args[0].strip()
    watchlist = load_watchlist()
    new_list = [x for x in watchlist if x['url'] != url]
    if len(new_list) == len(watchlist):
        await msg.reply_text("Not Found!"); return
    save_watchlist(new_list)
    await msg.reply_text(f"Removed!\n{url}")

async def live_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    watchlist = load_watchlist()
    if not watchlist:
        await msg.reply_text("Watchlist Empty!"); return
    await msg.reply_text("Checking Live...")
    text = "Live Status:\n\n"
    for item in watchlist:
        m3u8 = await asyncio.to_thread(get_m3u8_link, item['url'])
        if m3u8: text += f"LIVE - {item.get('title','Live')}\n"
        else: text += f"OFFLINE - {item.get('title','Live')}\n"
    await msg.reply_text(text)

async def record_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not context.args:
        await msg.reply_text("Usage: /record <link>\n\nEx: /record https://example.com/live"); return
    url = context.args[0].strip()
    if url in recording_tasks:
        await msg.reply_text("Already Recording!"); return
    await msg.reply_text("Checking if Live...")
    m3u8 = await asyncio.to_thread(get_m3u8_link, url)
    if not m3u8:
        await msg.reply_text("Not Live Yet.\n\nAuto Check runs every 30 seconds, will start automatically when Live!"); return
    title, thumb = await asyncio.to_thread(get_title, url)
    task = asyncio.create_task(record_live(url, title, thumb))
    recording_tasks[url] = task
    task.add_done_callback(lambda t, u=url: recording_tasks.pop(u, None))
    await msg.reply_text(f"Recording Started!\n\n{title}\nFull Recording...")

async def handle_user_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg: return
    try:
        if msg.video:
            await context.bot.send_video(chat_id=CHANNEL_ID, video=msg.video.file_id, caption=None)
        elif msg.document and msg.document.mime_type and msg.document.mime_type.startswith('video'):
            await context.bot.send_document(chat_id=CHANNEL_ID, document=msg.document.file_id, caption=None)
    except Exception as e: print(f"Video Forward Failed: {e}")

async def post_init(app):
    asyncio.create_task(monitor_loop())

def main():
    global bot_app
    threading.Thread(target=run_web, daemon=True).start()
    app = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    bot_app = app
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add_site))
    app.add_handler(CommandHandler("list", list_sites))
    app.add_handler(CommandHandler("remove", remove_site))
    app.add_handler(CommandHandler("live", live_now))
    app.add_handler(CommandHandler("record", record_now))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, handle_user_video))
    print(f"Bot Started on Port {PORT}...")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
