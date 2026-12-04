import html
import asyncio

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, InputFile,
    MessageEntity, CopyTextButton,
)
from telegram.ext import ContextTypes

from config import CH_INFO, OTP_GROUPS, OWNER_ID
from live_traffic import format_live_traffic
from cek_otp import handle_cek_otp_trigger, handle_cek_otp_input, WAITING_CEK_OTP
from helpers import (
    e, E_THUNDER, E_GET_NUM, E_GET_FILE, E_INFO, E_OTP_GROUP,
    E_MANAGE, E_OWNER, E_REFRESH, E_BACK, E_ON, E_OFF,
    country_data, Helper,
    numbers_list, users_db, verif_data, is_admin,
    save_users, utf16_len,
    _cleanup_expired_assignments, _assign_numbers_to_user,
    NUMBERS_DIR,
    makeBtnKw, iBtn, build_country_kb, FLAG_EMOJI_PREMIUM,
    get_emoji_setting,
    _user_state, set_user_state, del_user_state,
    _E_BACK_MENU, _E_CO_SEARCH,
    tr, set_user_language, get_user_language,
    LANG_OPTIONS,
)
import database as db

WAITING_COUNTRY_SEARCH = "WAITING_COUNTRY_SEARCH"

_EMOJI_REFRESH_ID        = "5244758760429213978"
_EMOJI_CHANGE_COUNTRY_ID = "5309748255637118475"
_EMOJI_LINK_GROUP_ID     = "5253742260054409879"
_EMOJI_JOIN_ID           = "6215476864597625864"
_EMOJI_VERIFY_ID         = "4956721670690702265"
_BTN_CHANGE_COUNTRY_TEXT = " Change Country"
_BTN_GROUP_LINK_TEXT     = " Otp Group"

_last_assigned: dict = {}


# ============================================================
# MULTI LANGUAGE
# ============================================================

async def show_language_picker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    keyboard = [
        [
            InlineKeyboardButton(text="🇮🇩 Indonesia", callback_data="set_lang_id", api_kwargs={"style": "primary"}),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="set_lang_en", api_kwargs={"style": "primary"}),
        ],
        [
            InlineKeyboardButton(text="🇮🇳 India", callback_data="set_lang_hi", api_kwargs={"style": "primary"}),
            InlineKeyboardButton(text="🇵🇰 Urdu", callback_data="set_lang_ur", api_kwargs={"style": "primary"}),
        ],
        [
            InlineKeyboardButton(text="🇸🇦 Arabic", callback_data="set_lang_ar", api_kwargs={"style": "primary"}),
            InlineKeyboardButton(text="🇧🇩 Bangladesh", callback_data="set_lang_bn", api_kwargs={"style": "primary"}),
        ],
    ]

    msg = update.message
    if msg:
        await msg.reply_text(
            tr(user_id, "choose_lang"),
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML",
        )
    elif update.callback_query and update.callback_query.message:
        await update.callback_query.message.reply_text(
            tr(user_id, "choose_lang"),
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML",
        )


async def handle_language_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return

    user_id = query.from_user.id
    data = query.data or ""

    lang = "id"
    if data == "set_lang_en":
        lang = "en"
    elif data == "set_lang_hi":
        lang = "hi"
    elif data == "set_lang_ur":
        lang = "ur"
    elif data == "set_lang_ar":
        lang = "ar"
    elif data == "set_lang_bn":
        lang = "bn"

    set_user_language(user_id, lang)

    try:
        await query.answer(tr(user_id, "language_saved"), show_alert=False)
    except Exception:
        pass

    # FIX: support callback query flow
    await start(update, context)


# ============================================================
# VERIFICATION
# ============================================================

