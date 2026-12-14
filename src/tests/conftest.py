import pytest
import pytest_asyncio

from app.db.repo import Repo
from tests.helpers import ADMIN_ID
from tests.fakes import make_bot

_shared: dict = {"dp": None, "errors": []}


def _get_dispatcher():
    from app.bot import create_dispatcher

    if _shared["dp"] is None:
        dp = create_dispatcher()

        @dp.errors()
        async def _capture(event):
            _shared["errors"].append(event.exception)
            return True

        _shared["dp"] = dp
    return _shared["dp"]


@pytest_asyncio.fixture
async def db(tmp_path):
    repo = Repo()
    await repo.connect(str(tmp_path / "test.db"))
    yield repo
    await repo.close()


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def env(tmp_path, monkeypatch):
    from app.config import settings
    from app.db import repo
    from app.services import chats
    from app.services.permissions import forget, forget_bot_rights
    from app.utils.ratelimit import limiter

    monkeypatch.setattr(settings, "admin_ids", str(ADMIN_ID))
    monkeypatch.setattr(settings, "support_chat_id", str(ADMIN_ID))
    monkeypatch.setattr(settings, "payment_webhook_secret", "")

    try:
        await repo.close()
    except Exception:  # noqa: BLE001
        pass
    await repo.connect(str(tmp_path / "flow.db"))
    chats.clear()
    forget()
    forget_bot_rights()
    limiter.reset()

    try:
        dp = _get_dispatcher()
        dp.storage.storage.clear()
        _shared["errors"].clear()
        bot, session = make_bot(admins={ADMIN_ID})
        yield dp, bot, session, _shared["errors"]
    finally:
        await repo.close()
