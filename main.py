import json
import base64
import qrcode
from uuid import uuid4
from pathlib import Path
from io import BytesIO

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# =========================
#   BOT TOKEN
# =========================
TOKEN = "8793482183:AAEGUa7ZEURP26N34DzKvrudnndC3q7apBk"

# =========================
#   STORAGE
# =========================
DB_PATH = Path("ultra_inbounds.json")


def load_db():
    if not DB_PATH.exists():
        return []
    try:
        with DB_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_db(inbounds):
    with DB_PATH.open("w", encoding="utf-8") as f:
        json.dump(inbounds, f, ensure_ascii=False, indent=2)


def add_inbound(inb: dict):
    inbounds = load_db()
    inbounds.append(inb)
    save_db(inbounds)


def delete_inbound(in_id: str):
    inbounds = load_db()
    inbounds = [i for i in inbounds if i.get("id") != in_id]
    save_db(inbounds)


def find_inbound(in_id: str):
    inbounds = load_db()
    for i in inbounds:
        if i.get("id") == in_id:
            return i
    return None


# =========================
#   CONFIG BUILDERS
# =========================

def build_vless_reality(inb):
    uuid_val = inb["uuid"]
    host = inb["host"]
    port = inb["port"]
    remark = inb["remark"]

    return (
        f"vless://{uuid_val}@{host}:{port}"
        f"?security=reality&fp=chrome&encryption=none"
        f"#REZA_GROOTZ_{remark}"
    )


def build_trojan(inb):
    uuid_val = inb["uuid"]
    host = inb["host"]
    port = inb["port"]
    remark = inb["remark"]

    return (
        f"trojan://{uuid_val}@{host}:{port}"
        f"?security=tls#REZA_GROOTZ_{remark}"
    )


def build_vmess(inb):
    vmess_json = {
        "v": "2",
        "ps": f"REZA_GROOTZ_{inb['remark']}",
        "add": inb["host"],
        "port": inb["port"],
        "id": inb["uuid"],
        "aid": "0",
        "net": "tcp",
        "type": "none",
        "tls": "tls"
    }
    raw = json.dumps(vmess_json)
    return "vmess://" + base64.b64encode(raw.encode()).decode()


def build_all_configs(inb):
    return {
        "vless_reality": build_vless_reality(inb),
        "trojan": build_trojan(inb),
        "vmess": build_vmess(inb)
    }


def generate_qr(text):
    img = qrcode.make(text)
    bio = BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    return bio


# =========================
#   UI
# =========================

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📡 لیست اینباوندها", callback_data="menu_list")],
        [InlineKeyboardButton("➕ ساخت اینباوند جدید", callback_data="menu_new")],
        [InlineKeyboardButton("⚡ ساخت کانفیگ", callback_data="menu_build")],
        [InlineKeyboardButton("🎨 QR کانفیگ", callback_data="menu_qr")],
        [InlineKeyboardButton("❌ خروج", callback_data="menu_exit")],
    ])


def inbounds_keyboard(mode="view"):
    inbounds = load_db()
    rows = []
    for inb in inbounds:
        cb = f"in_{mode}:{inb['id']}"
        rows.append([InlineKeyboardButton(f"{inb['remark']} — {inb['port']}", callback_data=cb)])
    rows.append([InlineKeyboardButton("⬅️ بازگشت", callback_data="back_main")])
    return InlineKeyboardMarkup(rows)


def inbound_view_keyboard(in_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ ساخت کانفیگ", callback_data=f"in_build:{in_id}")],
        [InlineKeyboardButton("🎨 QR کانفیگ", callback_data=f"in_qr:{in_id}")],
        [InlineKeyboardButton("🗑 حذف", callback_data=f"in_del:{in_id}")],
        [InlineKeyboardButton("⬅️ بازگشت", callback_data="menu_list")],
    ])


# =========================
#   STATE
# =========================

STATE_IDLE = 0
STATE_NEW_REMARK = 1
STATE_NEW_PORT = 2
STATE_NEW_HOST = 3

