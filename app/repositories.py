from datetime import datetime, time, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from .models import UsageLog, User, utcnow


async def ensure_admin(session: AsyncSession, admin_id: int, default_minutes: int, default_files: int) -> None:
    if not admin_id:
        return
    user = await get_user(session, admin_id)
    if user is None:
        session.add(User(
            telegram_user_id=admin_id,
            display_name="Admin",
            is_admin=True,
            is_active=True,
            daily_audio_minutes_limit=default_minutes,
            daily_files_limit=default_files,
        ))
    else:
        user.is_admin = True
        user.is_active = True


async def get_user(session: AsyncSession, telegram_user_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_user_id == telegram_user_id))


async def upsert_seen_user(session: AsyncSession, tg_user, defaults: tuple[int, int]) -> User:
    user = await get_user(session, tg_user.id)
    display = " ".join(p for p in [tg_user.first_name, tg_user.last_name] if p) or tg_user.username or str(tg_user.id)
    if user is None:
        user = User(
            telegram_user_id=tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            last_name=tg_user.last_name,
            display_name=display,
            is_active=False,
            is_admin=False,
            daily_audio_minutes_limit=defaults[0],
            daily_files_limit=defaults[1],
        )
        session.add(user)
    else:
        user.username = tg_user.username
        user.first_name = tg_user.first_name
        user.last_name = tg_user.last_name
        user.display_name = display
        user.last_seen_at = utcnow()
    return user


async def active_admin_count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(User).where(User.is_admin.is_(True), User.is_active.is_(True))) or 0


async def usage_today(session: AsyncSession, telegram_user_id: int) -> tuple[int, float]:
    start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    stmt = select(func.count(), func.coalesce(func.sum(UsageLog.duration_seconds), 0.0)).where(
        UsageLog.telegram_user_id == telegram_user_id,
        UsageLog.status == "success",
        UsageLog.created_at >= start,
    )
    row = (await session.execute(stmt)).one()
    return int(row[0] or 0), float(row[1] or 0.0)


async def add_usage(session: AsyncSession, **kwargs) -> None:
    session.add(UsageLog(**kwargs))
