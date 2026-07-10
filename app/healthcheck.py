from pathlib import Path
from .config import get_settings


def main() -> None:
    settings = get_settings()
    Path(settings.temp_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.whisper_model_dir).mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    main()
