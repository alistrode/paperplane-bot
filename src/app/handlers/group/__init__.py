from aiogram import F, Router

from app.handlers.group import admin, antispam, info, service

router = Router(name="group")
router.message.filter(F.chat.type.in_({"group", "supergroup"}))
router.callback_query.filter(F.message.chat.type.in_({"group", "supergroup"}))
router.chat_member.filter(F.chat.type.in_({"group", "supergroup"}))
router.my_chat_member.filter(F.chat.type.in_({"group", "supergroup"}))

router.include_router(service.router)
router.include_router(info.router)
router.include_router(admin.router)
router.include_router(antispam.router)
