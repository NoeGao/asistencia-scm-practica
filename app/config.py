import os
from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///attendance.sqlite3"
    entry_time: time = time(8)
    timezone: str = "America/Argentina/Buenos_Aires"
    port: int = 8000

    @classmethod
    def from_env(cls):
        load_dotenv()
        settings = cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///attendance.sqlite3"),
            entry_time=time.fromisoformat(os.getenv("ENTRY_TIME", "08:00")),
            timezone=os.getenv("TIMEZONE", "America/Argentina/Buenos_Aires"),
            port=int(os.getenv("PORT", "8000")),
        )
        ZoneInfo(settings.timezone)
        if settings.entry_time.tzinfo is not None or not 1 <= settings.port <= 65535:
            raise ValueError("Horario o puerto inválido")
        return settings
