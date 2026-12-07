from g703tray.ghub_client import MouseStatus, build_status, fetch_status, pick_device

DEV = {"id": "dev00000001", "extendedDisplayName": "G703 LIGHTSPEED Wireless Gaming Mouse",
       "state": "ACTIVE", "capabilities": {"hasBatteryStatus": True}}
G403 = {"id": "dev00000000", "extendedDisplayName": "G403 HERO Gaming Mouse",
        "capabilities": {"hasBatteryStatus": False}}
BAT = {"result": {"code": "SUCCESS"}, "payload": {"percentage": 38, "charging": True,
       "fullyCharged": False, "mileage": 14.2068691}}
DPI = {"result": {"code": "SUCCESS"}, "payload": {"dpi": 900, "dpiIndex": 2}}


def test_pick_device_prefers_g703():
    assert pick_device([G403, DEV])["id"] == "dev00000001"


def test_pick_device_none():
    assert pick_device([G403]) is None


def test_pick_device_falls_back_to_battery_device():
    other = {"id": "dev9", "displayName": "G502 X", "state": "ACTIVE", "capabilities": {"hasBatteryStatus": True}}
    assert pick_device([G403, other])["id"] == "dev9"


def test_build_status_full():
    s = build_status(DEV, BAT, DPI)
    assert isinstance(s, MouseStatus)
    assert (s.percent, s.charging, s.full, s.dpi) == (38, True, False, 900)
    assert round(s.hours_left, 1) == 14.2
    assert s.name == "G703"


def test_build_status_battery_error_is_disconnected():
    assert build_status(DEV, {"result": {"code": "NO_SUCH_PATH"}, "payload": None}, DPI) is None


def test_build_status_garbage_battery_is_disconnected():
    assert build_status(DEV, {"result": {"code": "SUCCESS"}, "payload": {}}, DPI) is None


def test_build_status_without_dpi_keeps_battery():
    s = build_status(DEV, BAT, None)
    assert s.percent == 38 and s.dpi is None


def test_build_status_dpi_error_keeps_battery():
    s = build_status(DEV, BAT, {"result": {"code": "NO_SUCH_PATH"}, "payload": None})
    assert s.percent == 38 and s.dpi is None


def test_fetch_status_refused_is_none():
    assert fetch_status("ws://localhost:1", timeout=0.5) is None


def test_pick_device_absent_g703_is_none():
    assert pick_device([G403, {**DEV, "state": "ABSENT"}]) is None


def test_pick_device_fallback_ignores_absent():
    other = {"id": "dev9", "displayName": "G502 X", "state": "ABSENT",
             "capabilities": {"hasBatteryStatus": True}}
    assert pick_device([G403, other]) is None


class _FakeWs:
    def close(self):
        pass


def test_fetch_status_dpi_timeout_keeps_battery(monkeypatch):
    import websocket
    from g703tray import ghub_client as g

    def fake_request(ws, path, deadline):
        if path == "/devices/list":
            return {"result": {"code": "SUCCESS"}, "payload": {"deviceInfos": [DEV]}}
        if path.startswith("/battery/"):
            return BAT
        raise websocket.WebSocketTimeoutException("timed out")

    monkeypatch.setattr(g.websocket, "create_connection", lambda *a, **k: _FakeWs())
    monkeypatch.setattr(g, "_request", fake_request)
    s = g.fetch_statuses()
    assert len(s) == 1 and s[0].percent == 38 and s[0].dpi is None


BRIGHT = {"result": {"code": "SUCCESS"}, "payload": {"value": 0.5}}


def test_build_status_reads_brightness():
    assert build_status(DEV, BAT, DPI, BRIGHT).brightness == 0.5


def test_build_status_brightness_zero_is_omitted_field():
    # o G HUB omite "value" quando o brilho é 0
    zero = {"result": {"code": "SUCCESS"}, "payload": {"@type": "Number"}}
    assert build_status(DEV, BAT, DPI, zero).brightness == 0.0


def test_build_status_without_brightness_is_unknown():
    assert build_status(DEV, BAT, DPI).brightness is None
    assert build_status(DEV, BAT, DPI, {"result": {"code": "NO_SUCH_PATH"}}).brightness is None


class _RecWs(_FakeWs):
    def __init__(self):
        self.sent = []


def test_set_brightness_sends_set_to_device(monkeypatch):
    from g703tray import ghub_client as g
    ws = _RecWs()
    monkeypatch.setattr(g.websocket, "create_connection", lambda *a, **k: ws)
    monkeypatch.setattr(g, "_request", lambda w, path, deadline:
                        {"result": {"code": "SUCCESS"}, "payload": {"deviceInfos": [DEV]}})
    def fake_set(w, path, payload, deadline):
        w.sent.append((path, payload))
        return {"result": {"code": "SUCCESS"}}
    monkeypatch.setattr(g, "_set", fake_set)
    assert g.set_brightness(0.0) is True
    assert ws.sent == [("/lighting/dev00000001/brightness", {"value": 0.0})]


