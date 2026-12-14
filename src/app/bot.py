import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeChat, BotCommandScopeDefault

from app.config import settings
from app.db import repo
from app.handlers import setup_routers
from app.middlewares import register_middlewares
from app.services import captcha, scheduler
from app.web.server import start_webhook_server

logger = logging.getLogger(__name__)


def create_bot() -> Bot:
    return Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    register_middlewares(dp)
    setup_routers(dp)
    return dp


PRIVATE_COMMANDS = [
    BotCommand(command="shop", description="打开商店"),
    BotCommand(command="orders", description="我的订单"),
    BotCommand(command="mykeys", description="我的卡密"),
    BotCommand(command="support", description="联系客服"),
    BotCommand(command="help", description="使用帮助"),
    BotCommand(command="id", description="查看我的 ID"),
]

GROUP_COMMANDS = [
    BotCommand(command="rules", description="查看群规"),
    BotCommand(command="report", description="举报违规消息"),
    BotCommand(command="id", description="查看 ID"),
    BotCommand(command="settings", description="群设置（管理员）"),
    BotCommand(command="help", description="群管理帮助"),
]

ADMIN_COMMANDS = [
    BotCommand(command="admin", description="管理后台"),
    BotCommand(command="stats", description="数据统计"),
    BotCommand(command="orders", description="订单列表"),
    BotCommand(command="products", description="商品管理"),
    BotCommand(command="addproduct", description="新增商品"),
    BotCommand(command="addkeys", description="导入卡密"),
    BotCommand(command="tickets", description="待处理工单"),
    BotCommand(command="broadcast", description="全员群发"),
    BotCommand(command="push", description="定时推送"),
    BotCommand(command="set", description="设置键值"),
]


async def setup_commands(bot: Bot) -> None:
    await bot.set_my_commands(PRIVATE_COMMANDS, scope=BotCommandScopeDefault())
    try:
        await bot.set_my_commands(GROUP_COMMANDS, scope=BotCommandScopeAllGroupChats())
    except Exception:  # noqa: BLE001 - 部分客户端不支持群命令作用域
        pass
    for admin_id in settings.admins:
        try:
            await bot.set_my_commands(PRIVATE_COMMANDS + ADMIN_COMMANDS, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception:  # noqa: BLE001
            continue


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )
    if not settings.bot_token:
        raise SystemExit("缺少 BOT_TOKEN：复制 .env.example 为 .env 并填入 token。")
    if not settings.admins:
        raise SystemExit("缺少 ADMIN_IDS：至少填一个超级管理员数字 ID。")

    await repo.connect(str(settings.db_file))
    bot = create_bot()
    dp = create_dispatcher()

    try:
        me = await bot.me()
    except Exception as exc:  # noqa: BLE001 - token 错误时给可读提示而不是堆栈
        await repo.close()
        raise SystemExit(f"BOT_TOKEN 校验失败：{exc}") from exc

    logger.info("机器人 @%s 启动，管理员 %s 人", me.username, len(settings.admins))

    await setup_commands(bot)
    await captcha.purge_stale()
    scheduler.start(bot)
    runner = await start_webhook_server(bot)

    try:
        await dp.start_polling(
            bot,
            allowed_updates=[
                "message",
                "edited_message",
                "callback_query",
                "chat_member",
                "my_chat_member",
            ],
        )
    finally:
        scheduler.shutdown()
        captcha.cancel_all()
        if runner is not None:
            await runner.cleanup()
        await repo.close()
        logger.info("已停止。")
