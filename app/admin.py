from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from .models import User
from .repositories import active_admin_count, get_user


class AdminError(Exception):
    pass


async def require_admin(session: AsyncSession, telegram_user_id: int) -> User:
    user = await get_user(session, telegram_user_id)
    if not user or not user.is_active or not user.is_admin:
        raise AdminError("Comando riservato agli amministratori")
    return user


async def set_active(session: AsyncSession, telegram_user_id: int, active: bool) -> None:
    user = await get_user(session, telegram_user_id)
    if not user:
        raise AdminError("Utente non trovato")
    if not active and user.is_admin and await active_admin_count(session) <= 1:
        raise AdminError("Non puoi disabilitare l'ultimo amministratore attivo")
    user.is_active = active


async def set_admin(session: AsyncSession, telegram_user_id: int, admin: bool) -> None:
    user = await get_user(session, telegram_user_id)
    if not user:
        raise AdminError("Utente non trovato")
    if not admin and user.is_admin and user.is_active and await active_admin_count(session) <= 1:
        raise AdminError("Non puoi rimuovere l'ultimo amministratore attivo")
    user.is_admin = admin


async def create_or_enable_user(session: AsyncSession, telegram_user_id: int, name: str, default_minutes: int, default_files: int) -> User:
    user = await get_user(session, telegram_user_id)
    if user is None:
        user = User(
            telegram_user_id=telegram_user_id,
            display_name=name,
            is_active=True,
            daily_audio_minutes_limit=default_minutes,
            daily_files_limit=default_files,
        )
        session.add(user)
    else:
        user.display_name = name or user.display_name
        user.is_active = True
    return user


async def list_users(session: AsyncSession) -> list[User]:
    result = await session.scalars(select(User).order_by(User.telegram_user_id))
    return list(result)


async def set_daily_minutes(session: AsyncSession, telegram_user_id: int, value: int) -> None:
    user = await get_user(session, telegram_user_id)
    if not user:
        raise AdminError("Utente non trovato")
    user.daily_audio_minutes_limit = max(0, value)


async def set_daily_files(session: AsyncSession, telegram_user_id: int, value: int) -> None:
    user = await get_user(session, telegram_user_id)
    if not user:
        raise AdminError("Utente non trovato")
    user.daily_files_limit = max(0, value)