async def is_user_verified(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if user_id == OWNER_ID:
        return True
    for name, ch in verif_data.items():
        chat_id = ch["id"]
        try:
            member = await context.bot.get_chat_member(chat_id, user_id)
            if member.status in ("left", "kicked"):
                return False
            if member.status == "restricted" and not getattr(member, "is_member", False):
                return False
        except Exception:
            return False
    return True


async def send_verification_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    channel_list = list(verif_data.items())
    keyboard = []
    row = []

    for i, (name, ch) in enumerate(channel_list):
        row.append(InlineKeyboardButton(
            text=html.escape(name),
            url=ch["link"],
            api_kwargs={
                "style": "primary",
                "icon_custom_emoji_id": _EMOJI_JOIN_ID,
            }
        ))
        if len(row) == 2 or i == len(channel_list) - 1:
            keyboard.append(row)
            row = []

    keyboard.append([InlineKeyboardButton(
        text=tr(user_id, "check_verification"),
        callback_data="check_verify",
        api_kwargs={
            "style": "success",
            "icon_custom_emoji_id": _EMOJI_VERIFY_ID,
        }
    )])

    msg = update.message
    if msg:
        await msg.reply_text(
            tr(user_id, "verify_join"),
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )
    elif update.callback_query and update.callback_query.message:
        await update.callback_query.message.reply_text(
            tr(user_id, "verify_join"),
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )


async def check_verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    if await is_user_verified(user_id, context):
        await query.answer(tr(user_id, "verified_ok"), show_alert=True)
    else:
        await query.answer(tr(user_id, "not_verified"), show_alert=True)


# ============================================================
# START / MENU
# ============================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_key = str(user_id)

    if user_key not in users_db:
        users_db[user_key] = {}
        save_users()

    if "lang" not in users_db[user_key]:
        await show_language_picker(update, context)
        return

    if not await is_user_verified(user_id, context):
        await send_verification_buttons(update, context)
        return

    keyboard = [
        [
            KeyboardButton(
                text=tr(user_id, "get_number"),
                api_kwargs={"icon_custom_emoji_id": E_GET_NUM[0], "style": "success"},
            ),
            KeyboardButton(
                text=tr(user_id, "get_file"),
                api_kwargs={"icon_custom_emoji_id": E_GET_FILE[0], "style": "success"},
            ),
        ],
        [
            KeyboardButton(
                text=tr(user_id, "check_otp"),
                api_kwargs={"icon_custom_emoji_id": "5429571366384842791", "style": "primary"},
            ),
            KeyboardButton(
                text=tr(user_id, "live_traffic"),
                api_kwargs={"icon_custom_emoji_id": "5224607267797606837", "style": "primary"},
            ),
        ],
    ]

    if is_admin(user_id):
        keyboard.append([
            KeyboardButton(
                text=tr(user_id, "manage_numbers"),
                api_kwargs={"icon_custom_emoji_id": E_MANAGE[0], "style": "primary"},
            )
        ])

    if user_id == OWNER_ID:
        keyboard.append([
            KeyboardButton(
                text=tr(user_id, "owner_menu"),
                api_kwargs={"icon_custom_emoji_id": E_OWNER[0], "style": "danger"},
            )
        ])

    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    target_msg = None
    if update.message:
        target_msg = update.message
    elif update.callback_query and update.callback_query.message:
        target_msg = update.callback_query.message

    if target_msg:
        await target_msg.reply_text(
            tr(user_id, "welcome"),
            reply_markup=reply_markup,
            parse_mode="HTML"
        )
    else:
        await context.bot.send_message(
            chat_id=user_id,
            text=tr(user_id, "welcome"),
            reply_markup=reply_markup,
            parse_mode="HTML"
        )


async def handle_menu_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message:
        return

    user_id = update.effective_user.id
    text = update.message.text

    if text in (
        tr(user_id, "get_number"),
        tr(user_id, "get_file"),
        tr(user_id, "manage_numbers"),
        tr(user_id, "owner_menu"),
        tr(user_id, "live_traffic"),
        tr(user_id, "check_otp"),
    ):
        del_user_state(user_id)

    if text == tr(user_id, "get_number"):
        await gn_service_menu_initial(update, context)
    elif text == tr(user_id, "get_file"):
        context.user_data["get_mode"] = "file"
        await service_menu_initial(update, context)
    elif text == tr(user_id, "check_otp"):
        await handle_cek_otp_trigger(update, context)
    elif text == tr(user_id, "manage_numbers") and is_admin(user_id):
        from admin import ranges_menu
        await ranges_menu(update, context)
    elif text == tr(user_id, "live_traffic"):
        await live_traffic_handler(update, context)
    elif text == tr(user_id, "owner_menu") and user_id == OWNER_ID:
        from admin import owner_menu
        await owner_menu(update, context)


# ============================================================
# INFO / LIVE TRAFFIC / OTP GROUPS
# ============================================================

async def information_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message if update.message else update.callback_query.message
    info_eid = E_INFO[0]
    text = f"▫ Information\n{CH_INFO}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,                custom_emoji_id=info_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len("Information")),
        ]
        await msg.reply_text(text=text, entities=entities, disable_web_page_preview=True)
    else:
        await msg.reply_text(
            f'{e(info_eid, "ℹ️")} <b>Information</b>\n{CH_INFO}',
            parse_mode="HTML", disable_web_page_preview=True
        )


