# -*- coding: utf-8 -*-
"""
Телеграм-бот для подготовки к аттестации на 10 кю (Киокушинкай, IFK).

Возможности:
- Справочник техники (стойки, удары, блоки, ката) с видео-ссылками.
- Требования и нормативы к аттестации.
- Тест для самопроверки.
- Персональный прогресс (отметки «изучил»).
- Ежедневные напоминания о тренировках.

Запуск:  python bot.py   (токен берётся из переменной окружения BOT_TOKEN)
"""
import os
import datetime
import threading
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)

MEDIA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
CLIPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clips")
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

import db
from content import SYLLABUS, QUIZ, REQUIREMENTS

TOKEN = os.environ.get("BOT_TOKEN")

WAIT_TIME = 1  # состояние для ввода времени напоминания

MAIN_KEYBOARD = [
    ["📚 Техника 10 кю"],
    ["📝 Тест", "📊 Прогресс"],
    ["📋 Требования", "⏰ Напоминания"],
    ["ℹ️ Инструкция"],
]

INSTRUCTION_TEXT = (
    "ℹ️ <b>Как пользоваться ботом</b>\n\n"
    "1. Нажми <b>📚 Техника 10 кю</b> — откроются разделы "
    "(стойки, удары, блоки, ноги, иппон-кумитэ, ката, теория).\n\n"
    "2. Выбери технику — увидишь описание и картинку. "
    "Нажми <b>«▶️ Смотреть видео»</b> — придёт короткий ролик с показом.\n\n"
    "3. Нажми <b>«✅ Отметить изученным»</b>, чтобы следить, что уже выучил.\n\n"
    "4. В <b>📊 Прогресс</b> смотри, сколько техник осталось.\n\n"
    "5. В <b>📝 Тест</b> проверь свои знания.\n\n"
    "6. В <b>📋 Требования</b> — что нужно сдать на 10 кю.\n\n"
    "7. В <b>⏰ Напоминания</b> поставь ежедневное напоминание о тренировке."
)


# ---------- Вспомогательные ----------

def all_items():
    """Плоский список всех техник с ссылкой на их раздел (категорию/подкатегорию)."""
    for cat in SYLLABUS:
        for item in cat.get("items", []):
            yield cat, item
        for sub in cat.get("subcategories", []):
            for item in sub.get("items", []):
                yield sub, item


def main_keyboard_markup():
    return ReplyKeyboardMarkup(MAIN_KEYBOARD, resize_keyboard=True)


def cat_keyboard():
    kb = [
        [InlineKeyboardButton(cat["title"], callback_data=f"cat:{cat['id']}")]
        for cat in SYLLABUS
    ]
    kb.append([InlineKeyboardButton("🔙 Назад", callback_data="back:main")])
    return InlineKeyboardMarkup(kb)


def item_detail_text(cat, item):
    text = (
        f"<b>{item['name']}</b>  ({item['jp']})\n"
        f"Раздел: {cat['title']}\n\n"
        f"{item['desc']}"
    )
    kb = []
    # для техник с видео-вместо-иллюстрации кнопку «Смотреть видео» не показываем
    if not item.get("video_first"):
        kb.append([
            InlineKeyboardButton("▶️ Смотреть видео", callback_data=f"video:{item['id']}"),
        ])
    kb.append([
        InlineKeyboardButton("✅ Отметить изученным", callback_data=f"mark:{item['id']}"),
        InlineKeyboardButton("🔙 Назад", callback_data="del:item"),
    ])
    return text, InlineKeyboardMarkup(kb)


def item_image_path(item_id):
    """Путь к иллюстрации техники (из PDF), если она есть."""
    path = os.path.join(MEDIA_DIR, item_id + ".png")
    return path if os.path.exists(path) else None


def item_clip_path(item_id):
    """Путь к видео-отрезку техники, если он есть."""
    path = os.path.join(CLIPS_DIR, item_id + ".mp4")
    return path if os.path.exists(path) else None


