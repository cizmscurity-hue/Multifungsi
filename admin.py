import html
import asyncio

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    MessageEntity,
)
from telegram.ext import ContextTypes, ConversationHandler

from config import OWNER_ID, CH_NUMBERS_ID, PANELS
from helpers import (
    e, E_ADD, E_ADM_ADD, E_BACK, E_TRASH, E_DONE, E_UP, E_SIREN, E_CANCEL,
    E_OTHERS, E_MANAGE, E_OWNER, E_NEW, E_STAR, E_GET_NUM, E_OTP_GROUP,
    E_EDIT, E_PANEL_ICO, E_ON, E_OFF, E_CALENDAR,
    country_data, Helper, SERVICES, PREFIXES, flag_to_iso,
    numbers_list, users_db, admin_list, is_admin,
    save_numbers_list, save_admin_list,
    utf16_len, NUMBERS_DIR,
    ADD_NEW_STATE, AWAIT_SERVICE_PICK, AWAIT_DONE_CONFIRM,
    build_addnum_service_kb, BROADCAST_SEMAPHORE,
    _user_state, set_user_state, del_user_state, stop_panel_scraper,
    makeBtnKw, iBtn, get_emoji_setting,
    get_panel_statuses, _mark_skip_next,
    _reset_panel_sessions, trigger_panel_immediate_run,
    set_login_notify,
    stop_scrapers_for_panel,
    is_owner, _owner_list, save_owner_list,
)
import database as db
from database import get_autodelete_seconds, set_autodelete_seconds
import config_writer

_E_PLUS    = E_ADD[0]      
_E_ADM_ADD = E_ADM_ADD[0] 
_E_EDIT    = E_EDIT[0]
_E_TRASH   = E_TRASH[0]
_E_BACK    = E_BACK[0]
_E_ON      = E_ON[0]
_E_OFF     = E_OFF[0]
_E_CANCEL  = E_CANCEL[0]
_E_OWNER    = E_OWNER[0]
_E_CHAT     = E_OTP_GROUP[0]
_E_CALENDAR = E_CALENDAR[0]


def _ib(text: str, cb: str, *, style: str = "primary", icon: str = "") -> InlineKeyboardButton:
    kw: dict = {"style": style}
    if icon:
        kw["icon_custom_emoji_id"] = icon
    return InlineKeyboardButton(text, callback_data=cb, api_kwargs=kw)


_AUTH_FMT = {
    "user_pass":  ("username|password",   "myuser|mypassword"),
    "email_pass": ("email|password",      "user@mail.com|mypassword"),
    "api_key":    ("apikey",              "sk_xxxxxxxxxxxx"),
}

async def owner_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_owner(user_id):
        msg = update.message
        if msg:
            await msg.reply_text("Unauthorized", parse_mode="HTML")
        return
    del_user_state(user_id)
    username_safe = html.escape(update.effective_user.username or "User")
    text = (
        f"( 👤 ) - Info Hello, @{username_safe}\n"
        "Luanyi is a fast, flexible and secure\n"
        "automation tool. For digital tasks, support me!.......\n\n"
        "<blockquote>» 𝗢𝗪𝗡𝗘𝗥 𝗠𝗘𝗡𝗨</blockquote>\n"
        "/cfd - Send Message\n"
        "/fwd - Forward Message\n\n"
        "<blockquote>@khanzaAura</blockquote>"
    )
    keyboard = [[_ib("𝙾𝚃𝙷𝙴𝚁𝚂", "others_menu", icon=E_OTHERS[0])]]
    msg = update.message
    if msg:
        await msg.reply_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))


async def back_owner_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    del_user_state(user_id)
    username_safe = html.escape(query.from_user.username or "User")
    text = (
        f"( 👤 ) - Info Hello, @{username_safe}\n"
        "Luanyi is a fast, flexible and secure\n"
        "automation tool. For digital tasks, support me!.......\n\n"
        "<blockquote>» 𝗢𝗪𝗡𝗘𝗥 𝗠𝗘𝗡𝗨</blockquote>\n"
        "/cfd - Send Message\n"
        "/fwd - Forward Message\n\n"
        "<blockquote>@khanzaAura</blockquote>"
    )
    keyboard = [[_ib("𝙾𝚃𝙷𝙴𝚁𝚂", "others_menu", icon=E_OTHERS[0])]]
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))


def _fmt_autodel(seconds: int) -> str:
    """Format durasi auto-delete jadi string yang mudah dibaca."""
    if seconds <= 0:
        return "Nonaktif ❌"
    if seconds < 60:
        return f"{seconds} detik ✅"
    if seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m} menit" + (f" {s} detik" if s else "") + " ✅"
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h} jam" + (f" {m} menit" if m else "") + " ✅"


def _others_kb(use_prem: bool = True) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            iBtn("Add Akun",  "admin_add_akun",     makeBtnKw("",       _E_ADM_ADD, use_prem)),
            iBtn("Del Akun",  "admin_del_akun",     makeBtnKw("danger", _E_TRASH,   use_prem)),
        ],
        [
            iBtn("Edit Akun", "admin_edit_akun",    makeBtnKw("", _E_EDIT, use_prem)),
            iBtn("On/Off",    "admin_panel_status", makeBtnKw("", _E_ON,   use_prem)),
        ],
        [
            iBtn("Staf Mgmt", "staf_menu", makeBtnKw("", _E_OWNER, use_prem)),
            iBtn("Chat Mgmt", "chat_menu", makeBtnKw("", _E_CHAT,  use_prem)),
        ],
        [iBtn("Auto Delete OTP", "autodel_menu", makeBtnKw("", _E_CALENDAR, use_prem))],
        [iBtn(
            "Backup Semua File",
            "backup_all_files",
            makeBtnKw("", "6206188632747808299", use_prem),
        )],
        [iBtn("Back Menu", "back_owner_menu", makeBtnKw("", _E_BACK, use_prem))],
    ])


async def others_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query    = update.callback_query
    await query.answer()
    del_user_state(query.from_user.id)
    use_prem = get_emoji_setting()
    all_keys = [k for k in PANELS if PANELS[k].get("url")]
    on  = sum(1 for k in all_keys if config_writer.is_panel_enabled(k))
    txt = (
        f"⏤͟͟͞͞ 𝗠𝗲𝗻𝘂 𝗢𝘁𝗵𝗲𝗿𝘀\n\n"
        f"Total panel: <b>{len(all_keys)}</b>  |  Aktif: <b>{on}</b>\n"
        "Kelola akun panel SMS:"
    )
    try:
        await query.edit_message_text(txt, reply_markup=_others_kb(use_prem), parse_mode="HTML")
    except Exception:
        await query.message.reply_text(txt, reply_markup=_others_kb(use_prem), parse_mode="HTML")

