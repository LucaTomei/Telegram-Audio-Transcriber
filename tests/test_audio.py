import json
from pathlib import Path
import pytest
from app.audio import AudioError, convert_to_wav, probe_audio
from app.utils import SUPPORTED_EXTENSIONS, is_supported_extension


@pytest.mark.asyncio
async def test_parse_ffprobe_opus_whatsapp(monkeypatch, tmp_path):
    async def fake_run(args, timeout):
        payload = {
            "streams": [{"codec_type": "audio", "codec_name": "opus", "duration": "12.5", "sample_rate": "48000", "channels": 1}],
            "format": {"format_name": "ogg", "duration": "12.5"},
        }
        return 0, json.dumps(payload), ""

    monkeypatch.setattr("app.audio._run_process", fake_run)
    info = await probe_audio(tmp_path / "PTT-20240101-WA0001.opus", 10)
    assert info.codec == "opus"
    assert info.container == "ogg"
    assert info.audio_streams == 1
    assert info.duration_seconds == 12.5


@pytest.mark.asyncio
async def test_file_without_extension_is_accepted_when_probe_finds_audio(monkeypatch, tmp_path):
    async def fake_run(args, timeout):
        return 0, json.dumps({"streams": [{"codec_type": "audio", "codec_name": "mp3"}], "format": {"duration": "1"}}), ""

    monkeypatch.setattr("app.audio._run_process", fake_run)
    assert is_supported_extension("voice")
    info = await probe_audio(tmp_path / "voice", 10)
    assert info.audio_streams == 1


@pytest.mark.asyncio
async def test_probe_rejects_files_without_audio(monkeypatch, tmp_path):
    async def fake_run(args, timeout):
        return 0, json.dumps({"streams": [{"codec_type": "video"}], "format": {}}), ""

    monkeypatch.setattr("app.audio._run_process", fake_run)
    with pytest.raises(AudioError):
        await probe_audio(tmp_path / "video.mp4", 10)


@pytest.mark.asyncio
async def test_convert_uses_argument_list(monkeypatch, tmp_path):
    seen = {}

    async def fake_run(args, timeout):
        seen["args"] = args
        Path(args[-1]).write_bytes(b"wav")
        return 0, "", ""

    monkeypatch.setattr("app.audio._run_process", fake_run)
    await convert_to_wav(tmp_path / "in.opus", tmp_path / "out.wav", 10)
    assert isinstance(seen["args"], list)
    assert seen["args"][:3] == ["ffmpeg", "-y", "-i"]
    assert "shell=True" not in seen["args"]


def test_supported_extensions():
    for suffix in SUPPORTED_EXTENSIONS:
        assert is_supported_extension(f"file{suffix}")
    assert is_supported_extension("file")
    assert not is_supported_extension("file.exe")
