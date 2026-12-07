from g703tray.ghub_client import MouseStatus
from g703tray.view import DARK, LIGHT, device_view


def S(**kw):
    base = dict(name="G703", percent=62, charging=False, full=False, hours_left=14.2, dpi=900)
    base.update(kw)
    return MouseStatus(**base)


def test_palettes_match_design():
    assert (DARK.ok, DARK.warn, DARK.low, DARK.chg) == ("#6EE7B7", "#FBBF24", "#FF8A80", "#93C5FD")
    assert (LIGHT.ok, LIGHT.warn, LIGHT.low, LIGHT.chg) == ("#37745C", "#B45309", "#C62828", "#1D4ED8")
    assert DARK.fg == "#FFFFFF" and LIGHT.fg == "#1B1B1B"


def test_normal_levels():
    for p in (100, 62, 40):
        v = device_view(S(percent=p), DARK)
        assert v.color == DARK.ok and v.text_color == DARK.fg and not v.low
    assert device_view(S(percent=62), DARK).status.startswith("Tudo certo")


def test_warn_below_40():
    v = device_view(S(percent=34), DARK)
    assert v.color == DARK.warn and v.text_color == DARK.fg
    assert v.status.startswith("Abaixo de 40%")


def test_low_below_20():
    v = device_view(S(percent=12), DARK)
    assert v.color == DARK.low and v.text_color == DARK.low and v.low
    assert v.status.startswith("Bateria baixa")


def test_charging_wins():
    v = device_view(S(percent=12, charging=True), DARK)
    assert v.color == DARK.chg and v.text_color == DARK.fg and not v.low and v.charging
    assert v.status.startswith("Carregando")


def test_full_is_not_charging_badge():
    v = device_view(S(percent=100, charging=True, full=True), DARK)
    assert not v.charging and v.color == DARK.ok
    assert v.status.startswith("Carregado")


def test_status_extras():
    v = device_view(S(), DARK)
    assert v.status == "Tudo certo · ~14 h · 900 DPI"
    assert v.pct_text == "62%" and v.name == "Mouse" and v.kind == "mouse"


def test_disconnected():
    v = device_view(None, DARK)
    assert not v.connected and v.percent is None and v.pct_text == "–"
    assert v.text_color == DARK.sub and not v.low and not v.charging
    assert v.status == "Não detectado — o G HUB está aberto?"


def test_light_theme_colors():
    assert device_view(S(percent=34), LIGHT).color == "#B45309"
    assert device_view(None, LIGHT).text_color == "#555555"


def test_under_one_hour_shows_minutes():
    assert device_view(S(hours_left=0.4), DARK).status == "Tudo certo · ~24 min · 900 DPI"


def test_tiny_autonomy_is_at_least_one_minute():
    assert "~1 min" in device_view(S(hours_left=0.001), DARK).status


def test_almost_one_hour_rounds_to_hours():
    assert "~1 h" in device_view(S(hours_left=0.999), DARK).status


def test_tooltip_text_connected():
    from g703tray.view import tooltip_text
    v = device_view(S(percent=38, charging=True), DARK)
    assert tooltip_text([v]) == "G703 — 38% · Carregando · ~14 h · 900 DPI"


def test_tooltip_text_disconnected():
    from g703tray.view import tooltip_text
    assert tooltip_text([device_view(None, DARK)]) == "Mouse — não detectado (o G HUB está aberto?)"


def test_lights_state_from_brightness():
    assert device_view(S(brightness=0.6), DARK).lights_on is True
    assert device_view(S(brightness=0.0), DARK).lights_on is False
    assert device_view(S(), DARK).lights_on is None
    assert device_view(None, DARK).lights_on is None


def test_device_views_mouse_always_first():
    from g703tray.view import device_views
    head = S(name="PRO", kind="headset", id="dev3")
    vs = device_views([head], DARK)
    assert [(v.kind, v.connected) for v in vs] == [("mouse", False), ("headset", True)]
    assert vs[1].name == "Headset" and vs[1].model == "PRO"


def test_device_views_without_reading_is_only_mouse():
    from g703tray.view import device_views
    assert [v.kind for v in device_views(None, DARK)] == ["mouse"]


def test_keyboard_label_and_no_dpi():
    v = device_view(S(kind="keyboard", dpi=None), DARK)
    assert v.name == "Teclado" and v.kind == "keyboard" and "DPI" not in v.status


def test_mouse_off_while_ghub_answers():
    from g703tray.view import OFF_STATUS, device_views, tooltip_text
    vs = device_views([], DARK)
    assert vs[0].status == OFF_STATUS and not vs[0].connected
    assert tooltip_text(vs) == "Mouse — desligado ou fora de alcance"
