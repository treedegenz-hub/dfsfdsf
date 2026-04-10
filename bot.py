import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from config import BOT_TOKEN
from handlers import router
from services import close_session
import texts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)


async def set_bot_commands(bot: Bot):
    """Set bot menu commands."""
    commands = [
        BotCommand(command="start", description=texts.MENU_COMMAND_DESCRIPTION),
    ]
    await bot.set_my_commands(commands)


async def main():
    # Initialize bot with default properties
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Initialize dispatcher with memory storage for FSM
    dp = Dispatcher(storage=MemoryStorage())

    # Register routers
    dp.include_router(router)

    # Register shutdown handler to close HTTP session
    dp.shutdown.register(close_session)

    # Set bot menu commands
    await set_bot_commands(bot)

    # Start polling
    logging.info("Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
