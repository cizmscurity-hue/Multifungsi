import html
import re

from telegram import Update, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from helpers import (
    e, iBtn, makeBtnKw, get_emoji_setting,
    _user_state, set_user_state, del_user_state,
    E_CANCEL, tr
)
from live_traffic import get_recent_otp

WAITING_CEK_OTP = "WAITING_CEK_OTP"

_E_ROBOT  = "6030400221232501136"
_E_SEARCH = "5429571366384842791"
_E_MEGA   = "5260268501515377807"
_E_TIMER  = "5258258882022612173"
_E_CALL   = "5258337316715373336"
_E_CLOCK  = "5258419835922030550"
_E_MSG    = "6034831751308644168"
_E_STAR   = "5465664248610860229"
_E_BATAL  = E_CANCEL[0]


def _ask_msg(user_id: int, use_prem: bool) -> str:
    return (
        f'<blockquote>'
        f'{e(_E_ROBOT, "🤖", use_prem)} '
        f'<b>{tr(user_id, "cek_otp_prompt")}</b> '
        f'{e(_E_SEARCH, "🔎", use_prem)}'
        f'</blockquote>'
    )


def _ask_kb(user_id: int, use_prem: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        iBtn(tr(user_id, "cancel"), "cancel_cek_otp", makeBtnKw("danger", _E_BATAL, use_prem))
    ]])


async def handle_cek_otp_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message:
        return

    user_id = update.effective_user.id
    use_prem = get_emoji_setting()
    set_user_state(user_id, {"state": WAITING_CEK_OTP})

    await update.message.reply_text(
        _ask_msg(user_id, use_prem),
        parse_mode="HTML",
        reply_markup=_ask_kb(user_id, use_prem),
    )


async def handle_cancel_cek_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return

    await query.answer()
    del_user_state(query.from_user.id)
    try:
        await query.delete_message()
    except Exception:
        pass


async def handle_cari_otp_lagi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return

    await query.answer()
    user_id = query.from_user.id
    use_prem = get_emoji_setting()
    set_user_state(user_id, {"state": WAITING_CEK_OTP})

    try:
        await query.delete_message()
    except Exception:
        pass

    await context.bot.send_message(
        chat_id=user_id,
        text=_ask_msg(user_id, use_prem),
        parse_mode="HTML",
        reply_markup=_ask_kb(user_id, use_prem),
    )


async def handle_cek_otp_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not update.effective_user or not update.message:
        return False

    user_id = update.effective_user.id
    state = _user_state.get(user_id)
    if not state or state.get("state") != WAITING_CEK_OTP:
        return False

    use_prem = get_emoji_setting()
    raw_num = re.sub(r'\D', '', update.message.text or "")

    if not raw_num:
        await update.message.reply_text(
            tr(user_id, "wrong_phone_format"),
            parse_mode="HTML"
        )
        return True

    del_user_state(user_id)
    otps = get_recent_otp(raw_num, minutes=5)

    kb = [[
        iBtn(
            tr(user_id, "retry_otp"),
            "cari_otp_lagi",
            makeBtnKw("success", _E_SEARCH, use_prem)
        )
    ]]

    if not otps:
        msg = (
            f'<blockquote>{tr(user_id, "cek_otp_no_otp_prefix")} '
            f'<code>{html.escape(raw_num)}</code> '
            f'{e(_E_STAR, "🌟", use_prem)}</blockquote>'
        )
        await update.message.reply_text(
            msg,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(kb),
        )
        return True

    import datetime

    count = len(otps)
    time_str = datetime.datetime.fromtimestamp(otps[0]["ts"]).strftime("%M:%S")

    msg = (
        f'<blockquote>'
        f'{e(_E_MEGA, "📣", use_prem)} '
        f'<b>{tr(user_id, "cek_otp_found").format(count=count)}</b> '
        f'{e(_E_TIMER, "⏲", use_prem)}'
        f'</blockquote>\n'
    )
    msg += (
        f'<blockquote>'
        f'{e(_E_CALL, "🤙", use_prem)}: <code>{html.escape(raw_num)}</code>  '
        f'{e(_E_CLOCK, "🕔", use_prem)}: {time_str}'
        f'</blockquote>\n'
    )
    msg += '<blockquote expandable>\n'
    for idx, entry in enumerate(otps):
        msg += f'{e(_E_MSG, "💬", use_prem)} : {html.escape(entry["message"])}\n'
        if idx < count - 1:
            msg += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    msg += '</blockquote>'

    await update.message.reply_text(
        msg,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(kb),
    )
    return True