async def handle_admin_add_akun(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)

    use_prem    = get_emoji_setting()
    empty_keys  = [k for k in PANELS if PANELS[k].get("url") and not config_writer.is_filled(PANELS[k])]

    if not empty_keys:
        txt = f'{e(_E_PLUS, "➕", use_prem)} <b>Tambah Akun Panel</b>\n\nSemua panel sudah memiliki akun.'
        kb  = InlineKeyboardMarkup([[iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))]])
        try:
            await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)
        except Exception:
            await query.message.reply_text(txt, parse_mode="HTML", reply_markup=kb)
        return

    rows = []
    for i in range(0, len(empty_keys), 2):
        row = [iBtn(empty_keys[i].upper(), f"pick_panel_add_{empty_keys[i]}", makeBtnKw("", _E_PLUS, use_prem))]
        if i + 1 < len(empty_keys):
            row.append(iBtn(empty_keys[i + 1].upper(), f"pick_panel_add_{empty_keys[i + 1]}", makeBtnKw("", _E_PLUS, use_prem)))
        rows.append(row)
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    txt = (
        f'{e(_E_PLUS, "➕", use_prem)} <b>Tambah Akun Panel</b>\n'
        f'Panel di bawah belum memiliki akun. Pilih panel untuk mengisi kredensial:'
    )
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_pick_panel_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    key = query.data[len("pick_panel_add_"):]
    if key not in PANELS:
        return

    use_prem  = get_emoji_setting()
    auth_type = config_writer.panel_auth_type(key)
    hint, ex  = _AUTH_FMT[auth_type]

    set_user_state(user_id, {"state": "AKUN_CRED_PRIMARY", "panel_key": key, "auth_type": auth_type})

    txt = (
        f'{e(_E_PLUS, "➕", use_prem)} <b>Tambah Akun 1 — {key.upper()}</b>\n\n'
        f'Kirim kredensial dengan format:\n'
        f'<blockquote><code>{hint}</code>\nContoh: <code>{ex}</code></blockquote>'
    )
    kb  = InlineKeyboardMarkup([[iBtn("Batal", "admin_add_akun", makeBtnKw("danger", _E_CANCEL, use_prem))]])
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=kb)


async def handle_do_set_primary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    key = query.data[len("do_set_primary_"):]
    if key not in PANELS:
        return

    use_prem         = get_emoji_setting()
    auth_type        = config_writer.panel_auth_type(key)
    hint, ex         = _AUTH_FMT[auth_type]
    set_user_state(user_id, {"state": "AKUN_CRED_PRIMARY", "panel_key": key, "auth_type": auth_type})

    try:
        await query.delete_message()
    except Exception:
        pass
    await context.bot.send_message(
        query.from_user.id,
        f'{e(_E_PLUS, "➕", use_prem)} <b>Set AKUN 1 (Utama)</b> — <b>{key.upper()}</b>\n\n'
        f"Kirim kredensial dengan format:\n"
        f"<blockquote><code>{hint}</code>\nContoh: <code>{ex}</code></blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[iBtn("Batal", "others_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]]),
    )


async def handle_do_add_extra(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    key = query.data[len("do_add_extra_"):]
    if key not in PANELS:
        return

    use_prem     = get_emoji_setting()
    auth_type    = config_writer.panel_auth_type(key)
    hint, ex     = _AUTH_FMT[auth_type]
    extras       = config_writer.get_accounts(key)
    next_num     = len(extras) + 2

    set_user_state(user_id, {"state": "AKUN_CRED", "panel_key": key, "auth_type": auth_type})

    try:
        await query.delete_message()
    except Exception:
        pass
    await context.bot.send_message(
        query.from_user.id,
        f'{e(_E_PLUS, "➕", use_prem)} <b>Tambah AKUN {next_num}</b> — <b>{key.upper()}</b>\n\n'
        f"Kirim kredensial dengan format:\n"
        f"<blockquote><code>{hint}</code>\nContoh: <code>{ex}</code></blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[iBtn("Batal", "others_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]]),
    )

async def handle_admin_del_akun(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)

    use_prem = get_emoji_setting()
    all_extras = config_writer.list_all()
    filled_keys = [
        k for k in PANELS
        if PANELS[k].get("url") and (
            config_writer.is_filled(PANELS[k]) or bool(all_extras.get(k))
        )
    ]

    if not filled_keys:
        kb = InlineKeyboardMarkup([[iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))]])
        try:
            await query.edit_message_text(
                f'{e(_E_TRASH, "🗑", use_prem)} Tidak ada akun panel yang bisa dihapus.',
                parse_mode="HTML", reply_markup=kb
            )
        except Exception:
            pass
        return

    rows = []
    for i in range(0, len(filled_keys), 2):
        row = [iBtn(filled_keys[i].upper(), f"pick_panel_del_{filled_keys[i]}", makeBtnKw("danger", _E_TRASH, use_prem))]
        if i + 1 < len(filled_keys):
            row.append(iBtn(filled_keys[i + 1].upper(), f"pick_panel_del_{filled_keys[i + 1]}", makeBtnKw("danger", _E_TRASH, use_prem)))
        rows.append(row)
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    txt = f'{e(_E_TRASH, "🗑", use_prem)} <b>Hapus Akun Panel</b>\nPilih panel:'
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_pick_panel_del(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    use_prem = get_emoji_setting()
    key      = query.data[len("pick_panel_del_"):]
    if key not in PANELS:
        return

    panel  = PANELS[key]
    extras = config_writer.get_accounts(key)
    rows   = []

    if config_writer.is_filled(panel):
        cred = config_writer.mask_cred(panel)
        rows.append([iBtn(f"AKUN 1 (Utama): {cred}", f"do_del_akun_{key}_primary",
                          makeBtnKw("danger", _E_TRASH, use_prem))])

    for i, a in enumerate(extras):
        cred = config_writer.mask_cred(a)
        rows.append([iBtn(f"AKUN {i + 2}: {cred}", f"do_del_akun_{key}_{i}",
                          makeBtnKw("danger", _E_TRASH, use_prem))])

    if not rows:
        await query.answer("Panel ini tidak memiliki akun.", show_alert=True)
        return

    rows.append([iBtn("Back", "admin_del_akun", makeBtnKw("", _E_BACK, use_prem))])
    try:
        await query.edit_message_text(
            f'{e(_E_TRASH, "🗑", use_prem)} <b>Hapus Akun — {key.upper()}</b>\n'
            'Pilih akun yang ingin dihapus:',
            parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows)
        )
    except Exception:
        await query.message.reply_text(
            f'{e(_E_TRASH, "🗑", use_prem)} <b>Hapus Akun — {key.upper()}</b>\n'
            'Pilih akun yang ingin dihapus:',
            parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows)
        )


async def handle_do_del_akun(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return

    raw   = query.data[len("do_del_akun_"):]
    parts = raw.rsplit("_", 1)
    if len(parts) != 2:
        await query.answer("Data tidak valid", show_alert=True)
        return
    key, idx_s = parts[0], parts[1]

    if idx_s == "primary":
        ok = config_writer.clear_primary_account(key)
        if ok:
            stop_scrapers_for_panel(key, from_idx=0)
        await query.answer(
            "✅ Akun 1 dihapus & scraper dihentikan" if ok else "❌ Gagal menghapus akun utama",
            show_alert=True,
        )
    else:
        try:
            idx = int(idx_s)
        except ValueError:
            await query.answer("Data tidak valid", show_alert=True)
            return
        ok = config_writer.remove_account(key, idx)
        if ok:
            stop_scrapers_for_panel(key, from_idx=idx + 1)
        await query.answer(
            f"✅ Akun {idx + 2} dihapus & scraper dihentikan" if ok else "❌ Akun tidak ditemukan",
            show_alert=True,
        )

    if ok:
        await handle_admin_del_akun(update, context)

async def handle_admin_edit_akun(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)

    use_prem   = get_emoji_setting()
    panel_keys = [k for k in PANELS if PANELS[k].get("url")]
    rows       = []
    for i in range(0, len(panel_keys), 2):
        row = [iBtn(panel_keys[i].upper(), f"pick_panel_edit_{panel_keys[i]}", makeBtnKw("", _E_EDIT, use_prem))]
        if i + 1 < len(panel_keys):
            row.append(iBtn(panel_keys[i + 1].upper(), f"pick_panel_edit_{panel_keys[i + 1]}", makeBtnKw("", _E_EDIT, use_prem)))
        rows.append(row)
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    txt = f'{e(_E_EDIT, "✏️", use_prem)} <b>Edit Akun</b>\nPilih panel:'
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_pick_panel_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    key = query.data[len("pick_panel_edit_"):]
    if key not in PANELS:
        return

    use_prem = get_emoji_setting()
    panel    = PANELS[key]
    extras   = config_writer.get_accounts(key)
    icon_on  = e(*E_ON,  use_prem)
    icon_off = e(*E_OFF, use_prem)

    pfill = config_writer.is_filled(panel)
    txt   = f'{e(_E_EDIT, "✏️", use_prem)} <b>Edit Akun — {key.upper()}</b>\nPilih slot yang ingin diedit:\n\n'
    txt  += f"{icon_on if pfill else icon_off} <b>AKUN 1</b> (Utama): "
    txt  += f"<code>{config_writer.mask_cred(panel)}</code>\n" if pfill else "<i>kosong</i>\n"

    kb = [[iBtn("AKUN 1 (Utama)", f"pick_slot_edit_{key}_primary_0", makeBtnKw("", _E_EDIT, use_prem))]]
    for i, a in enumerate(extras):
        txt += f"{icon_on} <b>AKUN {i + 2}</b>: <code>{config_writer.mask_cred(a)}</code>\n"
        kb.append([iBtn(f"AKUN {i + 2}", f"pick_slot_edit_{key}_extra_{i}", makeBtnKw("", _E_EDIT, use_prem))])
    next_num = len(extras) + 2
    kb.append([iBtn(f"➕ Tambah Akun {next_num} (Extra)", f"do_add_extra_{key}", makeBtnKw("success", _E_PLUS, use_prem))])
    kb.append([iBtn("Back", "admin_edit_akun", makeBtnKw("", _E_BACK, use_prem))])

    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))