def test_set_brightness_without_ghub_is_false():
    from g703tray import ghub_client as g
    assert g.set_brightness(1.0, "ws://localhost:1", timeout=0.5) is False


def test_ghub_url_uses_ipv4_loopback():
    # "localhost" resolve primeiro para ::1; o G HUB só escuta em 127.0.0.1 e o Windows
    # insiste ~2 s no IPv6 recusado antes de cair para o IPv4 (medido: 2.040 ms x 3 ms).
    from g703tray.ghub_client import GHUB_URL
    assert GHUB_URL == "ws://127.0.0.1:9010"


MOUSE = {**DEV, "deviceType": "MOUSE"}
KEYB = {"id": "dev2", "displayName": "G915 TKL", "deviceType": "KEYBOARD", "state": "ACTIVE",
        "capabilities": {"hasBatteryStatus": True}}
HEAD = {"id": "dev3", "displayName": "PRO X Wireless", "deviceType": "HEADSET",
        "state": "ACTIVE", "capabilities": {"hasBatteryStatus": True}}


def test_battery_devices_mouse_first_then_keyboard_headset():
    from g703tray.ghub_client import battery_devices
    ids = [d["id"] for d in battery_devices([HEAD, G403, KEYB, MOUSE])]
    assert ids == ["dev00000001", "dev2", "dev3"]


def test_battery_devices_skips_absent_and_batteryless():
    from g703tray.ghub_client import battery_devices
    assert battery_devices([G403, {**HEAD, "state": "ABSENT"}]) == []


def test_pick_device_fallback_ignores_headset():
    assert pick_device([HEAD, KEYB]) is None


def _fake_ghub(monkeypatch, infos, battery):
    from g703tray import ghub_client as g
    seen = []

    def fake_request(ws, path, deadline):
        seen.append(path)
        if path == "/devices/list":
            return {"result": {"code": "SUCCESS"}, "payload": {"deviceInfos": infos}}
        if path.startswith("/battery/"):
            return battery(path.split("/")[2])
        if path.startswith("/mouse/"):
            return DPI
        return BRIGHT

    monkeypatch.setattr(g.websocket, "create_connection", lambda *a, **k: _FakeWs())
    monkeypatch.setattr(g, "_request", fake_request)
    return g, seen


def test_fetch_statuses_reads_every_battery_device(monkeypatch):
    g, seen = _fake_ghub(monkeypatch, [HEAD, MOUSE, KEYB], lambda dev: BAT)
    s = g.fetch_statuses()
    assert [(x.kind, x.id) for x in s] == [("mouse", "dev00000001"), ("keyboard", "dev2"),
                                          ("headset", "dev3")]
    assert s[0].dpi == 900 and s[1].dpi is None and s[1].brightness is None
    assert "/mouse/dev2/dpi" not in seen          # DPI e luz só do mouse


def test_fetch_statuses_failing_extra_device_does_not_drop_others(monkeypatch):
    bad = {"result": {"code": "NO_SUCH_PATH"}}
    g, _ = _fake_ghub(monkeypatch, [MOUSE, KEYB, HEAD],
                      lambda dev: bad if dev == "dev2" else BAT)
    assert [x.kind for x in g.fetch_statuses()] == ["mouse", "headset"]


def test_fetch_statuses_unreadable_mouse_is_no_data(monkeypatch):
    # O G HUB lista o mouse, mas a bateria dele não veio: não é "desligado", é sem dado.
    bad = {"result": {"code": "NO_SUCH_PATH"}}
    g, _ = _fake_ghub(monkeypatch, [MOUSE, HEAD],
                      lambda dev: bad if dev == "dev00000001" else BAT)
    assert g.fetch_statuses() is None


def test_fetch_statuses_each_device_has_own_deadline(monkeypatch):
    from g703tray import ghub_client as g
    clock = [0.0]
    monkeypatch.setattr(g.time, "monotonic", lambda: clock[0])
    deadlines = {}

    def fake_request(ws, path, deadline):
        clock[0] += 1.4                       # G HUB lento: cada resposta leva 1,4 s
        if path == "/devices/list":
            return {"result": {"code": "SUCCESS"}, "payload": {"deviceInfos": [MOUSE, KEYB]}}
        deadlines.setdefault(path.split("/")[2], deadline)
        if deadline < clock[0]:
            return None
        return BAT if path.startswith("/battery/") else DPI

    monkeypatch.setattr(g.websocket, "create_connection", lambda *a, **k: _FakeWs())
    monkeypatch.setattr(g, "_request", fake_request)
    s = g.fetch_statuses(timeout=3.0)
    assert [x.kind for x in s] == ["mouse", "keyboard"]


def test_fetch_statuses_unreachable_is_none():
    from g703tray.ghub_client import fetch_statuses
    assert fetch_statuses("ws://localhost:1", timeout=0.5) is None
