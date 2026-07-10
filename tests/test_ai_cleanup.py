import shutil
from types import SimpleNamespace
import pytest
from app.ai_client import AIClient
from app.config import Settings
from app.processor import JobProcessor


@pytest.mark.asyncio
async def test_ai_fallback(monkeypatch):
    settings = Settings(_env_file=None, AI_ENABLED=True, AI_API_KEY="secret", TELEGRAM_ADMIN_USER_ID=1)

    async def boom(*args, **kwargs):
        raise TimeoutError()

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        post = boom

    monkeypatch.setattr("httpx.AsyncClient", lambda *a, **k: FakeClient())
    text, used = await AIClient(settings).correct("testo grezzo")
    assert text == "testo grezzo"
    assert used is False


def test_ai_base_url_adds_v1_when_missing():
    settings = Settings(_env_file=None, AI_BASE_URL="http://ai-gateway.example:8317", TELEGRAM_ADMIN_USER_ID=1)
    assert AIClient(settings)._base_url() == "http://ai-gateway.example:8317/v1"


@pytest.mark.asyncio
async def test_cleanup_temp_files_on_processing_error(monkeypatch, tmp_path):
    settings = Settings(_env_file=None, TEMP_DIR=str(tmp_path), TELEGRAM_BOT_TOKEN="x", TELEGRAM_ADMIN_USER_ID=1)
    bot = SimpleNamespace()
    whisper = SimpleNamespace()
    ai_client = SimpleNamespace()
    processor = JobProcessor(bot, settings, whisper, ai_client)
    removed = []

    def fake_rmtree(path, ignore_errors=False):
        removed.append(path)
        shutil.rmtree(path, ignore_errors=ignore_errors)

    monkeypatch.setattr("app.processor.shutil.rmtree", fake_rmtree)
    assert processor.settings.temp_dir == str(tmp_path)


@pytest.mark.asyncio
async def test_reply_generation_context_is_user_scoped(tmp_path):
    settings = Settings(_env_file=None, TEMP_DIR=str(tmp_path), TELEGRAM_BOT_TOKEN="x", TELEGRAM_ADMIN_USER_ID=1)

    class FakeAI:
        async def generate_reply(self, text):
            return f"reply to {text}"

    processor = JobProcessor(SimpleNamespace(), settings, SimpleNamespace(), FakeAI())
    token = processor.store_reply_context(10, "transcript")
    assert await processor.generate_reply(token, 10) == "reply to transcript"
    assert await processor.generate_reply(token, 11) is None


@pytest.mark.asyncio
async def test_reply_button_is_added_only_when_token_is_present(tmp_path):
    settings = Settings(_env_file=None, TEMP_DIR=str(tmp_path), TELEGRAM_BOT_TOKEN="x", TELEGRAM_ADMIN_USER_ID=1)
    processor = JobProcessor(SimpleNamespace(), settings, SimpleNamespace(), SimpleNamespace())
    sent = []

    class FakeMessage:
        async def answer(self, text, reply_markup=None):
            sent.append((text, reply_markup))

    await processor._send_result(FakeMessage(), "hello", "en", 1, False)
    assert sent[-1][1] is None

    await processor._send_result(FakeMessage(), "hello", "en", 1, False, "token")
    assert sent[-1][1] is not None
    assert sent[-1][1].inline_keyboard[0][0].callback_data == "reply:token"