async def handle_pick_slot_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()

    raw   = query.data[len("pick_slot_edit_"):]
    parts = raw.rsplit("_", 2)
    if len(parts) != 3:
        return
    key, stype, idx_s = parts
    try:
        idx = int(idx_s)
    except ValueError:
        return

    if key not in PANELS:
        return

    use_prem     = get_emoji_setting()
    auth_type    = config_writer.panel_auth_type(key)
    hint, ex     = _AUTH_FMT[auth_type]
    slot_num     = 1 if stype == "primary" else (idx + 2)

    set_user_state(user_id, {
        "state":     "AKUN_CRED_EDIT",
        "panel_key": key,
        "auth_type": auth_type,
        "slot_type": stype,
        "extra_idx": idx,
    })

    try:
        await query.delete_message()
    except Exception:
        pass
    await context.bot.send_message(
        query.from_user.id,
        f'{e(_E_EDIT, "✏️", use_prem)} <b>Edit AKUN {slot_num}</b> — <b>{key.upper()}</b>\n\n'
        f"Kirim kredensial <b>baru</b> dengan format:\n"
        f"<blockquote><code>{hint}</code>\nContoh: <code>{ex}</code></blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[iBtn("Batal", "others_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]]),
    )

async def handle_panel_onoff(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)

    use_prem   = get_emoji_setting()
    panel_keys = [k for k in PANELS if PANELS[k].get("url")]
    statuses   = get_panel_statuses()

    rows = []
    for i in range(0, len(panel_keys), 2):
        row = []
        for k in panel_keys[i:i + 2]:
            enabled = config_writer.is_panel_enabled(k)
            status  = statuses.get(k, "empty")
            name    = k.upper()
            
            if status == "empty":
                lbl   = f"{name} — Slot Kosong"
                style = "danger"
                icon  = _E_OFF
            elif not enabled:
                lbl   = f"{name} (OFF)"
                style = "danger"
                icon  = _E_OFF
            elif status == "ok":
                lbl   = name
                style = "success"
                icon  = _E_ON
            else: 
                lbl   = f"{name} — Login Gagal"
                style = "danger"
                icon  = _E_OFF

            row.append(iBtn(lbl, f"toggle_panel_{k}", makeBtnKw(style, icon, use_prem)))
        rows.append(row)
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    _E_CHART = "5258391025281408576"   
    e_on     = e(_E_ON,  "🟢", use_prem)
    e_off    = e(_E_OFF, "🔴", use_prem)
    txt = (
        f'{e(_E_CHART, "📊", use_prem)} <b>Panel Status</b>\n'
        "Klik tombol untuk toggle ON/OFF\n\n"
        f"{e_on} Login aktif  {e_off} OFF / Gagal"
    )
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_toggle_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return

    key    = query.data[len("toggle_panel_"):]
    cur_on = config_writer.is_panel_enabled(key)
    config_writer.set_panel_enabled(key, not cur_on)
    now_on = config_writer.is_panel_enabled(key)

    if not cur_on and now_on:
        _mark_skip_next(key)
    elif cur_on and not now_on:
        asyncio.create_task(stop_panel_scraper(key))

    await query.answer(
        f"✅ {key.upper()} diaktifkan" if now_on else f"🔴 {key.upper()} dinonaktifkan"
    )
    await handle_panel_onoff(update, context)


async def handle_staf_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan daftar co-owner. Hanya primary OWNER_ID yang bisa kelola."""
    query   = update.callback_query
    user_id = query.from_user.id
    if user_id != OWNER_ID:
        await query.answer("Hanya primary owner yang dapat mengakses Staf Management.", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)
    use_prem = get_emoji_setting()

    rows = []
    for oid in list(_owner_list):
        rows.append([iBtn(f"  {oid}", f"staf_del_{oid}", makeBtnKw("danger", _E_TRASH, use_prem))])
    rows.append([iBtn("  Tambah Co-Owner", "staf_add", makeBtnKw("success", _E_ADM_ADD, use_prem))])
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    txt = (
        f'{e(_E_OWNER, "👑", use_prem)} <b>Staf Management</b>\n'
        f'Primary Owner: <code>{OWNER_ID}</code>\n\n'
    )
    if _owner_list:
        txt += f'<b>Co-Owner ({len(_owner_list)}):</b>\n'
        for oid in _owner_list:
            txt += f'  • <code>{oid}</code>\n'
    else:
        txt += '<i>Belum ada co-owner terdaftar.</i>'

    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_staf_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Prompt input User ID untuk dijadikan co-owner."""
    query   = update.callback_query
    user_id = query.from_user.id
    if user_id != OWNER_ID:
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    use_prem = get_emoji_setting()
    set_user_state(user_id, {"state": "STAF_ADD_ID"})
    txt = (
        f'{e(_E_OWNER, "👑", use_prem)} <b>Tambah Co-Owner</b>\n\n'
        'Kirim <b>User ID</b> Telegram yang ingin dijadikan co-owner:\n'
        '<blockquote>Contoh: <code>1234567890</code></blockquote>'
    )
    kb = InlineKeyboardMarkup([[iBtn("Batal", "staf_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]])
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=kb)


async def handle_staf_del(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if user_id != OWNER_ID:
        await query.answer("Unauthorized", show_alert=True)
        return
    raw = query.data[len("staf_del_"):]
    try:
        target_id = int(raw)
    except ValueError:
        await query.answer("ID tidak valid", show_alert=True)
        return
    if target_id in _owner_list:
        _owner_list.remove(target_id)
        save_owner_list()
        await query.answer(f"✅ Co-owner {target_id} dihapus", show_alert=True)
    else:
        await query.answer("❌ ID tidak ditemukan", show_alert=True)
    await handle_staf_menu(update, context)


async def handle_chat_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)
    use_prem = get_emoji_setting()

    from database import Database as _DB
    groups = _DB.load_groups()

    rows = []
    for idx, gid in enumerate(groups):
        rows.append([iBtn(f"  {gid}", f"chat_del_{idx}", makeBtnKw("danger", _E_TRASH, use_prem))])
    rows.append([iBtn("  Tambah Chat", "chat_add", makeBtnKw("success", _E_CHAT, use_prem))])
    rows.append([iBtn("Back", "others_menu", makeBtnKw("", _E_BACK, use_prem))])

    txt = f'{e(_E_CHAT, "💬", use_prem)} <b>Chat Management</b>\n<i>Grup/Channel target penerimaan OTP</i>\n\n'
    if groups:
        txt += f'<b>Terdaftar ({len(groups)}):</b>\n'
        for gid in groups:
            txt += f'  • <code>{gid}</code>\n'
    else:
        txt += '<i>Belum ada grup/channel.\nTambah manual atau gunakan /addbot di dalam grup.</i>'

    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))


async def handle_chat_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    use_prem = get_emoji_setting()
    set_user_state(user_id, {"state": "CHAT_ADD_ID"})
    txt = (
        f'{e(_E_CHAT, "💬", use_prem)} <b>Tambah Chat Target OTP</b>\n\n'
        'Kirim <b>Chat ID</b> grup atau channel:\n'
        '<blockquote>Supergroup/Channel: <code>-1001234567890</code></blockquote>\n\n'
        '<i>Pastikan bot sudah menjadi member/admin di chat tersebut.</i>'
    )
    kb = InlineKeyboardMarkup([[iBtn("Batal", "chat_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]])
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=kb)


async def handle_chat_del(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    raw = query.data[len("chat_del_"):]
    try:
        idx = int(raw)
    except ValueError:
        await query.answer("Data tidak valid", show_alert=True)
        return
    from database import Database as _DB
    groups = _DB.load_groups()
    if idx < 0 or idx >= len(groups):
        await query.answer("❌ Chat tidak ditemukan (mungkin sudah dihapus)", show_alert=True)
        await handle_chat_menu(update, context)
        return
    removed = groups[idx]
    _DB.remove_group(removed)
    await query.answer(f"✅ Chat {removed} dihapus", show_alert=True)
    await handle_chat_menu(update, context)


def _autodel_kb(use_prem: bool = True) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            iBtn("Set Jam",    "autodel_set_jam",    makeBtnKw("",        _E_CALENDAR, use_prem)),
            iBtn("Set Menit",  "autodel_set_menit",  makeBtnKw("",        _E_CALENDAR, use_prem)),
            iBtn("Set Detik",  "autodel_set_detik",  makeBtnKw("",        _E_CALENDAR, use_prem)),
        ],
        [iBtn("Matikan (OFF)", "autodel_off", makeBtnKw("danger", _E_CANCEL, use_prem))],
        [iBtn("Back",            "others_menu", makeBtnKw("",       _E_BACK,   use_prem))],
    ])


async def handle_autodel_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    del_user_state(user_id)
    use_prem = get_emoji_setting()
    current  = get_autodelete_seconds()
    txt = (
        f'{e(_E_CALENDAR, "⏱", use_prem)} <b>Auto Delete OTP</b>\n\n'
        f'Status saat ini: <b>{_fmt_autodel(current)}</b>\n\n'
        '<i>Pilih satuan waktu lalu kirim angkanya.\n'
        'Contoh: pilih <b>Set Menit</b> → kirim <code>5</code> → pesan OTP '
        'di grup otomatis terhapus setelah 5 menit.</i>'
    )
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=_autodel_kb(use_prem))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=_autodel_kb(use_prem))


