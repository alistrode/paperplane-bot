"""Run the bot using the computer's local API proxy."""
import os
import ssl
import runpy
import socket
import subprocess
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:17898"
os.environ["HTTP_PROXY"] = "http://127.0.0.1:17898"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"

def ensure_local_proxy():
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 17898)) == 0:
            return
    directory = ROOT / "data" / "network"
    with open(directory / "network.log", "ab") as log:
        process = subprocess.Popen(
            [r"D:\Clash Verge\verge-mihomo.exe", "-d", str(directory),
             "-f", str(directory / "config.yaml")],
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS,
        )
    (directory / "network.pid").write_text(str(process.pid))
    for attempt in range(30):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", 17898)) == 0:
                return
        if process.poll() is not None:
            raise RuntimeError("Local API proxy failed to start. Check data/network/network.log.")
        time.sleep(0.2)
    raise RuntimeError("Local API proxy did not become ready.")

ensure_local_proxy()

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
import app.bot as application

class BackgroundSession(AiohttpSession):
    async def create_session(self):
        session = await super().create_session()
        session._trust_env = True
        return session

def create_connected_bot():
    context = ssl.create_default_context()
    session = BackgroundSession()
    session._connector_init["ssl"] = context
    return Bot(application.settings.bot_token, session=session,
               default=DefaultBotProperties(parse_mode=ParseMode.HTML))

application.create_bot = create_connected_bot
runpy.run_path(str(ROOT / "run.py"), run_name="__main__")