# ---------- Команды ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("DEBUG: получена команда /start от", update.effective_user.id, flush=True)
    user = update.effective_user
    db.upsert_user(user.id, user.username, user.first_name)
    text = (
        "Осу! 👊\n\n"
        "Я помогу тебе подготовиться к аттестации на <b>10 кю (белый пояс)</b> "
        "по правилам IFK/ФКР.\n\n"
        "Здесь есть:\n"
        "📚 Справочник техники с видео\n"
        "📋 Требования и нормативы\n"
        "📝 Тест для самопроверки\n"
        "📊 Твой личный прогресс\n"
        "⏰ Напоминания о тренировках\n\n"
        "Выбери раздел в меню ниже. Осу!"
    )
    await update.message.reply_text(
        text, reply_markup=main_keyboard_markup(), parse_mode="HTML"
    )
    # вторым сообщением автоматически отправляем инструкцию
    await update.message.reply_text(INSTRUCTION_TEXT, parse_mode="HTML")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Выбери раздел в меню:\n"
        "📚 Техника — каталог стоек, ударов, блоков и ката.\n"
        "📋 Требования — что нужно сдать на 10 кю.\n"
        "📝 Тест — проверь свои знания.\n"
        "📊 Прогресс — отметь, что уже выучил.\n"
        "⏰ Напоминания — ежедневное напоминание о тренировке.",
        reply_markup=main_keyboard_markup(),
    )


# ---------- Справочник ----------

async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Выбери раздел техники:",
        reply_markup=cat_keyboard(),
    )


async def on_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cat_id = query.data.split(":")[1]
    cat = next(c for c in SYLLABUS if c["id"] == cat_id)
    kb = []
    # подкатегории (например, у «Кихона»: удары, блоки, ноги)
    for sub in cat.get("subcategories", []):
        kb.append([InlineKeyboardButton(sub["title"], callback_data=f"sub:{sub['id']}")])
    # прямые техники (например, «Кихон на месте»)
    for i in cat.get("items", []):
        kb.append([InlineKeyboardButton(i["name"], callback_data=f"item:{i['id']}")])
    kb.append([InlineKeyboardButton("🔙 Назад", callback_data="back:cats")])
    await query.edit_message_text(
        f"{cat['title']}\n\nВыберите:",
        reply_markup=InlineKeyboardMarkup(kb),
    )


async def on_subcategory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    sub_id = query.data.split(":")[1]
    sub = None
    parent_id = None
    for cat in SYLLABUS:
        for s in cat.get("subcategories", []):
            if s["id"] == sub_id:
                sub = s
                parent_id = cat["id"]
                break
    if sub is None:
        await query.answer("Раздел не найден.")
        return
    kb = [
        [InlineKeyboardButton(i["name"], callback_data=f"item:{i['id']}")]
        for i in sub["items"]
    ]
    kb.append([InlineKeyboardButton("🔙 Назад", callback_data=f"cat:{parent_id}")])
    await query.edit_message_text(
        f"{sub['title']}\n\nВыберите технику:",
        reply_markup=InlineKeyboardMarkup(kb),
    )


async def on_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    item_id = query.data.split(":")[1]
    for cat, item in all_items():
        if item["id"] == item_id:
            text, kb = item_detail_text(cat, item)
            chat_id = query.message.chat_id
            clip = item_clip_path(item["id"])
            img = item_image_path(item["id"])
            if item.get("video_first") and clip:
                # показываем видео вместо иллюстрации (ката, кихон и т.п.)
                with open(clip, "rb") as f:
                    await context.bot.send_video(
                        chat_id=chat_id,
                        video=f,
                        caption=text,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
            elif img:
                with open(img, "rb") as f:
                    await context.bot.send_photo(
                        chat_id=chat_id,
                        photo=f,
                        caption=text,
                        reply_markup=kb,
                        parse_mode="HTML",
                    )
            else:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_markup=kb,
                    parse_mode="HTML",
                )
            return
    await query.answer("Техника не найдена.")


