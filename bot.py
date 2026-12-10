import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from card import calc, render

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pnlbot")

TOKEN = os.environ.get("BOT_TOKEN", "")
ACTIVATION_CODE = os.environ.get("ACTIVATION_CODE", "nextboss")

(
    ASK_CODE,
    COIN,
    MODE,
    SIDE,
    LEVERAGE,
    ENTRY,
    MARK,
    MARGIN,
    CHOOSE_STYLE,
) = range(9)

activated = set()


def is_activated(user_id: int) -> bool:
    return user_id in activated


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_activated(update.effective_user.id):
        await update.message.reply_text("Send /new to create a card.")
        return ConversationHandler.END
    await update.message.reply_text("Enter activation code:")
    return ASK_CODE


async def ask_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = (update.message.text or "").strip()
    if code != ACTIVATION_CODE:
        await update.message.reply_text("Wrong code. Try again:")
        return ASK_CODE
    activated.add(update.effective_user.id)
    await update.message.reply_text("Activated. Send /new to create a card.")
    return ConversationHandler.END


async def newcard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_activated(update.effective_user.id):
        await update.message.reply_text("Enter activation code:")
        return ASK_CODE
    context.user_data.clear()
    context.user_data["style"] = "full"
    keyboard = [
        [
            InlineKeyboardButton("Full panel", callback_data="style_full"),
            InlineKeyboardButton("Simple panel", callback_data="style_simple"),
        ]
    ]
    await update.message.reply_text(
        "Pick a panel style:", reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CHOOSE_STYLE


async def choose_style(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    style = query.data.split("_", 1)[1]
    context.user_data["style"] = style
    await query.edit_message_text("Coin name? (e.g. ETHUSDT)")
    return COIN


async def got_coin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["coin"] = (update.message.text or "").strip().upper()
    await update.message.reply_text("Cross or Isolated?")
    return MODE


async def got_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    v = (update.message.text or "").strip().lower()
    if v not in ("cross", "isolated", "isolate"):
        await update.message.reply_text("Type Cross or Isolated:")
        return MODE
    context.user_data["mode"] = "Cross" if v == "cross" else "Isolated"
    await update.message.reply_text("Long or Short?")
    return SIDE


async def got_side(update: Update, context: ContextTypes.DEFAULT_TYPE):
    v = (update.message.text or "").strip().lower()
    if v not in ("long", "short"):
        await update.message.reply_text("Type Long or Short:")
        return SIDE
    context.user_data["side"] = v.upper()
    await update.message.reply_text("Leverage? (e.g. 10, 50, 200)")
    return LEVERAGE


def _num(text):
    return float((text or "").replace(",", "").replace("x", "").replace("X", "").strip())


async def got_leverage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        v = _num(update.message.text)
        if v <= 0 or v > 500:
            raise ValueError
    except Exception:
        await update.message.reply_text("Enter leverage as a number (e.g. 10):")
        return LEVERAGE
    context.user_data["leverage"] = v
    await update.message.reply_text("Entry price?")
    return ENTRY


async def got_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        v = _num(update.message.text)
        if v <= 0:
            raise ValueError
    except Exception:
        await update.message.reply_text("Enter a valid entry price:")
        return ENTRY
    context.user_data["entry"] = v
    await update.message.reply_text("Market price?")
    return MARK


async def got_mark(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        v = _num(update.message.text)
        if v <= 0:
            raise ValueError
    except Exception:
        await update.message.reply_text("Enter a valid market price:")
        return MARK
    context.user_data["mark"] = v
    await update.message.reply_text("Margin (USDT)?")
    return MARGIN


async def got_margin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        v = _num(update.message.text)
        if v <= 0:
            raise ValueError
    except Exception:
        await update.message.reply_text("Enter a valid margin:")
        return MARGIN
    context.user_data["margin"] = v

    d = context.user_data
    data = calc(d["coin"], d["mode"], d["leverage"], d["side"], d["entry"], d["mark"], d["margin"])
    img = render(data, d.get("style", "full"))

    await update.message.reply_photo(photo=img, caption=f"{data['coin']} {data['mode']} {data['leverage']:g}x {data['side']}")
    await update.message.reply_text("Send /new to make another.")
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Cancelled. Send /new to start again.")
    return ConversationHandler.END


def _health_server():
    port = int(os.environ.get("PORT", "8080"))

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    HTTPServer(("0.0.0.0", port), H).serve_forever()


def main():
    if not TOKEN:
        raise SystemExit("BOT_TOKEN missing")
    threading.Thread(target=_health_server, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start), CommandHandler("new", newcard)],
        states={
            ASK_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_code)],
            COIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_coin)],
            MODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_mode)],
            SIDE: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_side)],
            LEVERAGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_leverage)],
            ENTRY: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_entry)],
            MARK: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_mark)],
            MARGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_margin)],
            CHOOSE_STYLE: [CallbackQueryHandler(choose_style)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start),
            CommandHandler("new", newcard),
            CallbackQueryHandler(choose_style),
        ],
        allow_reentry=True,
    )
    app.add_handler(conv)
    log.info("bot started")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
