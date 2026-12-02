import os
import sys
from pathlib import Path

os.environ.setdefault("BOT_TOKEN", "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
os.environ.setdefault("DATABASE_URL", "postgresql://user:pass@localhost/test")
os.environ.setdefault("OWNER_CHAT_ID", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
