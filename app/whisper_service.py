import asyncio
from pathlib import Path
from faster_whisper import WhisperModel
from .config import Settings


class WhisperService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
            download_root=settings.whisper_model_dir,
        )

    async def transcribe(self, path: Path, language: str) -> tuple[str, str]:
        return await asyncio.to_thread(self._transcribe_sync, path, language)

    def _transcribe_sync(self, path: Path, language: str) -> tuple[str, str]:
        lang = None if language == "auto" else language
        segments, info = self.model.transcribe(
            str(path),
            language=lang,
            beam_size=self.settings.whisper_beam_size,
            vad_filter=self.settings.whisper_vad_filter,
        )
        text = " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
        return text, getattr(info, "language", language)