async def live_traffic_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = format_live_traffic(minutes=30)
    markup = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            text=tr(update.effective_user.id, "refresh"),
            callback_data="livetraffic_refresh",
            api_kwargs={"style": "primary"},
        )
    ]])
    msg = update.message
    if msg:
        await msg.reply_text(
            text,
            parse_mode="HTML",
            reply_markup=markup,
            link_preview_options=__import__('telegram').LinkPreviewOptions(is_disabled=True)
        )
    elif update.callback_query and update.callback_query.message:
        await update.callback_query.message.reply_text(
            text,
            parse_mode="HTML",
            reply_markup=markup,
            link_preview_options=__import__('telegram').LinkPreviewOptions(is_disabled=True)
        )


async def live_traffic_refresh(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Memperbarui...")
    text = format_live_traffic(minutes=30)
    markup = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            text=tr(query.from_user.id, "refresh"),
            callback_data="livetraffic_refresh",
            api_kwargs={"style": "primary"},
        )
    ]])
    try:
        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=markup,
            link_preview_options=__import__('telegram').LinkPreviewOptions(is_disabled=True)
        )
    except Exception:
        pass


async def otps_groups_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message if update.message else update.callback_query.message
    otp_eid = E_OTP_GROUP[0]
    text = f"▫ OTPs Groups\n{OTP_GROUPS}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,                custom_emoji_id=otp_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len("OTPs Groups")),
        ]
        await msg.reply_text(text=text, entities=entities, disable_web_page_preview=True)
    else:
        await msg.reply_text(
            f'{e(otp_eid, "💬")} <b>OTPs Groups</b>\n{OTP_GROUPS}',
            parse_mode="HTML", disable_web_page_preview=True
        )


# ============================================================
# GET NUMBER / SERVICE SELECT
# ============================================================

async def gn_service_menu_initial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    use_prem = get_emoji_setting()
    services = await asyncio.to_thread(db.pool_get_services)

    if not services:
        await update.message.reply_text(
            tr(user_id, "no_numbers_available"),
            parse_mode="HTML"
        )
        return

    kb = []
    for svc in services:
        svc_name = svc["service"]
        eid = Helper.get_service_emoji(svc_name)
        kb.append([iBtn(
            f"{svc_name} ({svc['count']})",
            f"reqsvc_{svc_name}",
            makeBtnKw("primary", eid, use_prem)
        )])

    thunder_eid = E_THUNDER[0]
    title = tr(user_id, "select_service")
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=thunder_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
        ]
        await update.message.reply_text(
            text=text,
            entities=entities,
            reply_markup=InlineKeyboardMarkup(kb)
        )
    else:
        await update.message.reply_text(
            f'{e(thunder_eid, "⚡")} <b>{title}</b>',
            reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML"
        )


