import logging

from aiogram import Bot, Dispatcher

import antispam
import config
import storage

logging.basicConfig(level=logging.INFO)

# Edits are checked too: a spammer can turn a clean message into an ad.
ALLOWED_UPDATES = ["message", "edited_message"]


async def on_shutdown() -> None:
    await antispam.close()
    storage.close()


def main():
    settings = config.load_settings()
    storage.connect(settings.db_path, settings.admin_cache_ttl)
    antispam.configure(settings)

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(disable_fsm=True)
    antispam.install(dp)
    dp.shutdown.register(on_shutdown)
    dp.run_polling(bot, allowed_updates=ALLOWED_UPDATES)


if __name__ == '__main__':
    main()