async def on_mark(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    item_id = query.data.split(":")[1]
    user_id = update.effective_user.id
    db.upsert_user(user_id, update.effective_user.username, update.effective_user.first_name)
    db.set_progress(user_id, item_id, True)
    await query.answer("✅ Отмечено как изученное!")

    # обновляем кнопку «Отметить изученным» -> «Изучено» (не трогая фото)
    for cat, item in all_items():
        if item["id"] == item_id:
            _, kb = item_detail_text(cat, item)
            kb.inline_keyboard[1][0] = InlineKeyboardButton(
                "✅ Изучено", callback_data="noop"
            )
            await query.edit_message_reply_markup(reply_markup=kb)
            return


async def on_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    item_id = query.data.split(":")[1]
    clip = item_clip_path(item_id)
    if not clip:
        await query.answer("Видео не найдено.")
        return

    # удаляем фото-иллюстрацию, чтобы не засорять чат
    try:
        await query.message.delete()
    except Exception:
        pass

    # отправляем видео отдельным сообщением (кнопки без «Смотреть видео»)
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Отметить изученным", callback_data=f"mark:{item_id}"),
            InlineKeyboardButton("🔙 Назад", callback_data="del:item"),
        ],
    ])
    with open(clip, "rb") as f:
        await context.bot.send_video(
            chat_id=query.message.chat_id,
            video=f,
            reply_markup=kb,
        )


async def on_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    target = query.data.split(":")[1]
    if target == "main":
        # главное меню — это клавиатура снизу, просто убираем список разделов
        await query.message.delete()
    else:  # cats
        await query.edit_message_text(
            "Выбери раздел техники:", reply_markup=cat_keyboard()
        )