async def handle_request_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    if not await is_user_verified(user_id, context):
        await query.answer(tr(user_id, "must_join"), show_alert=True)
        return

    data = query.data
    if data.startswith("changecountry_"):
        service = data[len("changecountry_"):]
        await asyncio.to_thread(db.pool_release_user_numbers, user_id, service)
    else:
        service = data[len("reqsvc_"):]

    use_prem = get_emoji_setting()
    countries = await asyncio.to_thread(db.pool_get_countries, service)

    if not countries:
        await query.edit_message_text(
            f"{tr(user_id, 'service_not_available')} <b>{html.escape(service)}</b>.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                iBtn(tr(user_id, "back"), "gn_back_service", makeBtnKw("danger", _E_BACK_MENU, use_prem))
            ]])
        )
        return

    svc_eid = Helper.get_service_emoji(service)
    kb = build_country_kb(countries, service, 0, use_prem, flow="gn", back_cb="gn_back_service", user_id=user_id)
    title = f"{tr(user_id, 'select_country')} — {service}"
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=svc_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
        ]
        await query.edit_message_text(text=text, entities=entities, reply_markup=kb)
    else:
        await query.edit_message_text(
            f'{e(svc_eid, "▫")} <b>{html.escape(title)}</b>',
            reply_markup=kb, parse_mode="HTML"
        )


async def handle_gn_back_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()
    use_prem = get_emoji_setting()
    services = await asyncio.to_thread(db.pool_get_services)

    if not services:
        await query.edit_message_text(tr(user_id, "no_numbers_available"), parse_mode="HTML")
        return

    kb = []
    for svc in services:
        svc_name = svc["service"]
        eid = Helper.get_service_emoji(svc_name)
        kb.append([iBtn(
            f"{svc_name} ({svc['count']})",
            f"reqsvc_{svc_name}",
            makeBtnKw("primary", eid, use_prem)
        )])

    await query.edit_message_text(
        f'{e(E_THUNDER[0], "⚡")} <b>{tr(user_id, "select_service")}</b>',
        reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML"
    )


