import subprocess
import sys
from pathlib import Path

from g703tray import app as app_mod
from g703tray.ghub_client import MouseStatus

ST = [MouseStatus(name="G703", percent=38, charging=False, full=False, hours_left=14.0, dpi=900)]


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_poller_stores_status(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: ST)
    calls = []
    p = app_mod.Poller(on_update=lambda: calls.append(1), clock=Clock())
    assert p.current() is None
    p._tick()
    assert p.current() == ST and calls == [1]


def test_poller_fetch_exception_is_disconnected(monkeypatch):
    def boom():
        raise RuntimeError("x")
    monkeypatch.setattr(app_mod, "fetch_statuses", boom)
    p = app_mod.Poller(clock=Clock())
    p._tick()
    assert p.current() is None


def test_poller_stale_reading_is_disconnected(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: ST)
    clock = Clock()
    p = app_mod.Poller(clock=clock)
    p._tick()
    clock.t += app_mod.STALE_SECONDS + 1
    assert p.current() is None


def test_poller_callback_error_does_not_propagate(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: ST)
    def bad():
        raise OSError("PostMessage")
    p = app_mod.Poller(on_update=bad, clock=Clock())
    p._tick()
    assert p.current() == ST


def test_run_py_imports_without_pythonpath(tmp_path):
    run_py = Path(__file__).resolve().parents[1] / "run.py"
    head = run_py.read_text(encoding="utf-8").split("from g703tray")[0]
    code = f"__file__ = {str(run_py)!r}\n{head}\nimport g703tray.app\nprint('OK')"
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=tmp_path)
    assert "OK" in r.stdout, r.stderr


def test_poller_invalidate_drops_reading(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: ST)
    p = app_mod.Poller(clock=Clock())
    p._tick()
    p.invalidate()
    assert p.current() is None


def test_poller_discards_reading_started_before_invalidate(monkeypatch):
    p = app_mod.Poller(clock=Clock())
    def fetch_across_suspend():
        p.invalidate()          # suspensão/retomada acontece no meio da leitura
        return ST
    monkeypatch.setattr(app_mod, "fetch_statuses", fetch_across_suspend)
    p._tick()
    assert p.current() is None


def test_poller_runs_submitted_action_before_reading(monkeypatch):
    order = []
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: order.append("fetch") or ST)
    p = app_mod.Poller(clock=Clock())
    seq = p.submit(lambda: order.append("action"))
    assert not p.applied(seq)
    p._tick()
    assert order == ["action", "fetch"] and p.applied(seq)


def test_poller_action_error_does_not_block_reading(monkeypatch):
    monkeypatch.setattr(app_mod, "fetch_statuses", lambda: ST)
    p = app_mod.Poller(clock=Clock())
    def boom():
        raise OSError("ws")
    seq = p.submit(boom)
    p._tick()
    assert p.applied(seq) and p.current() == ST
