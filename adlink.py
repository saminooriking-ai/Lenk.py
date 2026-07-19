import asyncio
import logging
import sqlite3
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# ================= دیتابیس =================
conn = sqlite3.connect('bot_db.sqlite', check_same_thread=False)
c = conn.cursor()
c.executescript('''
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, lang TEXT, coins INTEGER DEFAULT 0, ref_by INTEGER);
CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS links (id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, type TEXT, category TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS admins (id INTEGER PRIMARY KEY);
''')
conn.commit()

# تنظیم ادمین اصلی و کانال پیش‌فرض عضویت اجباری
ADMIN_ID = 7575502917
c.execute("INSERT OR IGNORE INTO admins (id) VALUES (?)", (ADMIN_ID,))
c.execute("INSERT OR IGNORE INTO channels (channel_id) VALUES (?)", ("@noori_team_810",))
conn.commit()

# ================= تنظیمات ربات =================
TOKEN = "8744960266:AAHbzMDZAUADVGEkgRvy328_UxVa2vo5xAs" # توکن خود را اینجا بگذارید
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
router = Router()

# ================= وضعیت‌ها (FSM) =================
class BotStates(StatesGroup):
    waiting_for_link = State()
    waiting_for_category = State()
    waiting_for_support = State()
    waiting_for_broadcast = State()
    
    reg_cost = State()
    reg_platform = State()
    reg_type = State()

# ================= لیست دسته‌بندی‌ها (موضوعات) =================
CATEGORIES = [
    "هک", "آموزش", "تکنولوژی", "سرگرمی", "اخبار", 
    "ورزش", "فیلم", "موسیقی", "بازی", "مذهبی", 
    "آشپزی", "فروشگاه", "سلامتی", "کتاب", "متفرقه"
]

# ================= دیکشنری زبان‌ها =================
LANG = {
    "dr": {
        "fsub_msg": "برای استفاده از ربات اول به کانال های ما عضو شده بعد گزینه عضو شده را کلیک کنید:",
        "fsub_btn": "عضو شدم ✅",
        "main_menu": "سلام کاربر عزیز {name}\n\nبه ربات ثبت لینک واتساپ و تلگرام خوش آمدید ✅\n\nبا استفاده از این ربات شما میتوانید به راحتی برای کانال یا گروه خود ممبر جمع کنید\n\nDEV : NOORI_SAHIB\n\nاز مینو زیر استفاده کنید ❗",
        "btn_reg_channel": "ثبت کانال",
        "btn_reg_group": "ثبت گروه",
        "btn_saved_links": "لینک های ثبت شده",
        "btn_support": "پشتیبانی",
        "no_coins": "سلام دوست عزیز ❗\n\nشما برای استفاده از این دکمه نیاز به {cost} سکه دارید\n\nلینک شما برای دعوت:\nhttps://t.me/{bot_user}?start=ref_{ref_id}\n\nسکه شما : {coins}\nتوجه : شما با هر دعوت یک امتیاز دریافت میکنید",
        "btn_creator": "سازنده",
        "btn_back": "🔙 بازگشت به مینو",
        "choose_platform": "کدام پلتفرم را انتخاب میکنید؟",
        "send_link": "لینک {type} که میخاید در ربات ثبت کنید را ارسال کنید:",
        "choose_cat": "موضوع لینک خود را انتخاب کنید:",
        "link_saved": "لینک شما با موفقیت در سیستم ثبت شد! ✅",
        "support_prompt": "سلام! متنی که میخواهید برای رییس نوری ارسال کنید را بفرستید:",
        "support_sent": "پیام شما ارسال شد.",
        "admin_reply": "پاسخ پشتیبانی:\n\n{text}"
    },
    "en": {
        "fsub_msg": "To use the bot, please join our channels first and then click joined:",
        "fsub_btn": "I Joined ✅",
        "main_menu": "Hello dear user {name}\n\nWelcome to the Link Registration Bot ✅\n\nYou can easily gather members for your channel or group.\n\nDEV : NOORI_SAHIB\n\nPlease use the menu below ❗",
        "btn_reg_channel": "Register Channel",
        "btn_reg_group": "Register Group",
        "btn_saved_links": "Registered Links",
        "btn_support": "Support",
        "no_coins": "Hello dear friend ❗\n\nYou need {cost} coins for this.\n\nYour invite link:\nhttps://t.me/{bot_user}?start=ref_{ref_id}\n\nYour coins: {coins}\nNote: 1 coin per invite.",
        "btn_creator": "Creator",
        "btn_back": "🔙 Back",
        "choose_platform": "Choose WhatsApp or Telegram:",
        "send_link": "Send the {type} link you want to register:",
        "choose_cat": "Select the category:",
        "link_saved": "Link registered successfully! ✅",
        "support_prompt": "Send the message you want to send to Boss Noori:",
        "support_sent": "Message sent.",
        "admin_reply": "Admin Reply:\n\n{text}"
    }
}