async def on_del_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Кнопка «Назад» у карточки техники — удаляем фото, список остаётся ниже."""
    query = update.callback_query
    await query.answer()
    try:
        await query.message.delete()
    except Exception:
        pass


# ---------- Требования ----------

async def show_requirements(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = f"<b>{REQUIREMENTS['title']}</b>\nПояс: {REQUIREMENTS['belt']}\n"
    for sec in REQUIREMENTS["sections"]:
        text += f"\n<b>{sec['title']}</b>\n"
        for line in sec["lines"]:
            text += f"• {line}\n"
    await update.message.reply_text(text, parse_mode="HTML")


# ---------- Тест ----------

async def start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["quiz"] = {"idx": 0, "score": 0}
    await send_quiz_question(update, context)


async def send_quiz_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = context.user_data.get("quiz")
    if q is None:
        return
    idx = q["idx"]
    if idx >= len(QUIZ):
        await finish_quiz(update, context)
        return
    question = QUIZ[idx]
    kb = [
        [InlineKeyboardButton(opt, callback_data=f"qa:{i}")]
        for i, opt in enumerate(question["options"])
    ]
    total = len(QUIZ)
    await update.callback_query.edit_message_text(
        f"📝 Вопрос {idx + 1} из {total}\n\n<b>{question['q']}</b>",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="HTML",
    )


async def answer_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    opt = int(query.data.split(":")[1])
    q = context.user_data.get("quiz")
    if q is None:
        await query.answer("Начни тест заново из меню.")
        return
    question = QUIZ[q["idx"]]
    if opt == question["answer"]:
        q["score"] += 1
        await query.answer("✅ Верно!")
    else:
        await query.answer(f"❌ Неверно. {question['explanation']}", show_alert=True)
    q["idx"] += 1
    await send_quiz_question(update, context)


async def finish_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = context.user_data.get("quiz", {})
    score = q.get("score", 0)
    total = len(QUIZ)
    pct = int(score / total * 100)
    if pct >= 90:
        verdict = "Отличная готовность! 🔥"
    elif pct >= 70:
        verdict = "Хорошо, ещё немного подтяни теорию. 💪"
    else:
        verdict = "Стоит повторить теорию и пройти тест ещё раз. 📖"
    await update.callback_query.edit_message_text(
        f"🏁 Тест завершён!\n\nРезультат: <b>{score} из {total}</b> ({pct}%)\n\n{verdict}",
        parse_mode="HTML",
    )
    context.user_data.pop("quiz", None)


# ---------- Прогресс ----------

async def show_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    progress = db.get_progress(user_id)
    total = sum(1 for _ in all_items())
    learned = sum(1 for cid, item in all_items() if progress.get(item["id"]))
    text = f"📊 Твой прогресс: <b>{learned} из {total}</b> техник изучено.\n\n"
    if learned == total:
        text += "🎉 Вся техника отмечена! Ты готов к аттестации!"
    else:
        text += "Осталось изучить:\n"
        for cat, item in all_items():
            if not progress.get(item["id"]):
                text += f"• {item['name']}\n"
    kb = InlineKeyboardMarkup(
        [[InlineKeyboardButton("📚 Перейти к технике", callback_data="back:cats")]]
    )
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=kb)


# ---------- Напоминания ----------

async def show_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    current = ""
    if user and user.get("reminder_enabled") and user.get("reminder_time"):
        current = f"\n\nТекущее напоминание: <b>{user['reminder_time']}</b>"
    text = "⏰ Напоминание о тренировке" + current + "\n\nВыбери время:"
    kb = [
        [InlineKeyboardButton("08:00", callback_data="rt:08:00"),
         InlineKeyboardButton("12:00", callback_data="rt:12:00")],
        [InlineKeyboardButton("19:00", callback_data="rt:19:00"),
         InlineKeyboardButton("20:00", callback_data="rt:20:00")],
        [InlineKeyboardButton("✏️ Своё время", callback_data="rt:custom")],
        [InlineKeyboardButton("🔕 Выключить", callback_data="rt:off")],
    ]
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML"
        )
    else:
        await update.message.reply_text(
            text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML"
        )


def schedule_reminder(app: Application, user_id: int, time_str: str):
    """Зарегистрировать ежедневное напоминание для пользователя."""
    h, m = map(int, time_str.split(":"))
    t = datetime.time(hour=h, minute=m)
    job_name = f"reminder_{user_id}"
    # удаляем старую задачу, если есть
    for job in app.job_queue.jobs():
        if job.name == job_name:
            job.schedule_removal()
    app.job_queue.run_daily(
        daily_reminder,
        time=t,
        data=user_id,
        name=job_name,
    )


async def daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    user_id = context.job.data
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text="⏰ Осу! Время тренировки! 👊\n"
                 "Открой 📚 Технику и повтори материал к аттестации на 10 кю.",
        )
    except Exception:
        # пользователь мог заблокировать бота — игнорируем
        pass


async def on_reminder_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    choice = query.data.split(":")[1]
    user_id = update.effective_user.id
    db.upsert_user(user_id, update.effective_user.username, update.effective_user.first_name)

    if choice == "off":
        db.disable_reminder(user_id)
        for job in context.application.job_queue.jobs():
            if job.name == f"reminder_{user_id}":
                job.schedule_removal()
        await query.edit_message_text("🔕 Напоминания выключены.")
        return

    if choice == "custom":
        await query.edit_message_text(
            "Напиши время в формате ЧЧ:ММ (например, 18:30):"
        )
        return WAIT_TIME

    # предустановленное время
    db.set_reminder(user_id, choice)
    schedule_reminder(context.application, user_id, choice)
    await query.edit_message_text(
        f"✅ Напоминание установлено на <b>{choice}</b> каждый день.",
        parse_mode="HTML",
    )
    return ConversationHandler.END


async def on_custom_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    raw = update.message.text.strip()
    try:
        h, m = map(int, raw.split(":"))
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "Неверный формат. Напиши время как ЧЧ:ММ, например 18:30."
        )
        return WAIT_TIME
    time_str = f"{h:02d}:{m:02d}"
    db.set_reminder(user_id, time_str)
    schedule_reminder(context.application, user_id, time_str)
    await update.message.reply_text(
        f"✅ Напоминание установлено на <b>{time_str}</b> каждый день.",
        parse_mode="HTML",
        reply_markup=main_keyboard_markup(),
    )
    return ConversationHandler.END


async def on_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отменено.", reply_markup=main_keyboard_markup())
    return ConversationHandler.END


# ---------- Текстовые кнопки главного меню ----------

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("DEBUG: получено сообщение:", repr(update.message.text), flush=True)
    text = update.message.text
    if text == "📚 Техника 10 кю":
        await show_categories(update, context)
    elif text == "📋 Требования":
        await show_requirements(update, context)
    elif text == "📝 Тест":
        await update.message.reply_text(
            "Начинаем тест! Всего вопросов: " + str(len(QUIZ)) + ".",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("▶️ Начать", callback_data="quiz:start")]]
            ),
        )
    elif text == "📊 Прогресс":
        await show_progress(update, context)
    elif text == "⏰ Напоминания":
        await show_reminders(update, context)
    elif text == "ℹ️ Инструкция":
        await update.message.reply_text(INSTRUCTION_TEXT, parse_mode="HTML")
    else:
        await update.message.reply_text(
            "Не понял. Используй кнопки меню или /help.",
            reply_markup=main_keyboard_markup(),
        )


async def quiz_start_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start_quiz(update, context)


# ---------- Точка входа ----------

def register_reminders(app: Application):
    for u in db.get_reminder_users():
        try:
            schedule_reminder(app, u["user_id"], u["reminder_time"])
        except Exception:
            pass


# Глобальные ссылки для обработки webhook-обновлений
_APP = None
_LOOP = None


class WebhookHandler(BaseHTTPRequestHandler):
    """HTTP-сервер: GET / — проверка живости, POST /telegram — webhook от Telegram."""

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            update = Update.de_json(data, _APP.bot)
            if update:
                future = asyncio.run_coroutine_threadsafe(
                    _APP.process_update(update), _LOOP
                )
                future.add_done_callback(_log_process_error)
        except Exception as e:
            print("WEBHOOK ERROR:", repr(e), flush=True)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def _log_process_error(future):
    try:
        future.result()
    except Exception as e:
        print("PROCESS ERROR:", repr(e), flush=True)


async def run_webhook_mode(app, port, webhook_url):
    global _LOOP
    _LOOP = asyncio.get_running_loop()
    await app.initialize()
    await app.start()
    full_url = webhook_url.rstrip("/") + "/telegram"
    await app.bot.set_webhook(full_url)
    print("Webhook установлен:", full_url, flush=True)

    server = ThreadingHTTPServer(("0.0.0.0", port), WebhookHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Бот запущен (webhook-режим).", flush=True)

    # работаем бесконечно (обновления приходят через webhook)
    await asyncio.Event().wait()


def main():
    if not TOKEN:
        raise SystemExit(
            "Не задан BOT_TOKEN. Установите переменную окружения BOT_TOKEN."
        )
    db.init_db()

    app = Application.builder().token(TOKEN).build()

    # команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))

    # напоминания: своё время
    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(on_reminder_choice, pattern="^rt:custom$")],
        states={WAIT_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_custom_time)]},
        fallbacks=[CommandHandler("cancel", on_cancel)],
    )
    app.add_handler(conv)

    # callback-обработчики
    app.add_handler(CallbackQueryHandler(quiz_start_callback, pattern="^quiz:start$"))
    app.add_handler(CallbackQueryHandler(on_category, pattern="^cat:"))
    app.add_handler(CallbackQueryHandler(on_subcategory, pattern="^sub:"))
    app.add_handler(CallbackQueryHandler(on_item, pattern="^item:"))
    app.add_handler(CallbackQueryHandler(on_mark, pattern="^mark:"))
    app.add_handler(CallbackQueryHandler(on_video, pattern="^video:"))
    app.add_handler(CallbackQueryHandler(on_back, pattern="^back:"))
    app.add_handler(CallbackQueryHandler(on_del_item, pattern="^del:item$"))
    app.add_handler(CallbackQueryHandler(answer_quiz, pattern="^qa:"))
    app.add_handler(CallbackQueryHandler(on_reminder_choice, pattern="^rt:"))
    app.add_handler(CallbackQueryHandler(on_noop, pattern="^noop$"))

    # текст
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    app.add_error_handler(error_handler)

    register_reminders(app)

    global _APP
    _APP = app

    port = int(os.environ.get("PORT", "10000"))
    webhook_url = os.environ.get("RENDER_EXTERNAL_URL", "")

    if webhook_url:
        # webhook-режим (на Render): бот отвечает даже когда сервис «спит»
        asyncio.run(run_webhook_mode(app, port, webhook_url))
    else:
        # локальный режим (polling)
        print("Бот запущен. Нажмите Ctrl+C для остановки.")
        app.run_polling(bootstrap_retries=10)


async def on_noop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    print("DEBUG: ОШИБКА при обработке обновления:", repr(context.error), flush=True)


if __name__ == "__main__":
    main()
