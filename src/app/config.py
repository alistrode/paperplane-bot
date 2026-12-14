"""全局配置：从 .env / 环境变量读取。"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
        case_sensitive=False,
    )

    bot_token: str = ""
    admin_ids: str = ""
    support_chat_id: str = ""
    log_chat_id: str = ""
    db_path: str = "data/bot.db"
    timezone: str = "Asia/Shanghai"
    currency: str = "CNY"
    payment_webhook_port: int = 8081
    payment_webhook_host: str = "127.0.0.1"
    payment_webhook_secret: str = ""
    broadcast_delay: float = Field(default=0.06, ge=0)

    @staticmethod
    def _ids(raw: str) -> tuple[int, ...]:
        out: list[int] = []
        for chunk in raw.replace(";", ",").split(","):
            chunk = chunk.strip()
            if chunk.lstrip("-").isdigit():
                out.append(int(chunk))
        return tuple(dict.fromkeys(out))

    @property
    def admins(self) -> tuple[int, ...]:
        return self._ids(self.admin_ids)

    @property
    def support_chat(self) -> int | None:
        ids = self._ids(self.support_chat_id)
        if ids:
            return ids[0]
        return self.admins[0] if self.admins else None

    @property
    def log_chat(self) -> int | None:
        ids = self._ids(self.log_chat_id)
        return ids[0] if ids else None

    @property
    def db_file(self) -> Path:
        path = Path(self.db_path)
        return path if path.is_absolute() else BASE_DIR / path

    def is_admin(self, user_id: int | None) -> bool:
        return bool(user_id) and user_id in self.admins

    @property
    def ready(self) -> bool:
        return bool(self.bot_token and self.admins)


settings = Settings()
