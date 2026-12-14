from aiogram import F, Router

from app.handlers.admin import broadcast as admin_broadcast
from app.handlers.admin import orders as admin_orders
from app.handlers.admin import panel as admin_panel
from app.handlers.admin import products as admin_products
from app.handlers.admin import tickets as admin_tickets
from app.handlers.group import router as group_router
from app.handlers.private import orders as private_orders
from app.handlers.private import shop as private_shop
from app.handlers.private import start as private_start
from app.handlers.private import support as private_support
from app.handlers.tickets_router import router as tickets_shared


def setup_routers(dp) -> None:
    private = Router(name="private")
    private.message.filter(F.chat.type == "private")
    private.callback_query.filter(F.message.chat.type == "private")

    for router in (
        private_start.router,
        private_shop.router,
        private_orders.router,
        admin_panel.router,
        admin_products.router,
        admin_orders.router,
        admin_broadcast.router,
        private_support.router,   # 兜底：FAQ / 工单转达 / 菜单提示，必须最后
    ):
        private.include_router(router)

    dp.include_router(private)
    dp.include_router(group_router)
    dp.include_router(tickets_shared)
    dp.include_router(admin_tickets.router)
