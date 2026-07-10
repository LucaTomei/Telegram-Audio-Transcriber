import logging
import httpx
from .config import Settings

SYSTEM_PROMPT = """Sei un correttore di trascrizioni audio.

Correggi esclusivamente punteggiatura, maiuscole, paragrafi ed evidenti errori di trascrizione.

Non riassumere.
Non aggiungere informazioni.
Non cambiare il significato.
Non omettere parti.
Mantieni nomi propri, numeri, date, sigle e termini tecnici.
Quando una parola è incerta e non può essere corretta con sicurezza, mantienila oppure racchiudila tra parentesi quadre.
Restituisci soltanto il testo finale corretto."""

logger = logging.getLogger(__name__)


class AIClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _base_url(self) -> str:
        base_url = self.settings.ai_base_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"
        return base_url

    async def correct(self, text: str) -> tuple[str, bool]:
        if not self.settings.ai_enabled or not self.settings.ai_api_key or not text.strip():
            return text, False
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url(),
                timeout=self.settings.ai_timeout_seconds,
                headers={"Authorization": f"Bearer {self.settings.ai_api_key}"},
            ) as client:
                response = await client.post("/chat/completions", json={
                    "model": self.settings.ai_model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": text},
                    ],
                    "temperature": 0,
                })
                response.raise_for_status()
                data = response.json()
                corrected = data["choices"][0]["message"]["content"].strip()
                return corrected or text, bool(corrected)
        except Exception as exc:
            logger.warning("Revisione testo non disponibile: %s", exc.__class__.__name__)
            return text, False

    async def check(self) -> bool:
        if not self.settings.ai_api_key:
            return False
        async with httpx.AsyncClient(
            base_url=self._base_url(),
            timeout=15,
            headers={"Authorization": f"Bearer {self.settings.ai_api_key}"},
        ) as client:
            response = await client.get("/models")
            return response.status_code < 500
