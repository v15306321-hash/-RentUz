import os
import sys
from pathlib import Path

os.environ.setdefault("BOT_TOKEN", "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
os.environ.setdefault("DATABASE_URL", "postgresql://user:pass@localhost/test")
os.environ.setdefault("OWNER_CHAT_ID", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _detach_routers():
    """Роутер aiogram можно подключить только к одному Dispatcher. После каждого теста
    отцепляем роутеры, чтобы следующий тест мог снова вызвать bot.create_dispatcher()."""
    yield
    for name, module in list(sys.modules.items()):
        router = getattr(module, "router", None)
        if name.startswith("handlers.") and router is not None:
            router._parent_router = None
