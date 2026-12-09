import pytest


@pytest.fixture(autouse=True)
def isolated_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("SYLLABUSGUARD_LEDGER_PATH", str(tmp_path / "ledger.sqlite3"))
