import asyncio
import sys
from pathlib import Path

_LIB_DIR = Path(__file__).resolve().parent / "app"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ConversationHandler, filters,
    ContextTypes,
)
from telegram.constants import ParseMode

import helpers
import config_writer
from config import BOT_TOKEN, PANEL_ACCOUNTS
from database import Database
from helpers import (
    log_ok, log_start,
    _scraper_registry,
    ADD_NEW_STATE, AWAIT_SERVICE_PICK, AWAIT_DONE_CONFIRM,
    del_user_state,
)

from user import (
    start, handle_menu_buttons, check_verify_callback,
    information_button, otps_groups_button,
    get_numbers_callback, select_service,
    send_numbers_file,
    handle_request_service, handle_gn_back_service,
    handle_get_numbers, handle_view_num, handle_country_pagination,
    handle_country_search_trigger, handle_country_search_input,
    live_traffic_handler, live_traffic_refresh,
    handle_language_choice,   # <-- ditambahkan
)
from cek_otp import handle_cancel_cek_otp, handle_cari_otp_lagi, handle_cek_otp_input
from backup import backup_all_files
from admin import (
    owner_menu, back_owner_menu, others_menu,
    ranges_menu, range_service_detail,
    delete_range_service, delete_specific_country,
    delete_all_service, delete_all_confirm, delete_all_execute,
    add_new_start, receive_number_file,
    handle_addnum_svc_page, receive_service_pick,
    done_add_numbers, cancel_add,
    add_admin_command, del_admin_command, list_admin_command,
    cfd_command, fwd_command,
    handle_admin_add_akun, handle_pick_panel_add,
    handle_do_set_primary, handle_do_add_extra,
    handle_admin_del_akun, handle_pick_panel_del, handle_do_del_akun,
    handle_admin_edit_akun, handle_pick_panel_edit,
    handle_pick_slot_edit,
    handle_akun_text_input,
    handle_panel_onoff, handle_toggle_panel,
    handle_staf_menu, handle_staf_add, handle_staf_del,
    handle_chat_menu, handle_chat_add, handle_chat_del,
    handle_owner_text_input,
    handle_autodel_menu, handle_autodel_set, handle_autodel_off,
)


class BotHandler:
    async def addbot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        if chat.type not in ('group', 'supergroup'):
            await update.message.reply_text("❌ Command ini hanya untuk digunakan di grup.")
            return
        gid = str(chat.id)
        if Database.add_group(gid):
            await update.message.reply_text("✅ Grup berhasil didaftarkan! Bot siap.")
            log_ok("ADDBOT", f"Grup terdaftar: {gid} ({chat.title})")
        else:
            await update.message.reply_text("ℹ️ Grup ini sudah terdaftar sebelumnya.")

    async def delgrup_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        if chat.type not in ('group', 'supergroup'):
            await update.message.reply_text(
                "❌ Command <b>/delgrup</b> hanya bisa digunakan di dalam grup.",
                parse_mode="HTML"
            )
            return
        gid = str(chat.id)
        if Database.remove_group(gid):
            await update.message.reply_text(
                f"✅ Grup ini (<code>{gid}</code>) berhasil dihapus dari target OTP.",
                parse_mode="HTML"
            )
            log_ok("DELGRUP", f"Grup dihapus: {gid} ({chat.title})")
        else:
            await update.message.reply_text("ℹ️ Grup ini belum terdaftar sebagai target OTP.")

    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        lines = ['📊 <b>Status Panel Bot</b>\n']
        for s in _scraper_registry:
            detected = getattr(s, '_auto_type', '') or ''
            ptype = getattr(s, 'ptype', '')
            tag_info = f'({detected})' if detected else f'({ptype})'
            lines.append(f'✅ {s.panel} [{s.account}]  <i>{tag_info}</i>')
        if not _scraper_registry:
            lines.append('ℹ️ Belum ada scraper aktif.')
        lines.append(f'\n🔢 Total: {len(_scraper_registry)} akun aktif')
        await update.message.reply_text('\n'.join(lines), parse_mode=ParseMode.HTML)