async def handle_autodel_set(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    use_prem = get_emoji_setting()

    unit = query.data[len("autodel_set_"):]  
    set_user_state(user_id, {"state": "AUTODEL_INPUT", "unit": unit})

    label = {"jam": "Jam", "menit": "Menit", "detik": "Detik"}.get(unit, unit.capitalize())
    txt = (
        f'{e(_E_CALENDAR, "⏱", use_prem)} <b>Set Auto Delete — {label}</b>\n\n'
        f'Kirim <b>angka {label.lower()}</b>:\n'
        f'<blockquote>Contoh: <code>5</code>  →  hapus setelah 5 {unit}</blockquote>'
    )
    kb = InlineKeyboardMarkup([[iBtn("Batal", "autodel_menu", makeBtnKw("danger", _E_CANCEL, use_prem))]])
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=kb)


async def handle_autodel_off(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query   = update.callback_query
    user_id = query.from_user.id
    if not is_owner(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    set_autodelete_seconds(0)
    use_prem = get_emoji_setting()
    txt = (
        f'{e(_E_CALENDAR, "⏱", use_prem)} <b>Auto Delete OTP</b>\n\n'
        'Status saat ini: <b>Nonaktif ❌</b>\n\n'
        '<i>Pesan OTP di grup tidak akan otomatis dihapus.</i>'
    )
    try:
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=_autodel_kb(use_prem))
    except Exception:
        await query.message.reply_text(txt, parse_mode="HTML", reply_markup=_autodel_kb(use_prem))


async def handle_owner_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not update.effective_user or not update.message:
        return False
    user_id = update.effective_user.id
    state   = _user_state.get(user_id)
    if not state or state.get("state") not in ("STAF_ADD_ID", "CHAT_ADD_ID", "AUTODEL_INPUT"):
        return False
    if not is_owner(user_id):
        return False

    stt      = state["state"]
    text     = (update.message.text or "").strip()
    use_prem = get_emoji_setting()
    del_user_state(user_id)

    if stt == "STAF_ADD_ID":
        if user_id != OWNER_ID:
            await update.message.reply_text("❌ Hanya primary owner yang bisa menambah co-owner.", parse_mode="HTML")
            return True
        try:
            target_id = int(text)
        except ValueError:
            await update.message.reply_text("❌ Format salah. Kirim User ID berupa angka.", parse_mode="HTML")
            return True
        if target_id == OWNER_ID:
            await update.message.reply_text("ℹ️ ID tersebut sudah menjadi primary owner.", parse_mode="HTML")
            return True
        if target_id in _owner_list:
            await update.message.reply_text("ℹ️ ID tersebut sudah terdaftar sebagai co-owner.", parse_mode="HTML")
            return True
        _owner_list.append(target_id)
        save_owner_list()
        await update.message.reply_text(
            f'{e(_E_OWNER, "✅", use_prem)} <b>Co-Owner berhasil ditambahkan!</b>\n'
            f'ID: <code>{target_id}</code>',
            parse_mode="HTML",
        )
        return True

    elif stt == "CHAT_ADD_ID":
        try:
            chat_id = int(text)
        except ValueError:
            await update.message.reply_text(
                "❌ Format salah. Kirim Chat ID berupa angka\n"
                "Contoh: <code>-1001234567890</code>",
                parse_mode="HTML",
            )
            return True
        from database import Database as _DB
        ok = _DB.add_group(str(chat_id))
        if ok:
            await update.message.reply_text(
                f'{e(_E_CHAT, "✅", use_prem)} <b>Chat berhasil ditambahkan!</b>\n'
                f'ID: <code>{chat_id}</code>\n\n'
                '<i>OTP akan dikirim ke chat ini.</i>',
                parse_mode="HTML",
            )
        else:
            await update.message.reply_text(
                f'ℹ️ Chat <code>{chat_id}</code> sudah terdaftar.',
                parse_mode="HTML",
            )
        return True

    elif stt == "AUTODEL_INPUT":
        unit = state.get("unit", "detik")
        try:
            val = int(text)
            if val <= 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                "❌ Harus berupa angka positif. Contoh: <code>5</code>",
                parse_mode="HTML",
            )
            return True

        multiplier = {"jam": 3600, "menit": 60, "detik": 1}.get(unit, 1)
        total_secs = val * multiplier
        set_autodelete_seconds(total_secs)

        label = {"jam": "jam", "menit": "menit", "detik": "detik"}.get(unit, unit)
        await update.message.reply_text(
            f'{e(_E_CALENDAR, "⏱", use_prem)} <b>Auto Delete diaktifkan!</b>\n\n'
            f'Pesan OTP di grup akan otomatis dihapus setelah:\n'
            f'<blockquote><b>{val} {label}</b>  ({total_secs} detik)</blockquote>',
            parse_mode="HTML",
        )
        return True

    return False


