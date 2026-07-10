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

REPLY_PROMPT = """Sei un assistente che prepara risposte brevi e naturali a partire da una trascrizione audio.

Scrivi una risposta pronta da copiare e incollare.
Rispondi nella stessa lingua della trascrizione, salvo contesto contrario.
Non citare la trascrizione.
Non aggiungere spiegazioni.
Non inventare informazioni non presenti o non deducibili dal contesto.
Mantieni un tono chiaro, diretto e professionale.
Restituisci soltanto il testo della risposta."""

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

    async def generate_reply(self, transcript: str) -> str | None:
        if not self.settings.ai_enabled or not self.settings.ai_api_key or not transcript.strip():
            return None
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url(),
                timeout=self.settings.ai_timeout_seconds,
                headers={"Authorization": f"Bearer {self.settings.ai_api_key}"},
            ) as client:
                response = await client.post("/chat/completions", json={
                    "model": self.settings.ai_model,
                    "messages": [
                        {"role": "system", "content": REPLY_PROMPT},
                        {"role": "user", "content": transcript},
                    ],
                    "temperature": 0.2,
                })
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"].strip() or None
        except Exception as exc:
            logger.warning("Generazione risposta non disponibile: %s", exc.__class__.__name__)
            return None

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
