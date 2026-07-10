import asyncio
from .ai_client import AIClient
from .config import get_settings


async def main() -> None:
    ok = await AIClient(get_settings()).check()
    print("Endpoint AI raggiungibile" if ok else "Endpoint AI non verificato")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