def _parse_cred(text: str, auth_type: str):
    text = text.strip()
    if auth_type == "api_key":
        if not text:
            return None
        return {"apiKey": text}
    parts = text.split("|", 1)
    if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
        return None
    c1, c2 = parts[0].strip(), parts[1].strip()
    if auth_type == "email_pass":
        return {"email": c1, "pass": c2}
    return {"user": c1, "pass": c2}


async def handle_akun_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message:
        return False
    user_id = update.effective_user.id
    state   = _user_state.get(user_id)
    if not state or state.get("state") not in ("AKUN_CRED", "AKUN_CRED_PRIMARY", "AKUN_CRED_EDIT"):
        return False
    if not is_owner(user_id):
        return False

    stt        = state["state"]
    panel_key  = state["panel_key"]
    auth_type  = state["auth_type"]
    text       = (update.message.text or "").strip()

    acct = _parse_cred(text, auth_type)
    if acct is None:
        fmt = _AUTH_FMT[auth_type][0]
        await update.message.reply_text(
            f"❌ Format salah! Kirim: <code>{fmt}</code>",
            parse_mode="HTML",
        )
        return True

    del_user_state(user_id)
    use_prem = get_emoji_setting()

    disp = (
        f"<code>{acct['apiKey'][:6]}...{acct['apiKey'][-4:]}</code>"
        if acct.get("apiKey")
        else f"<code>{acct.get('email') or acct.get('user')}</code>"
    )

    if stt == "AKUN_CRED_PRIMARY":
        ok = config_writer.set_primary_account(panel_key, acct)
        if not ok:
            await update.message.reply_text(
                f'{e(_E_TRASH, "❌", use_prem)} Panel tidak ditemukan.', parse_mode="HTML"
            )
            return True
        _reset_panel_sessions(panel_key, 0)
        await update.message.reply_text(
            f'{e(_E_PLUS, "✅", use_prem)} <b>AKUN 1 berhasil diset!</b>\n\n'
            f"<blockquote>Panel: <b>{panel_key.upper()}</b>\nAkun 1: {disp}</blockquote>",
            parse_mode="HTML",
        )
        notif = await update.message.reply_text(
            "⏳ <i>Mencoba login ke panel...</i>", parse_mode="HTML"
        )
        set_login_notify(panel_key, notif.chat_id, notif.message_id)
        trigger_panel_immediate_run(panel_key)
        return True

    elif stt == "AKUN_CRED":
        ok = config_writer.add_account(panel_key, acct)
        if not ok:
            await update.message.reply_text(
                f'{e(_E_TRASH, "❌", use_prem)} Akun ini sudah terdaftar untuk panel tersebut.',
                parse_mode="HTML"
            )
            return True
        total = len(config_writer.get_accounts(panel_key))
        await update.message.reply_text(
            f'{e(_E_PLUS, "✅", use_prem)} <b>Akun berhasil ditambahkan!</b>\n\n'
            f"<blockquote>Panel: <b>{panel_key.upper()}</b>\nAkun: {disp}\n"
            f"Total extra: {total}</blockquote>",
            parse_mode="HTML",
        )
        notif = await update.message.reply_text(
            "⏳ <i>Mencoba login ke panel...</i>", parse_mode="HTML"
        )
        set_login_notify(panel_key, notif.chat_id, notif.message_id)
        trigger_panel_immediate_run(panel_key)
        return True

    elif stt == "AKUN_CRED_EDIT":
        slot_type = state.get("slot_type", "primary")
        extra_idx = state.get("extra_idx", 0)
        if slot_type == "primary":
            ok       = config_writer.set_primary_account(panel_key, acct)
            slot_num = 1
            _reset_panel_sessions(panel_key, 0)
        else:
            ok       = config_writer.edit_account(panel_key, extra_idx, acct)
            slot_num = extra_idx + 2
            _reset_panel_sessions(panel_key, extra_idx + 1)
        if not ok:
            await update.message.reply_text(
                f'{e(_E_TRASH, "❌", use_prem)} Akun tidak ditemukan atau index tidak valid.',
                parse_mode="HTML"
            )
            return True
        await update.message.reply_text(
            f'{e(_E_PLUS, "✅", use_prem)} <b>AKUN {slot_num} berhasil diperbarui!</b>\n\n'
            f"<blockquote>Panel: <b>{panel_key.upper()}</b>\nAkun: {disp}</blockquote>",
            parse_mode="HTML",
        )
        notif = await update.message.reply_text(
            "⏳ <i>Mencoba login ke panel...</i>", parse_mode="HTML"
        )
        set_login_notify(panel_key, notif.chat_id, notif.message_id)
        trigger_panel_immediate_run(panel_key)
        return True

    return True

