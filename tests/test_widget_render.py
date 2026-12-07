from g703tray.ghub_client import MouseStatus
from g703tray.view import DARK, LIGHT, device_view
from g703tray.widget_render import PAD_X, RING, render_bar, render_flyout


def V(theme=DARK, **kw):
    base = dict(name="G703", percent=62, charging=False, full=False, hours_left=14.2, dpi=900)
    base.update(kw)
    return device_view(MouseStatus(**base), theme)


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def close(a, b, tol=40):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_bar_height_scales():
    for scale, h in ((1.0, 40), (1.25, 50), (1.5, 60)):
        assert render_bar([V()], DARK, scale, True, False).size[1] == h


def test_bar_width_with_and_without_pct():
    with_pct = render_bar([V()], DARK, 1.0, True, False).size[0]
    without = render_bar([V()], DARK, 1.0, False, False).size[0]
    assert without == 2 * PAD_X + RING and with_pct > without


def test_bar_100_fits_at_150():
    img = render_bar([V(percent=100)], DARK, 1.5, True, False)
    # última coluna (padding direito) fica livre de texto
    assert all(img.getpixel((img.size[0] - 2, y))[3] < 10 for y in range(img.size[1]))


def _ring_top(img, scale):
    x = round((PAD_X + RING / 2) * scale)
    y = round((20 - RING / 2 + 1) * scale)  # 1 px dentro da borda superior do anel
    return img.getpixel((x, y))


def _ring_bottom(img, scale):
    x = round((PAD_X + RING / 2) * scale)
    y = round((20 + RING / 2 - 1) * scale) - 1
    return img.getpixel((x, y))


def test_ring_level_color_at_top_and_track_at_bottom():
    img = render_bar([V(percent=34)], DARK, 2.0, True, False)
    top = _ring_top(img, 2.0)
    assert close(top[:3], hexrgb(DARK.warn)) and top[3] > 200
    bottom = _ring_bottom(img, 2.0)
    assert close(bottom[:3], (255, 255, 255)) and 20 < bottom[3] < 90  # trilho branco 20%


def test_full_ring_bottom_is_level_color():
    img = render_bar([V(percent=100)], DARK, 2.0, True, False)
    assert close(_ring_bottom(img, 2.0)[:3], hexrgb(DARK.ok))


def test_light_theme_ring_color():
    img = render_bar([V(LIGHT, percent=62)], LIGHT, 2.0, True, False)
    assert close(_ring_top(img, 2.0)[:3], hexrgb(LIGHT.ok))


def test_highlight_changes_background():
    a = render_bar([V()], DARK, 1.0, True, False)
    b = render_bar([V()], DARK, 1.0, True, True)
    assert a.getpixel((2, 20))[3] < b.getpixel((2, 20))[3]


def test_bar_background_catches_clicks():
    # alfa mínimo > 0 para a janela em camadas receber cliques no botão inteiro
    img = render_bar([V()], DARK, 1.0, True, False)
    assert img.getpixel((2, 20))[3] >= 1


def test_disconnected_and_charging_differ():
    base = render_bar([V()], DARK, 1.0, True, False).tobytes()
    assert render_bar([device_view(None, DARK)], DARK, 1.0, True, False).tobytes() != base
    assert render_bar([V(charging=True)], DARK, 1.0, True, False).tobytes() != base


def test_flyout_size_and_regions():
    img, regions = render_flyout([V()], DARK, 1.0, True, True)
    x0, y0, x1, y1 = regions["panel"]
    assert x1 - x0 == 360
    W, H = img.size
    for key in ("pct", "alert", "settings"):
        a, b, c, d = regions[key]
        assert x0 <= a < c <= x1 and y0 <= b < d <= y1


def test_flyout_alert_only_when_low_and_enabled():
    h = lambda dv, on: render_flyout([dv], DARK, 1.0, True, on)[1]["panel"]
    height = lambda r: r[3] - r[1]
    normal = height(h(V(percent=62), True))
    assert height(h(V(percent=12), True)) > normal
    assert height(h(V(percent=12), False)) == normal
    assert height(h(V(percent=12, charging=True), True)) == normal


def test_flyout_scales():
    _, r1 = render_flyout([V()], DARK, 1.0, True, True)
    _, r2 = render_flyout([V()], DARK, 1.5, True, True)
    assert r2["panel"][2] - r2["panel"][0] == 540


def test_flyout_shadow_does_not_reach_taskbar():
    for scale in (1.0, 1.5):
        img, r = render_flyout([V()], DARK, scale, True, True)
        assert img.size[1] - r["panel"][3] <= round(12 * scale)


def test_flyout_lights_row_only_when_known():
    img_none, reg_none = render_flyout([V()], DARK, 1.0, True, True)
    img_on, reg_on = render_flyout([V()], DARK, 1.0, True, True, lights_on=True)
    assert "lights" not in reg_none and "lights" in reg_on
    assert img_on.size[1] == img_none.size[1] + 44
    # a linha nova fica entre os outros interruptores e o link
    assert reg_on["alert"][3] <= reg_on["lights"][1] < reg_on["settings"][1]


def test_flyout_lights_switch_draws_state():
    on, reg = render_flyout([V()], DARK, 1.0, True, True, lights_on=True)
    off, _ = render_flyout([V()], DARK, 1.0, True, True, lights_on=False)
    x0, y0, x1, y1 = reg["lights"]
    box = (x1 - 40, y0, x1, y1)
    assert on.crop(box).tobytes() != off.crop(box).tobytes()


def test_bar_grows_with_devices_and_draws_each_kind():
    one = render_bar([V()], DARK, 1.0, True, False)
    kinds = [V(), V(kind="keyboard", name="G915"), V(kind="headset", name="PRO"),
             V(kind="other", name="X")]
    many = render_bar(kinds, DARK, 1.0, True, False)
    assert many.size[0] > 3 * one.size[0]


def test_flyout_has_full_alert_switch():
    _, regions = render_flyout([V()], DARK, 1.0, True, True, None, True)
    assert "full" in regions and regions["full"][1] > regions["alert"][1]