def _sync_numbers_to_pool():
    from helpers import numbers_list, PREFIXES, flag_to_iso, NUMBERS_DIR
    import database as _db

    synced_total = 0
    for item in numbers_list:
        country_code = item.get("country_code", "")
        service = item.get("service", "")
        filename = item.get("filename", "")
        country_name = item.get("country_name", "")

        prefix_info = PREFIXES.get(country_code)
        if not prefix_info or not filename:
            continue

        flag_emoji = prefix_info[1]
        country_iso = flag_to_iso(flag_emoji)

        file_path = NUMBERS_DIR / filename
        if not file_path.exists():
            continue

        try:
            lines = file_path.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue

        nums = [ln.strip().lstrip("+") for ln in lines if ln.strip()]
        if nums:
            _db.pool_insert_numbers(nums, country_name, country_iso, flag_emoji, service)
            synced_total += len(nums)

    if synced_total:
        print(f"  \x1b[96m[POOL]\x1b[0m  {synced_total} nomor disinkron txt → pool SQLite")


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN tidak ditemukan di config.py!")

    Database.init_db()
    _sync_numbers_to_pool()
    config_writer.load_extra_accounts()
    helpers._init_user_state()

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .build()
    )

    helpers._bot_app = application

    async def _callback_clear_state(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user:
            del_user_state(update.effective_user.id)

    application.add_handler(CallbackQueryHandler(_callback_clear_state), group=-1)

    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_new_start, pattern="^add_new_start$")],
        states={
            ADD_NEW_STATE: [MessageHandler(filters.Document.ALL, receive_number_file)],
            AWAIT_SERVICE_PICK: [
                CallbackQueryHandler(receive_service_pick, pattern="^addnum_svc_(?!page_)"),
                CallbackQueryHandler(handle_addnum_svc_page, pattern="^addnum_svc_page_"),
            ],
            AWAIT_DONE_CONFIRM: [
                CallbackQueryHandler(done_add_numbers, pattern="^done_add_numbers$")
            ],
        },
        fallbacks=[CallbackQueryHandler(cancel_add, pattern="^ranges_menu$")],
        per_message=False,
    )
    application.add_handler(conv_handler)

    handler = BotHandler()
    _PM = filters.ChatType.PRIVATE

    application.add_handler(CommandHandler("start", start, filters=_PM))
    application.add_handler(CommandHandler("addbot", handler.addbot_command))
    application.add_handler(CommandHandler("delgrup", handler.delgrup_command))
    application.add_handler(CommandHandler("status", handler.status_command, filters=_PM))
    application.add_handler(CommandHandler("cfd", cfd_command, filters=_PM))
    application.add_handler(CommandHandler("fwd", fwd_command, filters=_PM))
    application.add_handler(CommandHandler("addadmin", add_admin_command, filters=_PM))
    application.add_handler(CommandHandler("deladmin", del_admin_command, filters=_PM))
    application.add_handler(CommandHandler("listadmin", list_admin_command, filters=_PM))

    # callback bahasa
    application.add_handler(
        CallbackQueryHandler(handle_language_choice, pattern="^set_lang_(id|en|hi|ur|ar|bn)$")
    )

    application.add_handler(CallbackQueryHandler(live_traffic_refresh, pattern="^livetraffic_refresh$"))
    application.add_handler(CallbackQueryHandler(handle_cancel_cek_otp, pattern="^cancel_cek_otp$"))
    application.add_handler(CallbackQueryHandler(handle_cari_otp_lagi, pattern="^cari_otp_lagi$"))
    application.add_handler(CallbackQueryHandler(check_verify_callback, pattern="^check_verify$"))
    application.add_handler(CallbackQueryHandler(information_button, pattern="^information$"))
    application.add_handler(CallbackQueryHandler(otps_groups_button, pattern="^otps_groups$"))
    application.add_handler(CallbackQueryHandler(owner_menu, pattern="^owner_menu$"))
    application.add_handler(CallbackQueryHandler(back_owner_menu, pattern="^back_owner_menu$"))
    application.add_handler(CallbackQueryHandler(others_menu, pattern="^others_menu$"))
    application.add_handler(CallbackQueryHandler(ranges_menu, pattern="^ranges_menu$"))
    application.add_handler(CallbackQueryHandler(range_service_detail, pattern="^range_service_"))
    application.add_handler(CallbackQueryHandler(delete_range_service, pattern="^delete_range_service$"))
    application.add_handler(CallbackQueryHandler(delete_specific_country, pattern="^del_country_"))
    application.add_handler(CallbackQueryHandler(delete_all_service, pattern="^delete_all_service$"))
    application.add_handler(CallbackQueryHandler(delete_all_confirm, pattern="^delete_all_confirm$"))
    application.add_handler(CallbackQueryHandler(delete_all_execute, pattern="^delete_all_execute$"))
    application.add_handler(CallbackQueryHandler(get_numbers_callback, pattern="^get_numbers$"))
    application.add_handler(CallbackQueryHandler(select_service, pattern="^select_service_"))
    application.add_handler(CallbackQueryHandler(send_numbers_file, pattern="^get_number_"))
    application.add_handler(CallbackQueryHandler(handle_request_service, pattern="^reqsvc_"))
    application.add_handler(CallbackQueryHandler(handle_request_service, pattern="^changecountry_"))
    application.add_handler(CallbackQueryHandler(handle_gn_back_service, pattern="^gn_back_service$"))
    application.add_handler(CallbackQueryHandler(handle_view_num, pattern="^view_num_"))
    application.add_handler(CallbackQueryHandler(handle_get_numbers, pattern="^getnums_"))
    application.add_handler(CallbackQueryHandler(handle_get_numbers, pattern="^refreshnums_"))
    application.add_handler(CallbackQueryHandler(handle_get_numbers, pattern="^changenums_"))
    application.add_handler(CallbackQueryHandler(handle_country_pagination, pattern="^cop_"))
    application.add_handler(CallbackQueryHandler(handle_country_search_trigger, pattern="^cos_"))
    application.add_handler(CallbackQueryHandler(lambda u, c: None, pattern="^noop_co$"))
    application.add_handler(CallbackQueryHandler(handle_admin_add_akun, pattern="^admin_add_akun$"))
    application.add_handler(CallbackQueryHandler(handle_pick_panel_add, pattern="^pick_panel_add_"))
    application.add_handler(CallbackQueryHandler(handle_do_set_primary, pattern="^do_set_primary_"))
    application.add_handler(CallbackQueryHandler(handle_do_add_extra, pattern="^do_add_extra_"))
    application.add_handler(CallbackQueryHandler(handle_admin_del_akun, pattern="^admin_del_akun$"))
    application.add_handler(CallbackQueryHandler(handle_pick_panel_del, pattern="^pick_panel_del_"))
    application.add_handler(CallbackQueryHandler(handle_do_del_akun, pattern="^do_del_akun_"))
    application.add_handler(CallbackQueryHandler(handle_admin_edit_akun, pattern="^admin_edit_akun$"))
    application.add_handler(CallbackQueryHandler(handle_pick_panel_edit, pattern="^pick_panel_edit_"))
    application.add_handler(CallbackQueryHandler(handle_pick_slot_edit, pattern="^pick_slot_edit_"))
    application.add_handler(CallbackQueryHandler(handle_panel_onoff, pattern="^admin_panel_status$"))
    application.add_handler(CallbackQueryHandler(handle_toggle_panel, pattern="^toggle_panel_"))
    application.add_handler(CallbackQueryHandler(handle_staf_menu, pattern="^staf_menu$"))
    application.add_handler(CallbackQueryHandler(handle_staf_add, pattern="^staf_add$"))
    application.add_handler(CallbackQueryHandler(handle_staf_del, pattern="^staf_del_"))
    application.add_handler(CallbackQueryHandler(handle_chat_menu, pattern="^chat_menu$"))
    application.add_handler(CallbackQueryHandler(handle_chat_add, pattern="^chat_add$"))
    application.add_handler(CallbackQueryHandler(handle_chat_del, pattern="^chat_del_"))
    application.add_handler(CallbackQueryHandler(handle_autodel_menu, pattern="^autodel_menu$"))
    application.add_handler(CallbackQueryHandler(handle_autodel_set, pattern="^autodel_set_"))
    application.add_handler(CallbackQueryHandler(handle_autodel_off, pattern="^autodel_off$"))
    application.add_handler(CallbackQueryHandler(backup_all_files, pattern="^backup_all_files$"))

    async def _text_router(update: Update, context):
        if not update.effective_user or not update.message:
            return
        chat = update.effective_chat
        if chat and chat.type in ("group", "supergroup", "channel"):
            return

        handled = await handle_cek_otp_input(update, context)
        if handled:
            return
        handled = await handle_country_search_input(update, context)
        if handled:
            return
        handled = await handle_owner_text_input(update, context)
        if handled:
            return
        handled = await handle_akun_text_input(update, context)
        if handled:
            return
        await handle_menu_buttons(update, context)

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _text_router))

    def _is_active(c):
        return bool(c["api_key"].strip()) or bool(c["user"].strip() and c["password"].strip())

    active_cfgs = [c for c in PANEL_ACCOUNTS if _is_active(c)]
    _GR = '\x1b[92m'
    _W = '\x1b[97m'
    _R = '\x1b[0m'

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    scrapers = []

    async def run_all():
        from panel import get_scraper_class

        await application.initialize()
        await application.start()
        await application.updater.start_polling()

        log_start(f"BOT STARTED  —  {len(active_cfgs)} AKUN AKTIF")
        for cfg in active_cfgs:
            print(f"  {_GR}✓{_R}  {_W}{cfg['panel']} [{cfg['account']}]{_R}  ({cfg['type']})")
        print()

        tasks = []
        for cfg in active_cfgs:
            panel_key = cfg.get("panel_key", "")
            if panel_key and not config_writer.is_panel_enabled(panel_key):
                continue
            ScraperClass = get_scraper_class(cfg["type"])
            scraper = ScraperClass(cfg, application)
            scrapers.append(scraper)
            _scraper_registry.append(scraper)
            tasks.append(asyncio.create_task(scraper.run()))

        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            print("ℹ️ gather cancelled")
        except Exception:
            import traceback
            print("\n===== CRITICAL TASK ERROR =====")
            traceback.print_exc()
            print("===== END CRITICAL TASK ERROR =====")
            raise
        finally:
            for s in scrapers:
                try:
                    s.stop()
                except Exception:
                    pass

    try:
        loop.run_until_complete(run_all())
        loop.run_forever()
    except KeyboardInterrupt:
        print("\n\x1b[93m⛔ Bot dihentikan.\x1b[0m")
    finally:
        loop.run_until_complete(application.stop())
        loop.close()


if __name__ == "__main__":
    main()