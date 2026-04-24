"""
main.py — Entry point for SMM Speed Panel Bot.

Startup sequence:
  1. Initialise database + run migrations
  2. Create TeleBot instance
  3. Register all handlers
  4. Start background threads (sync loop, redirect proxy)
  5. Begin polling
"""

import logging
import threading
import time

from telebot import TeleBot

import config
from database import init_db
from redirect import start_redirect_server
from handlers import register
from handlers.admin import sync_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
log = logging.getLogger(__name__)


def main() -> None:
    # 1. Database
    log.info("Initialising database…")
    init_db()

    # 2. Bot instance
    bot = TeleBot(config.BOT_TOKEN, parse_mode=None)

    # 3. Handlers
    register(bot)

    # 4. Background threads
    threading.Thread(target=sync_loop,            daemon=True).start()
    threading.Thread(target=start_redirect_server, daemon=True).start()

    # 5. Polling
    bot.remove_webhook()
    log.info("SMM Speed Panel Bot starting…")
    while True:
        try:
            bot.infinity_polling(
                timeout=60,
                long_polling_timeout=30,
                allowed_updates=["message", "callback_query"],
            )
        except Exception as e:
            log.error("Polling error: %s — restarting in 5s…", e)
            time.sleep(5)


if __name__ == "__main__":
    main()
