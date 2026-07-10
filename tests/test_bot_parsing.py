import pytest
from aiogram.filters import CommandObject
from app.admin import AdminError
from app.bot import _require_id_value, _require_user_id


def _cmd(args):
    return CommandObject(command="x", args=args)


def test_require_user_id_parses_value():
    assert _require_user_id(_cmd("123"), "uso") == 123
    assert _require_user_id(_cmd("  456  "), "uso") == 456


@pytest.mark.parametrize("args", [None, "", "   ", "abc"])
def test_require_user_id_invalid_shows_usage(args):
    with pytest.raises(AdminError) as exc:
        _require_user_id(_cmd(args), "Uso: /disabilita TELEGRAM_USER_ID")
    assert str(exc.value) == "Uso: /disabilita TELEGRAM_USER_ID"


def test_require_id_value_parses_pair():
    assert _require_id_value(_cmd("123 90"), "uso") == (123, 90)


@pytest.mark.parametrize("args", [None, "", "123", "123 abc", "abc 1"])
def test_require_id_value_invalid_shows_usage(args):
    with pytest.raises(AdminError) as exc:
        _require_id_value(_cmd(args), "Uso: /limite_minuti TELEGRAM_USER_ID NUMERO")
    assert str(exc.value) == "Uso: /limite_minuti TELEGRAM_USER_ID NUMERO"
