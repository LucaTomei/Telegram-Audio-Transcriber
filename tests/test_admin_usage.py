import pytest
from app.admin import AdminError, create_or_enable_user, set_active, set_admin
from app.models import UsageLog, User
from app.repositories import ensure_admin, get_user, usage_today


@pytest.mark.asyncio
async def test_admin_created_on_first_start(db_session):
    await ensure_admin(db_session, 123, 120, 30)
    await db_session.commit()
    user = await get_user(db_session, 123)
    assert user.is_admin
    assert user.is_active


@pytest.mark.asyncio
async def test_whitelist_enable_disable(db_session):
    await create_or_enable_user(db_session, 456, "Mario", 10, 2)
    await db_session.commit()
    user = await get_user(db_session, 456)
    assert user.is_active
    await set_active(db_session, 456, False)
    assert not user.is_active


@pytest.mark.asyncio
async def test_last_admin_protected(db_session):
    db_session.add(User(telegram_user_id=1, is_admin=True, is_active=True, display_name="Admin"))
    await db_session.commit()
    with pytest.raises(AdminError):
        await set_active(db_session, 1, False)
    with pytest.raises(AdminError):
        await set_admin(db_session, 1, False)


@pytest.mark.asyncio
async def test_daily_usage_counts_success_only(db_session):
    db_session.add(UsageLog(telegram_user_id=1, status="success", duration_seconds=60, ai_used=False))
    db_session.add(UsageLog(telegram_user_id=1, status="error", duration_seconds=99, ai_used=False))
    await db_session.commit()
    files, seconds = await usage_today(db_session, 1)
    assert files == 1
    assert seconds == 60