async def handle_view_num(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query

    try:
        range_id = int(query.data.split("_")[-1])
    except (ValueError, IndexError):
        await query.answer("Data tidak valid", show_alert=True)
        return

    from helpers import PREFIXES, flag_to_iso
    item = next((i for i in numbers_list if i["id"] == range_id), None)
    if not item:
        await query.answer("Stok tidak ditemukan", show_alert=True)
        return

    service = item["service"]
    country_code = item.get("country_code", "")
    prefix_info = PREFIXES.get(country_code)
    if not prefix_info:
        await query.answer("Negara tidak dikenali", show_alert=True)
        return

    country_iso = flag_to_iso(prefix_info[1])
    object.__setattr__(query, 'data', f"getnums_{country_iso}_{service}")
    await handle_get_numbers(update, context)


async def handle_get_numbers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    if not await is_user_verified(user_id, context):
        await query.answer(tr(user_id, "must_join"), show_alert=True)
        return

    data = query.data
    is_change = data.startswith("changenums_")
    is_refresh = data.startswith("refreshnums_") or is_change

    if data.startswith("refreshnums_"):
        rest = data[len("refreshnums_"):]
    elif is_change:
        rest = data[len("changenums_"):]
    else:
        rest = data[len("getnums_"):]

    parts = rest.rsplit("_", 1)
    if len(parts) != 2:
        await query.answer("Data tidak valid", show_alert=True)
        return
    country_iso, service = parts[0], parts[1].upper()

    use_prem = get_emoji_setting()
    cache_key = f"{user_id}:{country_iso}:{service}"

    old_numbers: list = []
    if is_refresh:
        held = await asyncio.to_thread(db.pool_release_user_numbers, user_id, service)
        old_numbers = list(held)

        cached = _last_assigned.get(cache_key, set())
        for n in cached:
            old_numbers.append(n)
        old_numbers = list(set(old_numbers))

    nums = None
    if is_change:
        if old_numbers:
            nums = await asyncio.to_thread(
                db.pool_assign_numbers,
                user_id, country_iso, service, old_numbers, 5
            )
            if not nums:
                await query.answer(
                    tr(user_id, "no_numbers_available"),
                    show_alert=True
                )
                return
        else:
            nums = await asyncio.to_thread(
                db.pool_assign_numbers, user_id, country_iso, service, [], 5
            )
    else:
        cached_fresh = _last_assigned.get(cache_key, set())
        exclude_fresh = list(cached_fresh)
        if exclude_fresh:
            nums = await asyncio.to_thread(
                db.pool_assign_numbers,
                user_id, country_iso, service, exclude_fresh, 5
            )

            if not nums:
                nums = await asyncio.to_thread(
                    db.pool_assign_numbers, user_id, country_iso, service, [], 5
                )
        else:
            nums = await asyncio.to_thread(
                db.pool_assign_numbers, user_id, country_iso, service, [], 5
            )

    if not nums:
        await query.answer(tr(user_id, "no_numbers_available"), show_alert=True)
        return

    assigned = [n["number"] for n in nums]

    session_cache = _last_assigned.get(cache_key, set())
    for n in assigned:
        session_cache.add(n)
    _last_assigned[cache_key] = session_cache

    _cleanup_expired_assignments()
    _assign_numbers_to_user(user_id, assigned)

    from helpers import PREFIXES, flag_to_iso
    from datetime import datetime

    base_iso = country_iso.split("-")[0]
    flag_eid = FLAG_EMOJI_PREMIUM.get(base_iso, "")
    svc_eid = Helper.get_service_emoji(service)

    country_name = country_iso
    for code, (name, flag, eid) in PREFIXES.items():
        if flag_to_iso(flag) == base_iso:
            country_name = name
            break

    srv_tag = e(svc_eid, "▫", use_prem)
    flag_tag = e(flag_eid, "▫", use_prem)
    now = datetime.now().strftime("%H:%M:%S")
    text = (
        f"{srv_tag} {flag_tag} <b>{html.escape(country_name)} {len(assigned)} Number:</b>\n"
        f"<i>{tr(user_id, 'waiting_otp')} (Sesi: 30 Menit)\nLast sync: {now}</i>"
    )

    all_nums_text = "\n".join(f"+{n}" for n in assigned)
    kb = []

    for n in assigned:
        btn_kw: dict = {"style": "primary"}
        if use_prem and svc_eid:
            btn_kw["icon_custom_emoji_id"] = svc_eid
        kb.append([InlineKeyboardButton(
            text=f"+{n}",
            copy_text=CopyTextButton(text=f"+{n}"),
            api_kwargs=btn_kw,
        )])

    kb.append([InlineKeyboardButton(
        text=tr(user_id, "copy_all"),
        copy_text=CopyTextButton(text=all_nums_text),
        api_kwargs={"style": "danger"},
    )])

    kb.append([
        iBtn(
            tr(user_id, "change_number"),
            f"changenums_{country_iso}_{service}",
            makeBtnKw("danger", _EMOJI_REFRESH_ID, use_prem),
        ),
        iBtn(
            tr(user_id, "change_country"),
            f"changecountry_{service}",
            makeBtnKw("danger", _EMOJI_CHANGE_COUNTRY_ID, use_prem),
        ),
    ])

    grp_kw: dict = {"style": "success"}
    if use_prem and _EMOJI_LINK_GROUP_ID:
        grp_kw["icon_custom_emoji_id"] = _EMOJI_LINK_GROUP_ID
    kb.append([InlineKeyboardButton(
        text=_BTN_GROUP_LINK_TEXT,
        url=OTP_GROUPS,
        api_kwargs=grp_kw,
    )])

    rm = InlineKeyboardMarkup(kb)
    if is_refresh:
        try:
            await query.edit_message_text(text, parse_mode="HTML", reply_markup=rm)
        except Exception:
            try:
                await query.message.delete()
            except Exception:
                pass
            await context.bot.send_message(user_id, text, parse_mode="HTML", reply_markup=rm)
    else:
        try:
            await query.message.delete()
        except Exception:
            pass
        await context.bot.send_message(user_id, text, parse_mode="HTML", reply_markup=rm)


# ============================================================
# COUNTRY SEARCH / PAGINATION
# ============================================================

async def handle_country_pagination(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    parts = query.data.split("_", 3)
    if len(parts) < 4:
        return
    _, flow, page_s, service = parts
    try:
        page = int(page_s)
    except ValueError:
        return

    use_prem = get_emoji_setting()
    countries = await asyncio.to_thread(db.pool_get_countries, service)

    if not countries:
        await query.edit_message_text(
            f"{tr(user_id, 'service_not_available')} <b>{html.escape(service)}</b>.",
            parse_mode="HTML"
        )
        return

    svc_eid = Helper.get_service_emoji(service)
    kb = build_country_kb(countries, service, page, use_prem, flow=flow, back_cb="gn_back_service", user_id=user_id)
    title = f"{tr(user_id, 'select_country')} — {service}"
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    try:
        if len(positions) == 1:
            p = positions[0]
            entities = [
                MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=svc_eid),
                MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
            ]
            await query.edit_message_text(text=text, entities=entities, reply_markup=kb)
        else:
            await query.edit_message_text(
                f'{e(svc_eid, "▫")} <b>{html.escape(title)}</b>',
                reply_markup=kb, parse_mode="HTML"
            )
    except Exception:
        pass


async def handle_country_search_trigger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    parts = query.data.split("_", 2)
    if len(parts) < 3:
        return
    _, flow, service = parts

    use_prem = get_emoji_setting()

    set_user_state(user_id, {
        "state": WAITING_COUNTRY_SEARCH,
        "service": service,
        "flow": flow,
    })

    await query.message.reply_text(
        f'{e(_E_CO_SEARCH, "🔎")} <b>{tr(user_id, "search_country")}</b> — <b>{html.escape(service)}</b>\n\n'
        f'{tr(user_id, "cold_search_prompt")}',
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            iBtn(tr(user_id, "cancel"), f"reqsvc_{service}", makeBtnKw("danger", _E_BACK_MENU, use_prem))
        ]])
    )


