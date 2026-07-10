from pathlib import Path
import pytest
from app.utils import safe_join, sanitize_filename, split_telegram_text


def test_sanitize_filename_removes_path_traversal():
    assert sanitize_filename("../../secret.env") == "secret.env"
    assert "/" not in sanitize_filename("a/b/c.opus")


def test_safe_join_blocks_traversal(tmp_path):
    target = safe_join(tmp_path, "../../x.opus")
    assert target.parent == tmp_path.resolve()
    assert safe_join(Path("/tmp/base"), "\x00").name == "_"


def test_text_splitting_keeps_telegram_limits():
    chunks = split_telegram_text(("ciao " * 2000).strip(), limit=1000)
    assert len(chunks) > 1
    assert all(len(chunk) <= 1000 for chunk in chunks)
    assert " ".join(chunks).replace("  ", " ") == ("ciao " * 2000).strip()
