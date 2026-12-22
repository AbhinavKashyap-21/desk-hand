import os

from deskhand.config import load_env


def test_env_file(tmp_path, monkeypatch):
    for name in ("DH_A", "DH_B", "DH_C", "DH_D"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    monkeypatch.setenv("DH_B", "already set")
    path = tmp_path / ".env"
    # As Notepad may save it: a byte order mark, spaces and quotes.
    path.write_text('DH_A = "one=1" \nDH_B=two\n# DH_C=three\nDH_D=\n', encoding="utf-8-sig")
    load_env(path)
    assert (os.environ["DH_A"], os.environ["DH_B"]) == ("one=1", "already set")
    assert "DH_C" not in os.environ and "DH_D" not in os.environ