async def handle_country_search_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message:
        return False
    user_id = update.effective_user.id
    state = _user_state.get(user_id)
    if not state or state.get("state") != WAITING_COUNTRY_SEARCH:
        return False

    service = state["service"]
    flow = state.get("flow", "gn")
    keyword = (update.message.text or "").strip()
    del_user_state(user_id)

    use_prem = get_emoji_setting()
    countries = await asyncio.to_thread(db.pool_search_countries, service, keyword)

    if not countries:
        await update.message.reply_text(
            f'⚠️ {tr(user_id, "no_country_match")}',
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                iBtn(tr(user_id, "search_country"), f"cos_{flow}_{service}", makeBtnKw("primary", _E_CO_SEARCH, use_prem)),
                iBtn(tr(user_id, "back"), f"reqsvc_{service}", makeBtnKw("danger", _E_BACK_MENU, use_prem)),
            ]])
        )
        return True

    svc_eid = Helper.get_service_emoji(service)
    kb = build_country_kb(countries, service, 0, use_prem, flow=flow, back_cb=f"reqsvc_{service}", user_id=user_id)
    await update.message.reply_text(
        f'{e(svc_eid, "▫")} <b>{tr(user_id, "results_for")} "{html.escape(keyword)}"</b>',
        reply_markup=kb, parse_mode="HTML"
    )
    return True


# ============================================================
# FILE MENU / GET FILE
# ============================================================

