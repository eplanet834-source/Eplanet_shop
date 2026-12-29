import asyncio, html, logging, os, random, re, sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb

# ========= الإعدادات =========
TOKEN = os.getenv("BOT_TOKEN", "PUT_TOKEN_HERE")
ADMIN_ID = 9091475401
BARIDI_INFO = "RIP: 00799999004289079567"
FLEXY_INFO = "Flexy: 0655351905"
# =============================

db = sqlite3.connect(os.getenv("DB_PATH", "eplanet.db"))
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, username TEXT, lang TEXT DEFAULT 'ar');
CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name TEXT UNIQUE, image TEXT);
CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY, sid INTEGER, label TEXT, price INTEGER, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS orders(code TEXT PRIMARY KEY, uid INTEGER, item TEXT, base INTEGER, method TEXT,
 status TEXT DEFAULT 'pending', accepted INTEGER DEFAULT 0, proof TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
""")

SEED = {
 "👻 Snapchat+ Android": "2M:800,4M:1500,12M:2500",
 "👻 Snapchat+ iPhone": "1M:600,2M:850,4M:1400,12M:2500",
 "🎬 Netflix": "1M:850",
 "📦 Prime Video": "1M:600,2M:800,3M:1000",
 "📺 Shahid VIP Mobile/PC": "1M:600,3M:1300,12M:2600",
 "📺 Shahid VIP All devices + TV": "1M:1000,3M:1800,12M:4100",
 "📺 Shahid VIP Full (your email, 5 screens)": "1M:1800,3M:2600,12M:7600",
 "☁️ iCloud+ 50GB": "1M:750,2M:1150,3M:1600,6M:2400,12M:4100",
 "☁️ iCloud+ 200GB": "1M:1450,2M:2400,3M:3500,6M:6400,12M:11100",
 "✂️ CapCut Pro": "1M:900",
 "🍥 Crunchyroll Shared (Profile 1)": "1M:600,3M:1100,12M:1600",
 "🍥 Crunchyroll Personal (Profile 6)": "1M:1000,3M:2100,12M:3100",
 "🎵 Apple Music": "3M:2000,6M:3900,12M:7100",
 "🍎 Apple One": "1M:1400,2M:2100,3M:3000",
 "✈️ Telegram Premium": "Premium:900",
}
if not db.execute("SELECT 1 FROM services").fetchone():
    for name, plans in SEED.items():
        sid = db.execute("INSERT INTO services(name) VALUES(?)", (name,)).lastrowid
        for p in plans.split(","):
            label, price = p.split(":")
            db.execute("INSERT INTO plans(sid,label,price) VALUES(?,?,?)", (sid, label, int(price)))
    db.commit()

T = {
 "ar": dict(hi="🪐 مرحباً بك في <b>E_PLANET</b>\nاختر خدمتك:", gift="🎁 بطاقة iTunes", mine="🧾 طلباتي",
   country="اكتب اسم الدولة:", value="اكتب قيمة البطاقة:", method="اختر طريقة الدفع:", month="شهر",
   sent="✅ طلبك <code>{}</code> قيد المراجعة. لا تدفع قبل تأكيد التوفر.",
   pay="✅ الطلب <code>{}</code> متوفر\nالمبلغ: <b>{} دج</b>\n{}\nبعد الدفع أرسل صورة الإثبات هنا.",
   proof="📥 وصل الإثبات، ننتظر تأكيد الإدارة.", noorder="لا يوجد طلب ينتظر الدفع.", status="الطلب <code>{}</code>: {}"),
 "fr": dict(hi="🪐 Bienvenue chez <b>E_PLANET</b>\nChoisissez un service :", gift="🎁 Carte iTunes", mine="🧾 Mes commandes",
   country="Écrivez le pays :", value="Écrivez la valeur de la carte :", method="Mode de paiement :", month="mois",
   sent="✅ Commande <code>{}</code> en vérification. Ne payez pas avant confirmation.",
   pay="✅ Commande <code>{}</code> disponible\nMontant : <b>{} DA</b>\n{}\nAprès paiement, envoyez la preuve ici.",
   proof="📥 Preuve reçue, en attente de validation.", noorder="Aucune commande en attente de paiement.", status="Commande <code>{}</code> : {}"),
 "en": dict(hi="🪐 Welcome to <b>E_PLANET</b>\nChoose a service:", gift="🎁 iTunes Gift Card", mine="🧾 My orders",
   country="Type the country:", value="Type the card value:", method="Payment method:", month="month(s)",
   sent="✅ Order <code>{}</code> is under review. Do not pay before confirmation.",
   pay="✅ Order <code>{}</code> is available\nAmount: <b>{} DZD</b>\n{}\nAfter paying, send your proof here.",
   proof="📥 Proof received, awaiting admin confirmation.", noorder="No order is awaiting payment.", status="Order <code>{}</code>: {}"),
}

class Gift(StatesGroup):
    country = State()
    value = State()

dp = Dispatcher()
esc = html.escape

def q(sql, *a):
    cur = db.execute(sql, a)
    rows = cur.fetchall()
    db.commit()
    return rows

def one(sql, *a):
    r = q(sql, *a)
    return r[0] if r else None

def lang(uid):
    u = one("SELECT lang FROM users WHERE id=?", uid)
    return u["lang"] if u else "ar"

def kb(*rows):
    return Kb(inline_keyboard=[[Btn(text=t, callback_data=d) for t, d in r] for r in rows])

def show(label, lg):
    return re.sub(r"(\d+)M$", lambda m: f"{m[1]} {T[lg]['month']}", label)

def flexy(p):
    return (p * 116 + 50) // 100

def total(o):
    return flexy(o["base"]) if o["method"] == "flexy" else o["base"]

def menu(lg):
    rows = [[(s["name"], f"s:{s['id']}")] for s in q(
        "SELECT * FROM services WHERE id IN (SELECT sid FROM plans WHERE active=1)")]
    return kb(*rows, [(T[lg]["gift"], "gift")], [(T[lg]["mine"], "mine")],
              [("العربية", "l:ar"), ("Français", "l:fr"), ("English", "l:en")])

def admin_kb(code):
    return kb([("✅ قبول/متوفر", f"a:ok:{code}"), ("❌ رفض", f"a:rejected:{code}")],
              [("💰 مدفوع", f"a:paid:{code}"), ("⚙️ جاري", f"a:processing:{code}")],
              [("🏁 مكتمل", f"a:completed:{code}"), ("⏳ معلق", f"a:pending:{code}")])

def card(o):
    u = one("SELECT * FROM users WHERE id=?", o["uid"])
    price = f"{total(o)} DA" if o["base"] else f"بدون سعر: /quote {o['code']} 5000"
    return (f"🧾 <code>{o['code']}</code> | {o['status']}\n{esc(o['item'])}\n{o['method']} | {price}\n"
            f"👤 {esc(u['name'])} @{u['username'] or '-'} (<code>{u['id']}</code>)\n{o['created']} UTC")

async def new_order(bot, uid, item, base, method):
    while True:
        code = f"EP-{random.randint(10000, 99999)}"
        if not one("SELECT 1 FROM orders WHERE code=?", code):
            break
    q("INSERT INTO orders(code,uid,item,base,method) VALUES(?,?,?,?,?)", code, uid, item, base, method)
    await bot.send_message(uid, T[lang(uid)]["sent"].format(code))
    await bot.send_message(ADMIN_ID, "🔔 طلب جديد\n" + card(one("SELECT * FROM orders WHERE code=?", code)),
                           reply_markup=admin_kb(code))

@dp.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    u = m.from_user
    q("INSERT INTO users(id,name,username) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, username=excluded.username",
      u.id, u.full_name, u.username)
    lg = lang(u.id)
    await m.answer(T[lg]["hi"], reply_markup=menu(lg))

# ---------- لوحة الإدارة ----------
admin = F.from_user.id == ADMIN_ID

@dp.message(Command("admin"), admin)
async def panel(m: Message):
    await m.answer("👑 <b>لوحة الإدارة</b>\n/orders آخر الطلبات\n/order EP-12345 بحث\n/quote EP-12345 5000 تسعير بطاقة\n"
                   "/gifts طلبات البطاقات\n/stats الإحصائيات\n/plans الأسعار\n/price 3 900 تغيير سعر\n/delplan 3 حذف عرض\n"
                   "/add الخدمة | 1M | 900\nلصورة خدمة: أرسل صورة وتعليقها /image رقم_الخدمة (الأرقام في /plans)")

@dp.message(Command("orders", "gifts"), admin)
async def orders(m: Message, command: CommandObject):
    where = "WHERE item LIKE 'Gift%'" if command.command == "gifts" else ""
    rows = q(f"SELECT * FROM orders {where} ORDER BY rowid DESC LIMIT 10")
    for o in rows:
        await m.answer(card(o), reply_markup=admin_kb(o["code"]))
    if not rows:
        await m.answer("لا توجد طلبات.")

@dp.message(Command("order"), admin)
async def find(m: Message, command: CommandObject):
    o = one("SELECT * FROM orders WHERE code=?", (command.args or "").strip().upper())
    if not o:
        return await m.answer("غير موجود.")
    await m.answer(card(o), reply_markup=admin_kb(o["code"]))
    if o["proof"]:
        kind, fid = o["proof"].split(":", 1)
        await (m.answer_photo(fid) if kind == "photo" else m.answer_document(fid))

@dp.message(Command("stats"), admin)
async def stats(m: Message):
    done = q("SELECT * FROM orders WHERE status='completed'")
    by = "\n".join(f"{r['status']}: {r['n']}" for r in q("SELECT status, COUNT(*) n FROM orders GROUP BY status"))
    top = "\n".join(f"{esc(r['item'])}: {r['n']}" for r in q(
        "SELECT item, COUNT(*) n FROM orders WHERE status='completed' GROUP BY item ORDER BY n DESC LIMIT 5"))
    users = one("SELECT COUNT(*) n FROM users")["n"]
    await m.answer(f"👥 {users}\n💵 {sum(map(total, done))} DA\n{by}\n\n🏆\n{top}")

@dp.message(Command("plans"), admin)
async def plans(m: Message):
    for s in q("SELECT * FROM services"):
        lines = "\n".join(f"  #{p['id']} {p['label']} = {p['price']}" for p in
                          q("SELECT * FROM plans WHERE sid=? AND active=1", s["id"]))
        await m.answer(f"<b>خدمة {s['id']}</b>: {esc(s['name'])}\n{lines}")

@dp.message(Command("price", "delplan", "add", "quote"), admin)
async def edit(m: Message, command: CommandObject):
    try:
        c, args = command.command, command.args or ""
        if c == "price":
            pid, price = map(int, args.split())
            q("UPDATE plans SET price=? WHERE id=?", price, pid)
        elif c == "delplan":
            q("UPDATE plans SET active=0 WHERE id=?", int(args))
        elif c == "add":
            name, label, price = [x.strip() for x in args.split("|")]
            price = int(price)
            q("INSERT OR IGNORE INTO services(name) VALUES(?)", name)
            sid = one("SELECT id FROM services WHERE name=?", name)["id"]
            q("INSERT INTO plans(sid,label,price) VALUES(?,?,?)", sid, label, price)
        else:
            code, price = args.split()
            q("UPDATE orders SET base=? WHERE code=? AND accepted=0", int(price), code.upper())
            o = one("SELECT * FROM orders WHERE code=?", code.upper())
            return await m.answer(card(o), reply_markup=admin_kb(o["code"]))
        await m.answer("✅ تم")
    except (ValueError, TypeError):
        await m.answer("صيغة خاطئة، راجع /admin")

@dp.message(F.photo, F.caption.startswith("/image"), admin)
async def set_image(m: Message):
    parts = m.caption.split()
    if len(parts) != 2 or not parts[1].isdigit():
        return await m.answer("مثال: /image 3")
    q("UPDATE services SET image=? WHERE id=?", m.photo[-1].file_id, int(parts[1]))
    await m.answer("✅ تم حفظ الصورة")

@dp.callback_query(F.data.startswith("a:"), admin)
async def set_status(c: CallbackQuery, bot: Bot):
    _, action, code = c.data.split(":")
    o = one("SELECT * FROM orders WHERE code=?", code)
    lg = lang(o["uid"])
    if action == "ok":
        if not o["base"]:
            return await c.answer("سعّر البطاقة أولاً: /quote", show_alert=True)
        if o["status"] != "pending":
            return await c.answer("الطلب ليس معلقاً", show_alert=True)
        q("UPDATE orders SET accepted=1 WHERE code=?", code)
        info = FLEXY_INFO if o["method"] == "flexy" else BARIDI_INFO
        await bot.send_message(o["uid"], T[lg]["pay"].format(code, total(o), info))
    else:
        if action in ("processing", "completed") and o["status"] not in ("paid", "processing"):
            return await c.answer("أكد الدفع أولاً (مدفوع)", show_alert=True)
        if action == "paid" and not o["accepted"]:
            return await c.answer("اقبل الطلب أولاً", show_alert=True)
        q("UPDATE orders SET status=?, accepted=CASE WHEN ?='rejected' THEN 0 ELSE accepted END WHERE code=?", action, action, code)
        await bot.send_message(o["uid"], T[lg]["status"].format(code, action))
    await c.answer("✅")

# ---------- الزبون ----------
@dp.callback_query(F.data.startswith("l:"))
async def set_lang(c: CallbackQuery):
    lg = c.data[2:]
    q("UPDATE users SET lang=? WHERE id=?", lg, c.from_user.id)
    await c.message.answer(T[lg]["hi"], reply_markup=menu(lg))
    await c.answer()

@dp.callback_query(F.data.startswith("s:"))
async def service(c: CallbackQuery):
    lg = lang(c.from_user.id)
    s = one("SELECT * FROM services WHERE id=?", int(c.data[2:]))
    rows = [[(f"{show(p['label'], lg)} — {p['price']} DA", f"p:{p['id']}")] for p in
            q("SELECT * FROM plans WHERE sid=? AND active=1", s["id"])]
    text, markup = f"<b>{esc(s['name'])}</b>", kb(*rows)
    if s["image"]:
        await c.message.answer_photo(s["image"], caption=text, reply_markup=markup)
    else:
        await c.message.answer(text, reply_markup=markup)
    await c.answer()

@dp.callback_query(F.data.startswith("p:"))
async def plan(c: CallbackQuery):
    lg = lang(c.from_user.id)
    p = one("SELECT * FROM plans WHERE id=? AND active=1", int(c.data[2:]))
    if p:
        await c.message.answer(T[lg]["method"], reply_markup=kb(
            [(f"BaridiMob — {p['price']} DA", f"m:{p['id']}:baridimob")],
            [(f"Flexy — {flexy(p['price'])} DA", f"m:{p['id']}:flexy")]))
    await c.answer()

@dp.callback_query(F.data.startswith("m:"))
async def method(c: CallbackQuery, bot: Bot):
    _, pid, mth = c.data.split(":")
    p = one("SELECT p.*, s.name FROM plans p JOIN services s ON s.id=p.sid WHERE p.id=? AND active=1", int(pid))
    await c.answer()
    if p:
        await c.message.edit_reply_markup()
        await new_order(bot, c.from_user.id, f"{p['name']} — {p['label']}", p["price"], mth)

@dp.callback_query(F.data == "gift")
async def gift(c: CallbackQuery, state: FSMContext):
    await state.set_state(Gift.country)
    await c.message.answer(T[lang(c.from_user.id)]["country"])
    await c.answer()

@dp.message(Gift.country, F.text)
async def country(m: Message, state: FSMContext):
    await state.update_data(country=m.text[:60])
    await state.set_state(Gift.value)
    await m.answer(T[lang(m.from_user.id)]["value"])

@dp.message(Gift.value, F.text)
async def value(m: Message, state: FSMContext):
    await state.update_data(value=m.text[:40])
    await state.set_state(None)
    await m.answer(T[lang(m.from_user.id)]["method"], reply_markup=kb(
        [("BaridiMob", "g:baridimob")], [("Flexy (+16%)", "g:flexy")]))

@dp.callback_query(F.data.startswith("g:"))
async def gift_order(c: CallbackQuery, state: FSMContext, bot: Bot):
    d = await state.get_data()
    await c.answer()
    if "value" in d:
        await state.clear()
        await new_order(bot, c.from_user.id, f"Gift Card {d['country']} — {d['value']}", 0, c.data[2:])

@dp.callback_query(F.data == "mine")
async def mine(c: CallbackQuery):
    rows = q("SELECT * FROM orders WHERE uid=? ORDER BY rowid DESC LIMIT 10", c.from_user.id)
    await c.message.answer("\n".join(f"<code>{o['code']}</code> {esc(o['item'])} — {o['status']}" for o in rows) or "—")
    await c.answer()

@dp.message(StateFilter(None), F.photo | F.document)
async def proof(m: Message, bot: Bot):
    lg = lang(m.from_user.id)
    o = one("SELECT * FROM orders WHERE uid=? AND accepted=1 AND status='pending' ORDER BY rowid DESC", m.from_user.id)
    if not o:
        return await m.answer(T[lg]["noorder"])
    fid = f"photo:{m.photo[-1].file_id}" if m.photo else f"doc:{m.document.file_id}"
    q("UPDATE orders SET proof=? WHERE code=?", fid, o["code"])
    await m.forward(ADMIN_ID)
    await bot.send_message(ADMIN_ID, "📎 إثبات دفع\n" + card(o), reply_markup=admin_kb(o["code"]))
    await m.answer(T[lg]["proof"])

async def main():
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML")))

if __name__ == "__main__":
    asyncio.run(main())