def get_lang(user_id):
    c.execute("SELECT lang FROM users WHERE id=?", (user_id,))
    res = c.fetchone()
    return res[0] if res and res[0] else "dr"

def get_text(user_id, key, **kwargs):
    l = get_lang(user_id)
    return LANG[l].get(key, LANG["dr"][key]).format(**kwargs)

# ================= توابع کیبورد =================
def lang_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="دری 🇦🇫", callback_data="setlang_dr"),
         InlineKeyboardButton(text="English 🇺🇸", callback_data="setlang_en")]
    ])

def main_menu_kb(user_id):
    l = get_lang(user_id)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=LANG[l]["btn_reg_channel"], callback_data="reg_channel"),
         InlineKeyboardButton(text=LANG[l]["btn_reg_group"], callback_data="reg_group")],
        [InlineKeyboardButton(text=LANG[l]["btn_saved_links"], callback_data="saved_links"),
         InlineKeyboardButton(text=LANG[l]["btn_support"], callback_data="support")]
    ])

def creator_back_kb(user_id):
    l = get_lang(user_id)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=LANG[l]["btn_creator"], url="https://t.me/NOORI_SAHIB_810")],
        [InlineKeyboardButton(text=LANG[l]["btn_back"], callback_data="back_to_main")]
    ])

def platform_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="WhatsApp", callback_data="plat_WhatsApp"),
         InlineKeyboardButton(text="Telegram", callback_data="plat_Telegram")],
        [InlineKeyboardButton(text="🔙", callback_data="back_to_main")]
    ])