async def service_menu_initial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    services = {}
    for item in numbers_list:
        svc = item["service"]
        services[svc] = services.get(svc, 0) + item["total"]

    if not services:
        msg = update.message
        if msg:
            await msg.reply_text(tr(user_id, "no_numbers_available"), parse_mode="HTML")
        return

    keyboard = []
    for svc in services:
        emoji_id = Helper.get_service_emoji(svc)
        keyboard.append([InlineKeyboardButton(
            text=svc,
            callback_data=f"select_service_{svc}",
            api_kwargs={"icon_custom_emoji_id": emoji_id, "style": "primary"}
        )])

    thunder_eid = E_THUNDER[0]
    title = tr(user_id, "select_service")
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    msg = update.message
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=thunder_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
        ]
        await msg.reply_text(text=text, entities=entities, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await msg.reply_text(
            f'{e(thunder_eid, "⚡")} <b>{title}</b>',
            reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
        )


async def get_numbers_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()

    services = {}
    for item in numbers_list:
        svc = item["service"]
        services[svc] = services.get(svc, 0) + item["total"]

    if not services:
        await query.edit_message_text(tr(user_id, "no_numbers_available"), parse_mode="HTML")
        return

    keyboard = []
    for svc in services:
        emoji_id = Helper.get_service_emoji(svc)
        keyboard.append([InlineKeyboardButton(
            text=svc,
            callback_data=f"select_service_{svc}",
            api_kwargs={"icon_custom_emoji_id": emoji_id, "style": "primary"}
        )])

    thunder_eid = E_THUNDER[0]
    title = tr(user_id, "select_service")
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=thunder_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
        ]
        await query.edit_message_text(text=text, entities=entities, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await query.edit_message_text(
            f'{e(thunder_eid, "⚡")} <b>{title}</b>',
            reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
        )


async def select_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    await query.answer()
    service = query.data.split("_", 2)[-1]

    keyboard = []
    for item in numbers_list:
        if item["service"] == service:
            ci = country_data.get(
                item["country_code"],
                {"name": item.get("country_name", item["country_code"]), "custom_emoji_id": E_BACK[0]}
            )
            flag_eid = ci.get("custom_emoji_id", E_BACK[0])
            display = item.get("display_name", ci["name"])
            keyboard.append([InlineKeyboardButton(
                text=f"{display} ({item['total']})",
                callback_data=f"get_number_{item['id']}",
                api_kwargs={"icon_custom_emoji_id": flag_eid, "style": "primary"}
            )])

    if not keyboard:
        await query.edit_message_text(
            f"{tr(user_id, 'no_numbers_available')} ({html.escape(service)})",
            parse_mode="HTML"
        )
        return

    keyboard.append([InlineKeyboardButton(
        text=tr(user_id, "service_label"),
        callback_data="get_numbers",
        api_kwargs={"icon_custom_emoji_id": E_BACK[0], "style": "primary"}
    )])

    svc_eid = Helper.get_service_emoji(service)
    title = f"{tr(user_id, 'select_country')} - {service}"
    text = f"▫ {title}"
    positions = [i for i, ch in enumerate(text) if ch == "▫"]
    if len(positions) == 1:
        p = positions[0]
        entities = [
            MessageEntity(type="custom_emoji", offset=utf16_len(text[:p]),     length=1,          custom_emoji_id=svc_eid),
            MessageEntity(type="bold",         offset=utf16_len(text[:p + 2]), length=len(title)),
        ]
        await query.edit_message_text(text=text, entities=entities, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await query.edit_message_text(
            f'{e(svc_eid, "▫")} <b>{html.escape(title)}</b>',
            reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
        )


async def send_numbers_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id

    if not await is_user_verified(user_id, context):
        await query.answer(tr(user_id, "must_join"), show_alert=True)
        return

    rid = int(query.data.split("_")[-1])
    selected = next((item for item in numbers_list if item["id"] == rid), None)
    if not selected:
        await query.answer("Invalid selection", show_alert=True)
        return

    file_path = NUMBERS_DIR / selected["filename"]
    if not file_path.exists():
        await query.answer("File missing", show_alert=True)
        return

    ci = country_data.get(
        selected["country_code"],
        {"name": selected.get("country_name", selected["country_code"]), "custom_emoji_id": E_BACK[0]}
    )
    flag_eid = ci.get("custom_emoji_id", E_BACK[0])
    svc_eid = Helper.get_service_emoji(selected["service"])
    cal_eid = "5413879192267805083"
    info_eid = E_INFO[0]
    otp_eid = E_OTP_GROUP[0]

    caption = (
        f'{e(flag_eid, "▫")} <b>{html.escape(ci["name"])}</b> '
        f'{e(svc_eid, "▫")} <b>{html.escape(selected["service"])}</b>\n'
        f'{e(cal_eid, "📅")} <b>{selected["total"]} Numbers</b>'
    )

    kb = [[
        InlineKeyboardButton(
            text="Information",
            url=CH_INFO,
            api_kwargs={"icon_custom_emoji_id": info_eid, "style": "primary"},
        ),
        InlineKeyboardButton(
            text="OTPs Groups",
            url=OTP_GROUPS,
            api_kwargs={"icon_custom_emoji_id": otp_eid, "style": "primary"},
        ),
    ]]

    def _read():
        with open(file_path, "rb") as f:
            return f.read()

    file_bytes = await asyncio.to_thread(_read)
    await query.message.reply_document(
        document=InputFile(file_bytes, filename=selected["filename"]),
        caption=caption,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(kb),
    )
    await query.answer()
    await query.delete_message()