import shutil
import sqlite3
from pathlib import Path
from .config import get_settings


def main() -> None:
    settings = get_settings()
    temp_dir = Path(settings.temp_dir)
    model_dir = Path(settings.whisper_model_dir)
    ready_file = Path("/app/data/app.ready")
    temp_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    if not ready_file.exists():
        raise RuntimeError("application is not ready yet")
    for binary in ("ffmpeg", "ffprobe"):
        if shutil.which(binary) is None:
            raise RuntimeError(f"{binary} not found")
    probe_file = temp_dir / ".healthcheck"
    probe_file.write_text("ok", encoding="utf-8")
    probe_file.unlink(missing_ok=True)
    model_probe = model_dir / ".healthcheck"
    model_probe.write_text("ok", encoding="utf-8")
    model_probe.unlink(missing_ok=True)
    db_probe = temp_dir / "healthcheck.db"
    with sqlite3.connect(db_probe) as conn:
        conn.execute("create table if not exists healthcheck (id integer primary key)")
    db_probe.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