async def ranges_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        msg  = query.message
        edit = True
        del_user_state(query.from_user.id)
    else:
        msg  = update.message
        edit = False
        if update.effective_user:
            del_user_state(update.effective_user.id)

    services = {}
    for item in numbers_list:
        svc = item["service"]
        services[svc] = services.get(svc, 0) + item["total"]

    keyboard = []
    for svc, total in services.items():
        emoji_id = Helper.get_service_emoji(svc)
        keyboard.append([InlineKeyboardButton(
            text=f"{svc} ({total})",
            callback_data=f"range_service_{svc}",
            api_kwargs={"icon_custom_emoji_id": emoji_id, "style": "primary"}
        )])

    keyboard.append([
        InlineKeyboardButton(text=" 𝙰𝙳𝙳 𝙽𝙴𝚆", callback_data="add_new_start",
                             api_kwargs={"icon_custom_emoji_id": E_ADD[0], "style": "primary"}),
        InlineKeyboardButton(text=" 𝙱𝙰𝙲𝙺 𝙼𝙴𝙽𝚄", callback_data="back_owner_menu",
                             api_kwargs={"icon_custom_emoji_id": E_BACK[0], "style": "primary"}),
    ])
    keyboard.append([InlineKeyboardButton(
        text=" 𝙳𝙴𝙻𝙴𝚃𝙴 𝙰𝙻𝙻", callback_data="delete_all_confirm",
        api_kwargs={"icon_custom_emoji_id": E_TRASH[0], "style": "danger"}
    )])

    text_msg = "​⏤͟͟͞͞ 𝗡̶𝗼̶𝘄̶ 𝗔̶𝗰̶𝘁̶𝗶̶𝘃̶𝗲̶ 𝗥̶𝗮̶𝗻̶𝗴̶𝗲̶𝘀̶ 𝗦̶𝗲̶𝗿̶𝘃̶𝗶̶𝗰̶𝗲̶𝘀̶"
    if edit:
        await msg.edit_text(text_msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")
    else:
        await msg.reply_text(text_msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML")


async def range_service_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    await query.answer()
    service = query.data.split("_", 2)[-1]
    context.user_data["current_service"] = service

    keyboard = []
    for item in numbers_list:
        if item["service"] == service:
            ci       = country_data.get(item["country_code"],
                       {"name": item.get("country_name", item["country_code"]), "custom_emoji_id": E_BACK[0]})
            flag_eid = ci.get("custom_emoji_id", E_BACK[0])
            display  = item.get("display_name", ci["name"])
            keyboard.append([InlineKeyboardButton(
                text=f"{display} ({item['total']})",
                callback_data=f"range_country_{item['id']}",
                api_kwargs={"icon_custom_emoji_id": flag_eid, "style": "primary"}
            )])

    if not keyboard:
        await query.edit_message_text(f"No countries available for {html.escape(service)}.", parse_mode="HTML")
        return

    keyboard.append([
        InlineKeyboardButton(text=" 𝙳𝙴𝙻𝙴𝚃𝙴", callback_data="delete_range_service",
                             api_kwargs={"icon_custom_emoji_id": E_TRASH[0], "style": "danger"}),
        InlineKeyboardButton(text=" 𝙳𝙴𝙻𝙴𝚃𝙴 𝙰𝙻𝙻", callback_data="delete_all_service",
                             api_kwargs={"icon_custom_emoji_id": E_TRASH[0], "style": "danger"}),
    ])
    keyboard.append([InlineKeyboardButton(
        text=" 𝙱𝙰𝙲𝙺 𝙼𝙴𝙽𝚄", callback_data="ranges_menu",
        api_kwargs={"icon_custom_emoji_id": E_BACK[0], "style": "primary"}
    )])

    await query.edit_message_text(
        f"​⏤͟͟͞͞ 𝗡̶𝗼̶𝘄̶ 𝗔̶𝗰̶𝘁̶𝗶̶𝘃̶𝗲̶ 𝗥̶𝗮̶𝗻̶𝗴̶𝗲̶𝘀̶ 𝗦̶𝗲̶𝗿̶𝘃̶𝗶̶𝗰̶𝗲̶𝘀̶ {html.escape(service)}",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
    )


async def delete_range_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    service = context.user_data.get("current_service")
    if not service:
        await query.answer("Error")
        return

    keyboard = []
    for item in numbers_list:
        if item["service"] == service:
            ci       = country_data.get(item["country_code"],
                       {"name": item.get("country_name", item["country_code"]), "custom_emoji_id": E_BACK[0]})
            flag_eid = ci.get("custom_emoji_id", E_BACK[0])
            display  = item.get("display_name", ci["name"])
            keyboard.append([InlineKeyboardButton(
                text=html.escape(display),
                callback_data=f"del_country_{item['id']}",
                api_kwargs={"icon_custom_emoji_id": flag_eid, "style": "danger"}
            )])

    if not keyboard:
        await query.edit_message_text(f"No items to delete for {html.escape(service)}.", parse_mode="HTML")
        return

    keyboard.append([InlineKeyboardButton(
        text=" 𝙱𝙰𝙲𝙺 𝙼𝙴𝙽𝚄", callback_data="ranges_menu",
        api_kwargs={"icon_custom_emoji_id": E_BACK[0], "style": "primary"}
    )])
    await query.edit_message_text(
        f"⏤͟͟͞͞ ❨ 𝙋𝙡𝙚𝙖𝙨𝙚 𝙎𝙚𝙡𝙚𝙘𝙩 𝙏𝙤 𝘿𝙚𝙡𝙚𝙩𝙚 𝘾𝙤𝙪𝙣𝙩𝙧𝙮 𝙄𝙣 𝙎𝙚𝙧𝙫𝙞𝙘𝙚 {html.escape(service)}❩",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
    )


async def delete_specific_country(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    rid       = int(query.data.split("_")[-1])
    to_delete = next((item for item in numbers_list if item["id"] == rid), None)
    if to_delete:
        file_path = NUMBERS_DIR / to_delete["filename"]
        if file_path.exists():
            await asyncio.to_thread(file_path.unlink)
        numbers_list.remove(to_delete)
        save_numbers_list()
        service      = to_delete.get("service", "")
        country_code = to_delete.get("country_code", "")
        prefix_info  = PREFIXES.get(country_code)
        if prefix_info:
            country_iso = flag_to_iso(prefix_info[1])
            await asyncio.to_thread(db.pool_delete_country, service, country_iso)
        else:
            await asyncio.to_thread(db.pool_delete_service, service)
    await query.answer("Deleted")
    await ranges_menu(update, context)


async def delete_all_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    service = context.user_data.get("current_service")
    if not service:
        await query.answer("Error")
        return
    to_delete = [item for item in numbers_list if item["service"] == service]
    for item in to_delete:
        file_path = NUMBERS_DIR / item["filename"]
        if file_path.exists():
            await asyncio.to_thread(file_path.unlink)
        numbers_list.remove(item)
    save_numbers_list()
    await asyncio.to_thread(db.pool_delete_service, service)
    await query.answer("All deleted for this service")
    await ranges_menu(update, context)


async def delete_all_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    keyboard = [[
        InlineKeyboardButton(text="✅ YES", callback_data="delete_all_execute",
                             api_kwargs={"style": "danger"}),
        InlineKeyboardButton(text="❌ NO",  callback_data="ranges_menu",
                             api_kwargs={"style": "primary"}),
    ]]
    await query.edit_message_text(
        "⚠️ Are you sure you want to delete ALL numbers across all services?",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="HTML"
    )


async def delete_all_execute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    for item in numbers_list:
        file_path = NUMBERS_DIR / item["filename"]
        if file_path.exists():
            await asyncio.to_thread(file_path.unlink)
    numbers_list.clear()
    save_numbers_list() 
    await asyncio.to_thread(db.pool_delete_all)
    await query.answer("All numbers deleted")
    await ranges_menu(update, context)

async def add_new_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return
    await query.answer()
    sent = await query.message.edit_text(
        "╭ 𝙋𝙡𝙚𝙖𝙨𝙚 𝙨𝙚𝙣𝙙 𝙩𝙝𝙚 .𝙩𝙭𝙩 𝙛𝙞𝙡𝙚 𝙘𝙤𝙣𝙩𝙖𝙞𝙣𝙞𝙣𝙜 𝙣𝙪𝙢𝙗𝙚𝙧𝙨\n"
        "⎜ 𝘑𝘶𝘴𝘵 𝘯𝘶𝘮𝘣𝘦𝘳𝘴 𝘰𝘳 𝘮𝘪𝘹𝘦𝘥 𝘵𝘦𝘹𝘵\n"
        "╰ ❨ 𝘐 𝘸𝘪𝘭𝘭 𝘧𝘪𝘭𝘵𝘦𝘳 𝘷𝘢𝘭𝘪𝘥 𝘯𝘶𝘮𝘣𝘦𝘳𝘴 ❩ ",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(text="𝙲𝙰𝙽𝙲𝙻𝙴", callback_data="ranges_menu",
                                 api_kwargs={"icon_custom_emoji_id": E_CANCEL[0], "style": "danger"})
        ]]),
        parse_mode="HTML"
    )
    context.user_data["add_new_prompt_msg_id"] = sent.message_id
    return ADD_NEW_STATE


async def receive_number_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id  = update.effective_user.id
    if not is_admin(user_id):
        return ConversationHandler.END

    document = update.message.document
    if not document or not document.file_name.endswith(".txt"):
        await update.message.reply_text("Please send a .txt file.", parse_mode="HTML")
        return ADD_NEW_STATE

    file         = await context.bot.get_file(document.file_id)
    content      = await file.download_as_bytearray()
    text_content = content.decode("utf-8", errors="ignore")
    numbers      = Helper.extract_numbers_from_file(text_content)
    if not numbers:
        await update.message.reply_text("No valid numbers found.", parse_mode="HTML")
        return ConversationHandler.END

    numbers = list(set(numbers))
    context.user_data["new_numbers"] = numbers
    await update.message.delete()

    prompt_msg_id = context.user_data.get("add_new_prompt_msg_id")
    if prompt_msg_id:
        try:
            await context.bot.delete_message(
                chat_id=update.effective_chat.id,
                message_id=prompt_msg_id
            )
        except Exception:
            pass
        context.user_data.pop("add_new_prompt_msg_id", None)

    numbers_by_country = {}
    for phone in numbers:
        code, ci = Helper.detect_country(phone)
        if not code:
            continue
        numbers_by_country.setdefault(code, []).append(phone)

    if not numbers_by_country:
        await update.message.reply_text("No valid country detected.", parse_mode="HTML")
        return ConversationHandler.END

    exploded_id = "5276032951342088188"
    thunder_id  = E_GET_NUM[0]
    up_id       = E_UP[0]

    sms_message = "▫ New Number Found ▫"
    country_names = []
    for code, phone_list in numbers_by_country.items():
        c_info = country_data.get(code, {"name": code, "custom_emoji_id": E_BACK[0]})
        country_names.append((c_info, len(phone_list)))
        sms_message += f"\n▫ {c_info['name']} ({len(phone_list)}) ▫"
    sms_message += "\n\n▫ Now send the service name ▫"

    positions = [i for i, ch in enumerate(sms_message) if ch == "▫"]
    entities  = []
    p0, p1    = positions[0], positions[1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p0]), length=1, custom_emoji_id=exploded_id))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p1]), length=1, custom_emoji_id=exploded_id))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p0 + 2]), length=p1 - (p0 + 2)))
    idx = 2
    for (c_info, count) in country_names:
        p_left, p_right = positions[idx], positions[idx + 1]
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_left]),  length=1, custom_emoji_id=c_info.get("custom_emoji_id", E_BACK[0])))
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_right]), length=1, custom_emoji_id=thunder_id))
        entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p_left + 2]), length=p_right - (p_left + 2)))
        idx += 2
    p_last_left, p_last_right = positions[-2], positions[-1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_last_left]),  length=1, custom_emoji_id=up_id))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_last_right]), length=1, custom_emoji_id=up_id))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p_last_left + 2]), length=p_last_right - (p_last_left + 2)))

    service_kb = build_addnum_service_kb(0)
    await update.message.reply_text(text=sms_message, entities=entities, reply_markup=service_kb)
    return AWAIT_SERVICE_PICK


