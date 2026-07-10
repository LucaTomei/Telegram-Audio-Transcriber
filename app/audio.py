import asyncio
import json
from dataclasses import dataclass
from pathlib import Path


class AudioError(Exception):
    pass


@dataclass(frozen=True)
class AudioInfo:
    codec: str | None
    duration_seconds: float
    audio_streams: int
    container: str | None
    sample_rate: int | None
    channels: int | None


async def _run_process(args: list[str], timeout: int) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        proc.kill()
        await proc.communicate()
        raise AudioError("Timeout elaborazione audio") from exc
    return proc.returncode, stdout.decode("utf-8", "replace"), stderr.decode("utf-8", "replace")


async def probe_audio(path: Path, timeout: int) -> AudioInfo:
    code, stdout, stderr = await _run_process([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ], timeout)
    if code != 0:
        raise AudioError("File audio non leggibile")
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise AudioError("Risposta ffprobe non valida") from exc
    streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    if not streams:
        raise AudioError("Il file non contiene tracce audio")
    first = streams[0]
    duration = first.get("duration") or data.get("format", {}).get("duration") or 0
    try:
        duration_seconds = float(duration)
    except (TypeError, ValueError):
        duration_seconds = 0.0
    return AudioInfo(
        codec=first.get("codec_name"),
        duration_seconds=duration_seconds,
        audio_streams=len(streams),
        container=data.get("format", {}).get("format_name"),
        sample_rate=int(first["sample_rate"]) if first.get("sample_rate") else None,
        channels=int(first["channels"]) if first.get("channels") else None,
    )


async def convert_to_wav(input_path: Path, output_path: Path, timeout: int) -> None:
    code, _stdout, _stderr = await _run_process([
        "ffmpeg", "-y", "-i", str(input_path), "-vn",
        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(output_path),
    ], timeout)
    if code != 0 or not output_path.exists() or output_path.stat().st_size == 0:
        raise AudioError("Conversione audio non riuscita")