def cat_kb(prefix="cat_"):
    buttons = []
    row = []
    for i, cat in enumerate(CATEGORIES):
        row.append(InlineKeyboardButton(text=cat, callback_data=f"{prefix}{i}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row: buttons.append(row)
    buttons.append([InlineKeyboardButton(text="🔙", callback_data="back_to_main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ================= توابع بررسی عضویت اجباری =================
async def check_fsub(user_id):
    c.execute("SELECT channel_id FROM channels")
    channels = c.fetchall()
    not_joined = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(chat_id=ch[0], user_id=user_id)
            if member.status in ['left', 'kicked']:
                not_joined.append(ch[0])
        except:
            not_joined.append(ch[0])
    return not_joined

async def send_fsub_msg(message: Message, user_id: int, not_joined: list):
    buttons = []
    for i, ch in enumerate(not_joined):
        link = f"https://t.me/{ch.replace('@','')}"
        buttons.append([InlineKeyboardButton(text=f"کانال {i+1}", url=link)])
    buttons.append([InlineKeyboardButton(text=get_text(user_id, "fsub_btn"), callback_data="check_join")])
    await bot.send_message(user_id, get_text(user_id, "fsub_msg"), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

# ================= هندلرهای اصلی =================
@router.message(CommandStart())
async def start_cmd(message: Message, command: Command):
    user_id = message.from_user.id
    ref_by = None
    if command.args and command.args.startswith("ref_"):
        try: ref_by = int(command.args.split("_")[1])
        except: pass
            
    c.execute("SELECT id FROM users WHERE id=?", (user_id,))
    if not c.fetchone():
        c.execute("INSERT INTO users (id, lang, ref_by) VALUES (?, ?, ?)", (user_id, None, ref_by))
        if ref_by and ref_by != user_id:
            c.execute("UPDATE users SET coins = coins + 1 WHERE id=?", (ref_by,))
            try: await bot.send_message(ref_by, "🎉 یک نفر با لینک شما وارد شد و 1 امتیاز دریافت کردید!")
            except: pass
        conn.commit()
    await message.answer("زبان خود را انتخاب کنید\nSELECT YOUR LANGUAGE", reply_markup=lang_kb())

@router.callback_query(F.data.startswith("setlang_"))
async def set_lang_cq(call: CallbackQuery):
    lang = call.data.split("_")[1]
    c.execute("UPDATE users SET lang=? WHERE id=?", (lang, call.from_user.id))
    conn.commit()
    await call.message.delete()
    
    not_joined = await check_fsub(call.from_user.id)
    if not_joined:
        await send_fsub_msg(call.message, call.from_user.id, not_joined)
    else:
        text = get_text(call.from_user.id, "main_menu", name=call.from_user.first_name)
        await call.message.answer(text, reply_markup=main_menu_kb(call.from_user.id))

@router.callback_query(F.data == "check_join")
async def check_join_cq(call: CallbackQuery):
    not_joined = await check_fsub(call.from_user.id)
    if not_joined:
        await call.answer("❌ هنوز عضو تمام کانال‌ها نشده‌اید!", show_alert=True)
    else:
        await call.message.delete()
        text = get_text(call.from_user.id, "main_menu", name=call.from_user.first_name)
        await call.message.answer(text, reply_markup=main_menu_kb(call.from_user.id))

# ================= هندلرهای ثبت کانال و گروه =================
@router.callback_query(F.data.in_(["reg_channel", "reg_group"]))
async def register_btn(call: CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    not_joined = await check_fsub(user_id)
    if not_joined:
        await call.message.delete()
        return await send_fsub_msg(call.message, user_id, not_joined)

    is_group = call.data == "reg_group"
    cost = 5 if is_group else 3
    req_type = "گروه" if is_group else "کانال"
    
    c.execute("SELECT coins FROM users WHERE id=?", (user_id,))
    coins = c.fetchone()[0]
    
    if coins < cost:
        bot_user = (await bot.get_me()).username
        # رفع خطای TypeError با تغییر نام پارامتر در دیکشنری و ارسال آن با نام صحیح
        text = get_text(user_id, "no_coins", cost=cost, bot_user=bot_user, ref_id=user_id, coins=coins)
        await call.message.edit_text(text, reply_markup=creator_back_kb(user_id))
    else:
        await state.update_data(reg_cost=cost, reg_type=req_type)
        await call.message.edit_text(get_text(user_id, "choose_platform"), reply_markup=platform_kb())

@router.callback_query(F.data.startswith("plat_"))
async def plat_cq(call: CallbackQuery, state: FSMContext):
    plat = call.data.split("_")[1]
    await state.update_data(reg_platform=plat)
    data = await state.get_data()
    req_type = data.get('reg_type', 'کانال')
    await call.message.edit_text(get_text(call.from_user.id, "send_link", type=req_type))
    await state.set_state(BotStates.waiting_for_link)

@router.message(StateFilter(BotStates.waiting_for_link))
async def link_received(message: Message, state: FSMContext):
    await state.update_data(link=message.text)
    await message.answer(get_text(message.from_user.id, "choose_cat"), reply_markup=cat_kb(prefix="setcat_"))
    await state.set_state(BotStates.waiting_for_category)

@router.callback_query(StateFilter(BotStates.waiting_for_category), F.data.startswith("setcat_"))
async def cat_received(call: CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split("_")[1])
    cat_name = CATEGORIES[cat_id]
    data = await state.get_data()
    
    c.execute("UPDATE users SET coins = coins - ? WHERE id=?", (data['reg_cost'], call.from_user.id))
    c.execute("INSERT INTO links (platform, type, category, url) VALUES (?, ?, ?, ?)", 
              (data['reg_platform'], data['reg_type'], cat_name, data['link']))
    conn.commit()
    
    await call.message.edit_text(get_text(call.from_user.id, "link_saved"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=get_text(call.from_user.id, "btn_back"), callback_data="back_to_main")]]))
    await state.clear()

# ================= مشاهده لینک‌ها (با دسته‌بندی و قطار ۳ تایی) =================
@router.callback_query(F.data == "saved_links")
async def view_links_btn(call: CallbackQuery):
    kb = platform_kb().model_copy(update={"inline_keyboard": [
        [InlineKeyboardButton(text="WhatsApp", callback_data="vplat_WhatsApp"), InlineKeyboardButton(text="Telegram", callback_data="vplat_Telegram")],
        [InlineKeyboardButton(text=get_text(call.from_user.id, "btn_back"), callback_data="back_to_main")]
    ]})
    await call.message.edit_text(get_text(call.from_user.id, "choose_platform"), reply_markup=kb)

@router.callback_query(F.data.startswith("vplat_"))
async def view_plat(call: CallbackQuery):
    plat = call.data.split("_")[1]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="گروه / Group", callback_data=f"vtype_{plat}_گروه"),
         InlineKeyboardButton(text="کانال / Channel", callback_data=f"vtype_{plat}_کانال")],
        [InlineKeyboardButton(text=get_text(call.from_user.id, "btn_back"), callback_data="back_to_main")]
    ])
    await call.message.edit_text("نوع را انتخاب کنید / Select Type:", reply_markup=kb)

@router.callback_query(F.data.startswith("vtype_"))
async def view_type(call: CallbackQuery):
    _, plat, req_type = call.data.split("_")
    # اینجا از کاربر میخواهد موضوع مورد نظر برای جستجو را انتخاب کند
    await call.message.edit_text(get_text(call.from_user.id, "choose_cat"), reply_markup=cat_kb(prefix=f"vcat_{plat}_{req_type}_"))

