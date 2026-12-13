import logging
import secrets

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

import antispam
import config
import storage

logging.basicConfig(level=logging.INFO)

# Edits are checked too: a spammer can turn a clean message into an ad.
ALLOWED_UPDATES = ["message", "edited_message"]


async def on_shutdown() -> None:
    await antispam.close()
    storage.close()


async def drop_webhook(bot: Bot) -> None:
    await bot.delete_webhook()


def make_bot(settings: config.Settings) -> Bot:
    session = None
    if settings.bot_api_url:
        session = AiohttpSession(api=TelegramAPIServer.from_base(settings.bot_api_url))
    return Bot(token=settings.bot_token, session=session)


def run_webhook(bot: Bot, dp: Dispatcher, settings: config.Settings) -> None:
    secret = settings.webhook_secret or secrets.token_urlsafe(32)

    async def on_startup(bot: Bot) -> None:
        await bot.set_webhook(
            settings.webhook_full_url,
            secret_token=secret,
            allowed_updates=ALLOWED_UPDATES,
        )
        logging.info("Webhook set to %s", settings.webhook_full_url)

    dp.startup.register(on_startup)

    app = web.Application()
    SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=secret).register(
        app, path=settings.webhook_path)
    setup_application(app, dp, bot=bot)
    web.run_app(app, host=settings.webhook_host, port=settings.webhook_port)


def main():
    settings = config.load_settings()
    storage.connect(settings.db_path, settings.admin_cache_ttl)
    antispam.configure(settings)

    bot = make_bot(settings)
    dp = Dispatcher(disable_fsm=True)
    antispam.install(dp)
    dp.shutdown.register(on_shutdown)

    if settings.webhook_url:
        run_webhook(bot, dp, settings)
    else:
        # getUpdates is refused while a webhook from an earlier run is still set.
        dp.startup.register(drop_webhook)
        dp.run_polling(bot, allowed_updates=ALLOWED_UPDATES)


if __name__ == '__main__':
    main()
