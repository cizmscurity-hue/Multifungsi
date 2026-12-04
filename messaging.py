import re
import asyncio
import html

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, CopyTextButton, LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.error import RetryAfter

from config import NUMBER_BOT, CH_INFO, ADMIN_CONTACT, BUY_VMOUS
from helpers import (
    extract_otp, get_country_info, get_service_info, short_lang, mask_phone,
    PREMIUM_PHONE_EMOJI,
    _user_assignments, _cleanup_expired_assignments,
    log_ok, log_warn, log_err, log_sms,
    E_ADMIN_BTN,
)
from database import Database, get_autodelete_seconds
from live_traffic import record_sms as _lt_record


async def _schedule_delete(bot_app, chat_id: int, message_id: int, delay: int):
    await asyncio.sleep(delay)
    try:
        await bot_app.bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception:
        pass


async def send_with_retry(func, retries=3, **kwargs):
    for attempt in range(retries):
        try:
            return await func(**kwargs)
        except RetryAfter as err:
            if attempt < retries - 1:
                await asyncio.sleep(err.retry_after)
            else:
                raise
        except Exception:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)


async def _notify_assigned_user(phone: str, otp: str, message: str, bot_app) -> bool:
    _cleanup_expired_assignments()
    clean = re.sub(r'\D', '', phone)
    entry = _user_assignments.get(clean)
    if not entry:
        return False

    user_id, _ = entry

    phone_em = '<tg-emoji emoji-id="5258337316715373336"></tg-emoji>'
    msg_em   = '<tg-emoji emoji-id="5260535596941582167">💬</tg-emoji>'
    full_msg = html.escape(message.replace('. ', '.\n').replace('\\n', '\n'))

    if otp and otp != 'N/A':
        text = (
            f'{phone_em} : <code>{html.escape(clean)}</code>\n'
            f'{msg_em} : <code>{html.escape(otp)}</code>\n\n'
            f'<blockquote>{full_msg}</blockquote>'
        )
    else:
        text = (
            f'{phone_em} : <code>{html.escape(clean)}</code>\n\n'
            f'<blockquote>{full_msg}</blockquote>'
        )

    try:
        await bot_app.bot.send_message(
            chat_id=user_id,
            text=text,
            parse_mode=ParseMode.HTML,
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )
        _user_assignments.pop(clean, None)
        last4 = clean[-4:] if len(clean) >= 4 else clean
        log_ok('OTP→DM', f'→ user {user_id}  ...{last4}')
        return True
    except Exception as err:
        last4 = clean[-4:] if len(clean) >= 4 else clean
        log_err('OTP→DM', f'Gagal → user {user_id}  ...{last4}: {err}')
        return False


async def broadcast_sms(panel_tag: str, phone: str, message: str, bot_app) -> bool:
    otp = extract_otp(message)

    if not otp or otp == 'N/A':
        log_warn(panel_tag, 'Tidak ada OTP di pesan — dilewati')
        

    _lt_record(phone, message)

    country = get_country_info(phone)
    service = get_service_info(message + ' ' + panel_tag)
    digits  = re.sub(r'\D', '', phone)
    lang    = short_lang(message)
    iso     = country['iso']
    dial    = country['dial']

    if country['emoji_id'] != '5436113877181941026':
        flag_tag = (
            f'<tg-emoji emoji-id="{country["emoji_id"]}">'
            f'{country["flag"]}</tg-emoji>'
        )
    else:
        flag_tag = country['flag']

    service_tag = service["tag"]
    lang_tag = lang if lang else "UN"

    group_text = (
        f'{flag_tag} '
        f'<b>#{iso}</b> '
        f'<b>+{dial}</b> | '
        f'{service["icon"]} <b>#{service_tag}</b> '
        f'{mask_phone(phone, PREMIUM_PHONE_EMOJI)} '
        f'| <b>#{lang_tag}</b>'
    )
    btn_otp = otp if (otp and otp != 'N/A') else 'N/A'

    kb_rows = [[
        InlineKeyboardButton(
            text=otp,
            copy_text=CopyTextButton(text=otp),
            api_kwargs={
                'icon_custom_emoji_id': '5258476306152038031',
            },
        )
    ]]

    second_row = []

    if NUMBER_BOT:
        second_row.append(
            InlineKeyboardButton(
                text='Number',
                url=NUMBER_BOT,
                api_kwargs={
                    'style': 'danger',
                    'icon_custom_emoji_id': '6215201007438139061',
                },
            )
        )

    if CH_INFO:
        second_row.append(
            InlineKeyboardButton(
                text='CH',
                url=CH_INFO,
                api_kwargs={
                    'style': 'success',
                    'icon_custom_emoji_id': '6217323747779546432',
                },
            )
        )

    if second_row:
        kb_rows.append(second_row)

    if BUY_VMOUS:
        kb_rows.append([
            InlineKeyboardButton(
                text='Buy VMous',
                url=BUY_VMOUS,
                api_kwargs={
                    'style': 'primary',
                    'icon_custom_emoji_id': '6215201007438139061',
                },
            )
        ])

    markup = InlineKeyboardMarkup(kb_rows)

    async def _send_group(gid: str):
        try:
            sent = await send_with_retry(
                bot_app.bot.send_message,
                chat_id=int(gid.strip()),
                text=group_text,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
            log_sms(panel_tag, mask_phone(phone, PREMIUM_PHONE_EMOJI), otp)
            delay = get_autodelete_seconds()
            if delay > 0 and sent:
                asyncio.create_task(
                    _schedule_delete(bot_app, int(gid.strip()), sent.message_id, delay)
                )
        except Exception as err:
            log_err(panel_tag, f'Gagal → grup {gid}: {err}')

    groups = Database.load_groups()
    if not groups:
        log_warn(panel_tag, 'Tidak ada grup — daftarkan dengan /addbot di grup')

    await asyncio.gather(
        _notify_assigned_user(phone, otp, message, bot_app),
        *[_send_group(gid) for gid in groups],
        return_exceptions=True,
    )

    return True