@router.callback_query(F.data.startswith("vcat_"))
async def view_cat(call: CallbackQuery):
    parts = call.data.split("_")
    plat, req_type, cat_id = parts[1], parts[2], int(parts[3])
    cat_name = CATEGORIES[cat_id]
    
    c.execute("SELECT url FROM links WHERE platform=? AND type=? AND category=?", (plat, req_type, cat_name))
    links = c.fetchall()
    
    if not links:
        return await call.answer("موردی یافت نشد!", show_alert=True)
        
    buttons = []
    row = []
    # چیدمان لینک‌ها به صورت قطار متوالی، در هر ردیف ۳ لینک
    for i, (url,) in enumerate(links):
        row.append(InlineKeyboardButton(text=f"لینک {i+1}", url=url))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row: buttons.append(row)
        
    buttons.append([InlineKeyboardButton(text=get_text(call.from_user.id, "btn_back"), callback_data="back_to_main")])
    await call.message.edit_text(f"موضوع: {cat_name}\nنوع: {plat} - {req_type}", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

@router.callback_query(F.data == "back_to_main")
async def back_cq(call: CallbackQuery, state: FSMContext):
    await state.clear()
    text = get_text(call.from_user.id, "main_menu", name=call.from_user.first_name)
    await call.message.edit_text(text, reply_markup=main_menu_kb(call.from_user.id))

# ================= پشتیبانی =================
@router.callback_query(F.data == "support")
async def support_btn(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text(get_text(call.from_user.id, "support_prompt"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=get_text(call.from_user.id, "btn_back"), callback_data="back_to_main")]]))
    await state.set_state(BotStates.waiting_for_support)

@router.message(StateFilter(BotStates.waiting_for_support))
async def support_recv(message: Message, state: FSMContext):
    await bot.forward_message(chat_id=ADMIN_ID, from_chat_id=message.chat.id, message_id=message.message_id)
    await message.answer(get_text(message.from_user.id, "support_sent"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=get_text(message.from_user.id, "btn_back"), callback_data="back_to_main")]]))
    await state.clear()

@router.message(F.reply_to_message)
async def admin_reply(message: Message):
    if message.from_user.id == ADMIN_ID and message.reply_to_message.forward_from:
        target_id = message.reply_to_message.forward_from.id
        reply_text = get_text(target_id, "admin_reply", text=message.text)
        try:
            await bot.send_message(target_id, reply_text)
            await message.answer("پاسخ شما برای کاربر ارسال شد ✅")
        except:
            pass

# ================= دستورات مخفی ادمین =================
def is_admin(user_id):
    c.execute("SELECT id FROM admins WHERE id=?", (user_id,))
    return bool(c.fetchone())

@router.message(Command("add_fsub"))
async def add_fsub(message: Message, command: Command):
    if not is_admin(message.from_user.id): return
    if command.args:
        ch = command.args if command.args.startswith("@") else "@" + command.args
        c.execute("INSERT OR IGNORE INTO channels (channel_id) VALUES (?)", (ch,))
        conn.commit()
        await message.answer(f"کانال {ch} به عضویت اجباری اضافه شد ✅")

@router.message(Command("del_fsub"))
async def del_fsub(message: Message, command: Command):
    if not is_admin(message.from_user.id): return
    if command.args:
        ch = command.args if command.args.startswith("@") else "@" + command.args
        c.execute("DELETE FROM channels WHERE channel_id=?", (ch,))
        conn.commit()
        await message.answer(f"کانال {ch} از عضویت اجباری حذف شد 🗑")

@router.message(Command("stats"))
async def stats_cmd(message: Message):
    if not is_admin(message.from_user.id): return
    c.execute("SELECT COUNT(*) FROM users")
    users = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM links")
    links = c.fetchone()[0]
    await message.answer(f"📊 آمار ربات:\n\nکاربران: {users}\nلینک‌های ثبت شده: {links}")

@router.message(Command("add_coin"))
async def add_coin(message: Message, command: Command):
    if not is_admin(message.from_user.id): return
    try:
        user_id, amount = command.args.split()
        c.execute("UPDATE users SET coins = coins + ? WHERE id=?", (int(amount), int(user_id)))
        conn.commit()
        await message.answer(f"✅ {amount} سکه به کاربر {user_id} اضافه شد.")
    except:
        pass

@router.message(Command("broadcast"))
async def broadcast_cmd(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await message.answer("لطفاً فایل یا پیام خود را برای ارسال همگانی بفرستید:")
    await state.set_state(BotStates.waiting_for_broadcast)

@router.message(StateFilter(BotStates.waiting_for_broadcast))
async def do_broadcast(message: Message, state: FSMContext):
    c.execute("SELECT id FROM users")
    users = c.fetchall()
    sent = 0
    await message.answer("در حال ارسال... ⏳")
    for u in users:
        try:
            await message.copy_to(chat_id=u[0])
            sent += 1
            await asyncio.sleep(0.05)
        except: pass
    await message.answer(f"✅ ارسال همگانی موفق: {sent}")
    await state.clear()

# ================= حلقه اصلی اجرا =================
async def main():
    dp.include_router(router)
    print("Bot is ready...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

