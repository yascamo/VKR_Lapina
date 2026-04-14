import asyncio
import os
import random
import sys
from pathlib import Path
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

# Ensure project root is on sys.path for 'import app.*' when running from any CWD
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


DATABASE_URL = os.environ.get(
    "MON_DATABASE_URL",
    "postgresql+asyncpg://postgres:1111@localhost:5432/monitoring",
)


async def main():
    engine = create_async_engine(DATABASE_URL, echo=False)
    SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)

    from app.models import User, Stat  # type: ignore
    from app.database import Base  # type: ignore

    # Ensure tables exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.login == "demo"))
        if not user:
            from app.security import hash_password, generate_api_key  # type: ignore

            user = User(
                login="demo",
                password_hash=hash_password("Password123!"),
                api_key=generate_api_key(),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

        # Insert ~1 day of history, one point per minute
        base = datetime.utcnow() - timedelta(days=1)
        rows: list[Stat] = []
        for i in range(24 * 60):
            ts = base + timedelta(minutes=i)
            cpu = max(0.0, min(100.0, random.gauss(40, 10)))
            ram_total = 16 * 1024
            ram_used = int(
                min(ram_total, max(0, random.gauss(7 * 1024, 1024))))
            disk_total = 256 * 1024
            disk_used = int(
                min(disk_total, max(0, random.gauss(120 * 1024, 16 * 1024)))
            )
            rows.append(
                Stat(
                    user_id=user.id,
                    cpu_usage=cpu,
                    ram_used=ram_used,
                    ram_total=ram_total,
                    disk_used=disk_used,
                    disk_total=disk_total,
                    timestamp=ts,
                )
            )
        db.add_all(rows)
        await db.commit()

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
