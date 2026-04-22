"""
Telegram Quiz Bot с оплатой звёздами (Telegram Stars)
======================================================
Требования:
  pip install python-telegram-bot==21.* 

Настройка:
  1. Создай бота через @BotFather и получи BOT_TOKEN
  2. Укажи BOT_TOKEN ниже
  3. Запусти: python quiz_bot.py

Как работает:
  - Пользователь платит 10 ⭐ за участие в викторине
  - 5 вопросов с вариантами ответов
  - За правильный ответ — очки
  - Победитель (100% ответов) получает 25 ⭐ обратно через refund (или ты отправляешь вручную)
  - Leaderboard с топ-10
"""

import logging
import json
import os
from datetime import datetime
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    PreCheckoutQueryHandler,
    ContextTypes,
    filters,
)

# ─────────────────────────────────────────
# НАСТРОЙКИ — замени на свои значения
# ─────────────────────────────────────────
BOT_TOKEN = "8642147140:AAFs23h63fRNEes3rUAMf6qqVE13uEHpUZY"
ADMIN_ID = 7015237625             # твой Telegram ID
ENTRY_STARS = 10                  # стоимость участия в звёздах
PRIZE_STARS = 25                  # приз за победу
LEADERBOARD_FILE = "leaderboard.json"
PAYMENTS_FILE = "payments.json"   # история платежей

# ─────────────────────────────────────────
# ВОПРОСЫ ВИКТОРИНЫ
# ─────────────────────────────────────────
QUESTIONS = [
    {
        "question": "🌍 Какая самая большая страна в мире по площади?",
        "options": ["США", "Китай", "Россия", "Канада"],
        "answer": 2,
    },
    {
        "question": "🧮 Сколько будет 17 × 8?",
        "options": ["126", "136", "144", "156"],
        "answer": 1,
    },
    {
        "question": "🎵 Кто написал «Лунную сонату»?",
        "options": ["Моцарт", "Шопен", "Бетховен", "Бах"],
        "answer": 2,
    },
    {
        "question": "🚀 В каком году человек впервые высадился на Луне?",
        "options": ["1965", "1967", "1969", "1971"],
        "answer": 2,
    },
    {
        "question": "⚽ Сколько игроков в футбольной команде на поле?",
        "options": ["9", "10", "11", "12"],
        "answer": 2,
    },
]