async def handle_addnum_svc_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return AWAIT_SERVICE_PICK
    try:
        page = int(query.data.split("_")[-1])
    except (ValueError, IndexError):
        await query.answer("Data tidak valid.", show_alert=True)
        return AWAIT_SERVICE_PICK
    await query.answer()
    try:
        await query.edit_message_reply_markup(reply_markup=build_addnum_service_kb(page))
    except Exception:
        pass
    return AWAIT_SERVICE_PICK


async def receive_service_pick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id
    if not is_admin(user_id):
        await query.answer("Unauthorized", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    service = query.data[len("addnum_svc_"):]
    suffix  = ""
    numbers = context.user_data.get("new_numbers", [])
    if not numbers:
        try:
            await query.edit_message_text("Error: nomor tidak ditemukan. Silakan kirim file lagi.", parse_mode="HTML")
        except Exception:
            pass
        return ConversationHandler.END

    numbers_by_country: dict = {}
    for phone in numbers:
        code, c_info = Helper.detect_country(phone)
        if not code:
            continue
        numbers_by_country.setdefault(code, []).append(phone)

    added_info = []
    for country_code, phone_list in numbers_by_country.items():
        c_info    = country_data.get(country_code, {"name": country_code, "custom_emoji_id": E_BACK[0]})
        existing  = [i for i in numbers_list if i["service"] == service and i["country_code"] == country_code and i.get("suffix", "") == suffix]
        next_num  = len(existing) + 1
        base_disp = f"{c_info['name']} {suffix}".strip()
        display   = f"{base_disp} {next_num:02d}" if next_num > 1 else base_disp

        max_id   = max([i["id"] for i in numbers_list]) if numbers_list else 0
        new_id   = max_id + 1
        filename = f"{service} {suffix}_{country_code}_{new_id}.txt".replace("  ", " ").strip()
        file_path = NUMBERS_DIR / filename

        existing_set: set = set()
        if file_path.exists():
            def _read_existing():
                with open(file_path, "r", encoding="utf-8") as f:
                    return set(line.strip() for line in f if line.strip())
            existing_set = await asyncio.to_thread(_read_existing)

        new_to_add = [p for p in phone_list if p not in existing_set]
        if new_to_add:
            def _write():
                with open(file_path, "a", encoding="utf-8") as f:
                    for p in new_to_add:
                        f.write(p + "\n")
            await asyncio.to_thread(_write)
            total = len(new_to_add)
            numbers_list.append({
                "id": new_id, "service": service,
                "country_code": country_code, "country_name": c_info["name"],
                "display_name": display, "suffix": suffix,
                "filename": filename, "total": total,
            })
            save_numbers_list()
            added_info.append((c_info, service, total, display))

            prefix_info = PREFIXES.get(country_code)
            if prefix_info:
                flag_emoji  = prefix_info[1]
                country_iso = flag_to_iso(flag_emoji)
                
                clean_nums = [p.lstrip("+") for p in new_to_add]
                await asyncio.to_thread(
                    db.pool_insert_numbers,
                    clean_nums, c_info["name"], country_iso, flag_emoji, service
                )

    if not added_info:
        try:
            await query.edit_message_text(
                "Tidak ada nomor baru yang ditambahkan (duplikat atau negara tidak dikenal).",
                parse_mode="HTML"
            )
        except Exception:
            await query.message.reply_text(
                "Tidak ada nomor baru yang ditambahkan (duplikat atau negara tidak dikenal).",
                parse_mode="HTML"
            )
        return ConversationHandler.END

    context.user_data["added_info"]     = added_info
    context.user_data["added_services"] = [service]
    context.user_data["added_suffix"]   = suffix

    exploded_id = "5276032951342088188"
    up_id       = E_UP[0]
    svc_eid     = Helper.get_service_emoji(service)

    sms_message = "▫ New Number Found ▫"
    for c_info, srv, count, display in added_info:
        sms_message += f"\n▫ {display} ({count}) ▫"
    sms_message += f"\n\n▫ {service} ▫"
    sms_message += "\n\n▫ Konfirmasi tambah nomor? ▫"

    positions = [i for i, ch in enumerate(sms_message) if ch == "▫"]
    entities  = []
    p0, p1    = positions[0], positions[1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p0]), length=1, custom_emoji_id=exploded_id))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p1]), length=1, custom_emoji_id=exploded_id))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p0 + 2]), length=p1 - (p0 + 2)))
    idx = 2
    for c_info, srv, count, display in added_info:
        p_left, p_right = positions[idx], positions[idx + 1]
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_left]),  length=1, custom_emoji_id=c_info.get("custom_emoji_id", E_BACK[0])))
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_right]), length=1, custom_emoji_id=svc_eid))
        entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p_left + 2]), length=p_right - (p_left + 2)))
        idx += 2
    p_sv, p_sv2 = positions[idx], positions[idx + 1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_sv]),  length=1, custom_emoji_id=svc_eid))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_sv2]), length=1, custom_emoji_id=svc_eid))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p_sv + 2]), length=p_sv2 - (p_sv + 2)))
    idx += 2
    p_ask, p_ask2 = positions[idx], positions[idx + 1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_ask]),  length=1, custom_emoji_id=up_id))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p_ask2]), length=1, custom_emoji_id=up_id))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p_ask + 2]), length=p_ask2 - (p_ask + 2)))

    keyboard = [[InlineKeyboardButton(
        text=" DONE", callback_data="done_add_numbers",
        api_kwargs={"icon_custom_emoji_id": E_DONE[0], "style": "success"}
    )]]
    try:
        await query.edit_message_text(text=sms_message, entities=entities, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception:
        await query.message.reply_text(text=sms_message, entities=entities, reply_markup=InlineKeyboardMarkup(keyboard))
    return AWAIT_DONE_CONFIRM


async def done_add_numbers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query      = update.callback_query
    await query.answer()
    added_info = context.user_data.get("added_info", [])
    services   = context.user_data.get("added_services", [])
    suffix     = context.user_data.get("added_suffix", "")
    if added_info:
        total_numbers       = sum(c for _, _, c, _ in added_info)
        first_c_info, first_svc, _, first_display = added_info[0]
        asyncio.create_task(broadcast_new_numbers(
            query, context, total_numbers, services, suffix, first_c_info, first_svc, first_display
        ))
    for key in ("added_info", "added_services", "added_suffix", "new_numbers"):
        context.user_data.pop(key, None)
    await ranges_menu(update, context)
    return ConversationHandler.END


async def broadcast_new_numbers(
    query, context: ContextTypes.DEFAULT_TYPE,
    total: int, services: list, suffix: str,
    country_info: dict, first_service: str, display_name: str
):
    country_name     = country_info.get("name", "Unknown")
    country_flag_eid = country_info.get("custom_emoji_id", E_BACK[0])
    svc_eid          = Helper.get_service_emoji(first_service)
    siren_id         = E_SIREN[0]
    thunder_id       = E_GET_NUM[0]
    calendar_id      = "5413879192267805083"

    sms_message = (
        f"▫ New Stock numbers Added ▫\n\n"
        f"▫ {display_name} ▫ {first_service}\n"
        f"▫ {total} Numbers\n\n"
        f"▫ Started Running Traffic Now ▫"
    )
    positions = [i for i, ch in enumerate(sms_message) if ch == "▫"]
    entities  = []

    p0, p1 = positions[0], positions[1]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p0]), length=1, custom_emoji_id=siren_id))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p1]), length=1, custom_emoji_id=siren_id))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p0 + 2]), length=p1 - (p0 + 2)))
    p2, p3 = positions[2], positions[3]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p2]), length=1, custom_emoji_id=country_flag_eid))
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p3]), length=1, custom_emoji_id=svc_eid))
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p2 + 2]), length=p3 - (p2 + 2)))
    p4 = positions[4]
    entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p4]), length=1, custom_emoji_id=calendar_id))
    end4 = positions[5] if len(positions) > 5 else len(sms_message)
    entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p4 + 2]), length=end4 - (p4 + 2)))
    if len(positions) > 6:
        p5, p6 = positions[5], positions[6]
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p5]), length=1, custom_emoji_id=thunder_id))
        entities.append(MessageEntity(type="custom_emoji", offset=utf16_len(sms_message[:p6]), length=1, custom_emoji_id=thunder_id))
        entities.append(MessageEntity(type="bold", offset=utf16_len(sms_message[:p5 + 2]), length=p6 - (p5 + 2)))

    bot_username = (await context.bot.get_me()).username
    url          = f"https://t.me/{bot_username}?start=direct"

    channel_kb = [[InlineKeyboardButton(
        text=f"{display_name} - {first_service}",
        url=url,
        api_kwargs={"style": "success", "icon_custom_emoji_id": country_flag_eid}
    )]]
    admin_id = query.from_user.id

    if CH_NUMBERS_ID:
        try:
            source_msg = await context.bot.send_message(
                chat_id=admin_id,
                text=sms_message,
                entities=entities,
                reply_markup=InlineKeyboardMarkup(channel_kb)
            )
            await context.bot.forward_message(
                chat_id=CH_NUMBERS_ID,
                from_chat_id=admin_id,
                message_id=source_msg.message_id
            )
        except Exception:
            pass

    user_text = (
        f'{e(E_NEW[0], "🆕")} <b>New Stock Added</b> {e(E_STAR[0], "⭐️")}\n'
        f'{e(country_flag_eid, "▫")} | '
        f'{e(svc_eid, "▫")} <b>{first_service.upper()}</b>'
    )

    range_id = None
    for item in reversed(numbers_list):
        if item["service"] == first_service and item["country_name"] == country_name:
            range_id = item["id"]
            break
    if not range_id and numbers_list:
        range_id = numbers_list[-1]["id"]

    user_kb = [[InlineKeyboardButton(
        text="GET NUMBER",
        callback_data=f"view_num_{range_id}",
        api_kwargs={"style": "primary", "icon_custom_emoji_id": E_GET_NUM[0]}
    )]]

    async def _send(uid):
        async with BROADCAST_SEMAPHORE:
            try:
                await context.bot.send_message(
                    chat_id=uid, text=user_text,
                    parse_mode="HTML", reply_markup=InlineKeyboardMarkup(user_kb)
                )
            except Exception:
                pass

    tasks = [asyncio.create_task(_send(uid)) for uid in users_db.keys() if str(uid) != str(OWNER_ID)]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def cancel_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    await ranges_menu(update, context)
    return ConversationHandler.END