def reset_state(context):
    context.user_data["state"] = STATE_IDLE
    context.user_data["new_inb"] = {}


# =========================
#   HANDLERS
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reset_state(context)
    await update.message.reply_text(
        "🌟 <b>REZA GROOTZ — ULTRA SIM PANEL</b>\n"
        "نسخه فوق‌العاده پیشرفته پنل داخل تلگرام.",
        parse_mode="HTML",
        reply_markup=main_menu()
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back_main":
        await q.message.reply_text("🏛 بازگشت.", reply_markup=main_menu())
        return

    if data == "menu_exit":
        await q.message.reply_text("❌ خروج.")
        return

    if data == "menu_list":
        await q.message.reply_text("📡 لیست اینباوندها:", reply_markup=inbounds_keyboard("view"))
        return

    if data == "menu_new":
        reset_state(context)
        context.user_data["state"] = STATE_NEW_REMARK
        await q.message.reply_text("🏷 نام اینباوند را ارسال کن:")
        return

    if data == "menu_build":
        await q.message.reply_text("⚡ انتخاب اینباوند:", reply_markup=inbounds_keyboard("build"))
        return

    if data == "menu_qr":
        await q.message.reply_text("🎨 انتخاب اینباوند:", reply_markup=inbounds_keyboard("qr"))
        return

    # VIEW INBOUND
    if data.startswith("in_view:"):
        in_id = data.split(":")[1]
        inb = find_inbound(in_id)
        text = (
            f"🛰 <b>{inb['remark']}</b>\n"
            f"Host: {inb['host']}\n"
            f"Port: {inb['port']}\n"
            f"UUID: {inb['uuid']}"
        )
        await q.message.reply_text(text, reply_markup=inbound_view_keyboard(in_id))
        return

    # DELETE
    if data.startswith("in_del:"):
        in_id = data.split(":")[1]
        delete_inbound(in_id)
        await q.message.reply_text("🗑 حذف شد.", reply_markup=inbounds_keyboard("view"))
        return

    # BUILD CONFIG
    if data.startswith("in_build:"):
        in_id = data.split(":")[1]
        inb = find_inbound(in_id)
        cfgs = build_all_configs(inb)

        text = (
            "⚡ <b>CONFIGS BUILT</b>\n\n"
            f"VLESS Reality:\n<code>{cfgs['vless_reality']}</code>\n\n"
            f"Trojan:\n<code>{cfgs['trojan']}</code>\n\n"
            f"VMess:\n<code>{cfgs['vmess']}</code>"
        )
        await q.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu())
        return

    # QR
    if data.startswith("in_qr:"):
        in_id = data.split(":")[1]
        inb = find_inbound(in_id)
        cfg = build_vless_reality(inb)
        qr = generate_qr(cfg)
        await q.message.reply_photo(InputFile(qr, filename="qr.png"), caption="🎨 QR کانفیگ آماده است.")
        return


async def text_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message.text.strip()
    state = context.user_data["state"]
    new_inb = context.user_data["new_inb"]

    if state == STATE_NEW_REMARK:
        new_inb["remark"] = msg
        context.user_data["state"] = STATE_NEW_PORT
        await update.message.reply_text("🔌 پورت را ارسال کن:")
        return

    if state == STATE_NEW_PORT:
        new_inb["port"] = msg
        context.user_data["state"] = STATE_NEW_HOST
        await update.message.reply_text("🌐 هاست/دامنه را ارسال کن:")
        return

    if state == STATE_NEW_HOST:
        new_inb["host"] = msg
        new_inb["uuid"] = str(uuid4())
        new_inb["id"] = str(uuid4())

        add_inbound(new_inb)
        reset_state(context)

        await update.message.reply_text(
            "✅ اینباوند ساخته شد.",
            reply_markup=main_menu()
        )
        return


# =========================
#   MAIN
# =========================

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(menu))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_flow))
    print("🚀 ULTRA SIM PANEL RUNNING…")
    app.run_polling()


if __name__ == "__main__":
    main()