def load_payments() -> list:
    if os.path.exists(PAYMENTS_FILE):
        with open(PAYMENTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_payment(user_id: int, username: str, charge_id: str, amount: int) -> None:
    payments = load_payments()
    payments.append({
        "user_id": user_id,
        "username": username or f"User{user_id}",
        "charge_id": charge_id,
        "amount": amount,
        "refunded": False,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    with open(PAYMENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(payments, f, ensure_ascii=False, indent=2)


def mark_refunded(charge_id: str) -> None:
    payments = load_payments()
    for p in payments:
        if p["charge_id"] == charge_id:
            p["refunded"] = True
    with open(PAYMENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(payments, f, ensure_ascii=False, indent=2)


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# LEADERBOARD (простой JSON-файл)
# ─────────────────────────────────────────

def load_leaderboard() -> dict:
    if os.path.exists(LEADERBOARD_FILE):
        with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_leaderboard(data: dict) -> None:
    with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def update_score(user_id: int, username: str, score: int) -> None:
    lb = load_leaderboard()
    uid = str(user_id)
    if uid not in lb or lb[uid]["score"] < score:
        lb[uid] = {"username": username or f"User{user_id}", "score": score}
        save_leaderboard(lb)


def get_top10() -> list:
    lb = load_leaderboard()
    return sorted(lb.values(), key=lambda x: x["score"], reverse=True)[:10]


# ─────────────────────────────────────────
# КОМАНДЫ
# ─────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [
        [InlineKeyboardButton("🎮 Играть за 10 ⭐", callback_data="play")],
        [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard")],
        [InlineKeyboardButton("ℹ️ Правила", callback_data="rules")],
    ]
    await update.message.reply_text(
        "🌟 *Добро пожаловать в Quiz Stars!* 🌟\n\n"
        "Отвечай на вопросы и зарабатывай очки!\n"
        f"Стоимость участия: *{ENTRY_STARS} ⭐*\n"
        f"Приз за идеальный результат: *{PRIZE_STARS} ⭐*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "play":
        await send_invoice(update, context)

    elif data == "leaderboard":
        top = get_top10()
        if not top:
            text = "🏆 Таблица лидеров пока пуста. Будь первым!"
        else:
            medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
            lines = [f"{medals[i]} {e['username']} — {e['score']}/5" for i, e in enumerate(top)]
            text = "🏆 *Топ-10 игроков:*\n\n" + "\n".join(lines)
        await query.edit_message_text(text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("◀️ Назад", callback_data="back")]]))

    elif data == "rules":
        await query.edit_message_text(
            f"📋 *Правила:*\n\n"
            f"1️⃣ Оплати {ENTRY_STARS} ⭐ для старта\n"
            f"2️⃣ Ответь на 5 вопросов\n"
            f"3️⃣ За каждый правильный ответ — 1 очко\n"
            f"4️⃣ Идеальный результат (5/5) = {PRIZE_STARS} ⭐ в подарок\n\n"
            f"Удачи! 🍀",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("◀️ Назад", callback_data="back")]]),
        )

    elif data == "back":
        keyboard = [
            [InlineKeyboardButton("🎮 Играть за 10 ⭐", callback_data="play")],
            [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard")],
            [InlineKeyboardButton("ℹ️ Правила", callback_data="rules")],
        ]
        await query.edit_message_text(
            "🌟 *Quiz Stars* 🌟\n\nВыбери действие:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("ans_"):
        # ans_<q_index>_<chosen>
        _, q_idx, chosen = data.split("_")
        q_idx, chosen = int(q_idx), int(chosen)
        await handle_answer(update, context, q_idx, chosen)


# ─────────────────────────────────────────
# ОПЛАТА
# ─────────────────────────────────────────

async def send_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    await context.bot.send_invoice(
        chat_id=chat_id,
        title="🎮 Quiz Stars — участие",
        description=f"Оплати {ENTRY_STARS} ⭐ и отвечай на 5 вопросов. За идеальный результат — {PRIZE_STARS} ⭐!",
        payload="quiz_entry",
        currency="XTR",
        prices=[LabeledPrice("Участие в викторине", ENTRY_STARS)],
    )


async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.pre_checkout_query
    if query.invoice_payload == "quiz_entry":
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Неверный платёж.")


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Запускаем викторину после успешной оплаты."""
    payment = update.message.successful_payment
    user = update.effective_user
    username = user.username or user.first_name or f"User{user.id}"
    charge_id = payment.telegram_payment_charge_id

    # Сохраняем платёж
    save_payment(user.id, username, charge_id, payment.total_amount)
    context.user_data["quiz"] = {"q_index": 0, "score": 0, "charge_id": charge_id}

    await update.message.reply_text(
        "✅ Оплата прошла! Начинаем викторину...\n\nГотовься — 5 вопросов! 🧠"
    )
    await send_question(update, context, 0)


# ─────────────────────────────────────────
# АДМИН КОМАНДЫ
# ─────────────────────────────────────────

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Только для администратора.")
        return

    payments = load_payments()
    if not payments:
        await update.message.reply_text("💰 Платежей пока нет.")
        return

    total = sum(p["amount"] for p in payments if not p["refunded"])
    refunded = sum(p["amount"] for p in payments if p["refunded"])
    lines = []
    for i, p in enumerate(reversed(payments[-20:]), 1):
        status = "↩️" if p["refunded"] else "✅"
        lines.append(
            f"{status} {p['date']} | @{p['username']} | {p['amount']}⭐ | `{p['charge_id'][:20]}...`"
        )

    text = (
        f"💰 *Баланс (последние 20):*\n\n"
        + "\n".join(lines)
        + f"\n\n📥 Получено: *{total} ⭐*\n"
        f"↩️ Возвращено: *{refunded} ⭐*\n"
        f"💵 Чистый доход: *{total} ⭐*\n\n"
        f"Для возврата:\n`/refund <charge_id>`"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def refund_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Только для администратора.")
        return

    if not context.args:
        await update.message.reply_text(
            "Использование: `/refund <charge_id>`\n\ncharge_id можно найти в /balance",
            parse_mode="Markdown",
        )
        return

    charge_id = context.args[0]
    payments = load_payments()
    payment = next((p for p in payments if p["charge_id"] == charge_id), None)

    if not payment:
        await update.message.reply_text("❌ Платёж не найден. Проверь charge_id.")
        return

    if payment["refunded"]:
        await update.message.reply_text("⚠️ Этот платёж уже был возвращён.")
        return

    try:
        await context.bot.refund_star_payment(
            user_id=payment["user_id"],
            telegram_payment_charge_id=charge_id,
        )
        mark_refunded(charge_id)
        await update.message.reply_text(
            f"✅ Возврат выполнен!\n\n"
            f"👤 Пользователь: @{payment['username']}\n"
            f"⭐ Сумма: {payment['amount']} звёзд\n"
            f"🕐 Исходный платёж: {payment['date']}"
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка возврата: {e}")


# ─────────────────────────────────────────
# ВИКТОРИНА
# ─────────────────────────────────────────

async def send_question(update: Update, context: ContextTypes.DEFAULT_TYPE, q_idx: int) -> None:
    q = QUESTIONS[q_idx]
    buttons = [
        [InlineKeyboardButton(f"{['A','B','C','D'][i]}. {opt}", callback_data=f"ans_{q_idx}_{i}")]
        for i, opt in enumerate(q["options"])
    ]
    text = f"❓ *Вопрос {q_idx + 1}/5:*\n\n{q['question']}"
    chat_id = update.effective_chat.id
    await context.bot.send_message(chat_id, text, parse_mode="Markdown",
                                   reply_markup=InlineKeyboardMarkup(buttons))


async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE, q_idx: int, chosen: int) -> None:
    query = update.callback_query
    q = QUESTIONS[q_idx]
    quiz = context.user_data.get("quiz")

    if quiz is None or quiz["q_index"] != q_idx:
        await query.answer("Этот вопрос уже неактуален.")
        return

    correct = q["answer"]
    if chosen == correct:
        quiz["score"] += 1
        feedback = "✅ Правильно!"
    else:
        feedback = f"❌ Неверно! Правильный ответ: *{q['options'][correct]}*"

    quiz["q_index"] += 1
    context.user_data["quiz"] = quiz

    await query.edit_message_reply_markup(reply_markup=None)
    await query.message.reply_text(feedback, parse_mode="Markdown")

    if quiz["q_index"] < len(QUESTIONS):
        await send_question(update, context, quiz["q_index"])
    else:
        await finish_quiz(update, context)


async def finish_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    quiz = context.user_data.pop("quiz", {})
    score = quiz.get("score", 0)
    user = update.effective_user
    username = user.username or user.first_name or f"User{user.id}"
    update_score(user.id, username, score)

    stars = "⭐" * score + "☆" * (5 - score)

    if score == 5:
        result_text = (
            f"🎉 *Идеальный результат!* {stars}\n\n"
            f"Ты ответил(а) на все 5 вопросов правильно!\n"
            f"🏆 Поздравляем! Ты выигрываешь *{PRIZE_STARS} ⭐*!\n\n"
            f"_(Приз будет отправлен администратором в течение 24 часов)_"
        )
    elif score >= 3:
        result_text = (
            f"👍 *Хороший результат!* {stars}\n\n"
            f"Правильных ответов: *{score}/5*\n"
            f"Попробуй ещё раз, чтобы получить приз! 💪"
        )
    else:
        result_text = (
            f"😅 *Можно лучше!* {stars}\n\n"
            f"Правильных ответов: *{score}/5*\n"
            f"Не сдавайся, попробуй снова! 🔥"
        )

    keyboard = [
        [InlineKeyboardButton("🔄 Играть снова", callback_data="play")],
        [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaderboard")],
    ]
    chat_id = update.effective_chat.id
    await context.bot.send_message(
        chat_id,
        result_text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


# ─────────────────────────────────────────
# ЗАПУСК
# ─────────────────────────────────────────

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("refund", refund_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    logger.info("Бот запущен...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