async def add_admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_owner(user_id):
        await update.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    try:
        target_id = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /addadmin <user_id>", parse_mode="HTML")
        return
    if target_id == OWNER_ID:
        await update.message.reply_text("Owner is already super admin.", parse_mode="HTML")
        return
    if target_id in admin_list:
        await update.message.reply_text("User is already an admin.", parse_mode="HTML")
        return
    admin_list.append(target_id)
    save_admin_list(admin_list)
    await update.message.reply_text(f"User {target_id} added as admin.", parse_mode="HTML")


async def del_admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_owner(user_id):
        await update.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    try:
        target_id = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /deladmin <user_id>", parse_mode="HTML")
        return
    if target_id == OWNER_ID:
        await update.message.reply_text("Cannot remove owner.", parse_mode="HTML")
        return
    if target_id not in admin_list:
        await update.message.reply_text("User is not an admin.", parse_mode="HTML")
        return
    admin_list.remove(target_id)
    save_admin_list(admin_list)
    await update.message.reply_text(f"User {target_id} removed from admins.", parse_mode="HTML")


async def list_admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not (is_owner(user_id) or user_id in admin_list):
        await update.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    if not admin_list:
        await update.message.reply_text("No admins besides owner.", parse_mode="HTML")
        return
    lines = []
    for aid in admin_list:
        try:
            user = await context.bot.get_chat(aid)
            name = user.full_name
            uname = f"@{user.username}" if user.username else "No username"
            lines.append(f"• {name} ({uname}) - ID: {aid}")
        except Exception:
            lines.append(f"• ID: {aid} (cannot fetch info)")
    await update.message.reply_text("Admin list:\n" + "\n".join(lines), parse_mode="HTML")


async def cfd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_owner(user_id):
        await update.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    replied = update.message.reply_to_message
    if replied:
        asyncio.create_task(_broadcast_copy(update, context, replied))
        await update.message.reply_text("Broadcast started in background.", parse_mode="HTML")
    else:
        text = update.message.text.replace("/cfd", "", 1).strip()
        if not text:
            await update.message.reply_text("Usage: /cfd <message> or reply to a message", parse_mode="HTML")
            return
        asyncio.create_task(_broadcast_text(update, context, html.escape(text)))
        await update.message.reply_text("Broadcast started in background.", parse_mode="HTML")


async def fwd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_owner(user_id):
        await update.message.reply_text("Unauthorized", parse_mode="HTML")
        return
    replied = update.message.reply_to_message
    if not replied:
        await update.message.reply_text("Reply to a message to forward.", parse_mode="HTML")
        return
    asyncio.create_task(_broadcast_forward(update, context, replied))
    await update.message.reply_text("Forward started in background.", parse_mode="HTML")


async def _broadcast_copy(update: Update, context: ContextTypes.DEFAULT_TYPE, replied):
    async def _copy(uid):
        async with BROADCAST_SEMAPHORE:
            try:
                await replied.copy(chat_id=uid)
            except Exception:
                pass
    tasks = [asyncio.create_task(_copy(uid)) for uid in users_db.keys()]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def _broadcast_text(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    async def _send(uid):
        async with BROADCAST_SEMAPHORE:
            try:
                await context.bot.send_message(chat_id=uid, text=text, parse_mode="HTML")
            except Exception:
                pass
    tasks = [asyncio.create_task(_send(uid)) for uid in users_db.keys()]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def _broadcast_forward(update: Update, context: ContextTypes.DEFAULT_TYPE, replied):
    async def _fwd(uid):
        async with BROADCAST_SEMAPHORE:
            try:
                await replied.forward(chat_id=uid)
            except Exception:
                pass
    tasks = [asyncio.create_task(_fwd(uid)) for uid in users_db.keys()]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
