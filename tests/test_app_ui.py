"""Lógica do WidgetApp com janelas e Win32 falsos."""
import pytest

from g703tray import app as app_mod
from g703tray import win32ui as ui
from g703tray.win32ui import TaskbarGeometry

TEST_KEY = r"Software\G703BatteryAppTest"
G = TaskbarGeometry(bar=(0, 1002, 1920, 1080), tray_left=1580, monitor=(0, 0, 1920, 1080), dpi=96)


class FakeWin:
    def __init__(self, hwnd):
        self.hwnd, self.visible, self.shown, self.hides = hwnd, False, 0, 0

    def show(self, img, x, y):
        self.visible, self.shown = True, self.shown + 1

    def hide(self):
        self.visible, self.hides = False, self.hides + 1

    def raise_topmost(self):
        pass

    def post(self, msg):
        pass

    def leave_done(self):
        pass

    def origin(self):
        return (0, 0)


class FakeTooltip:
    def __init__(self):
        self.text, self.active, self.raised = None, True, 0

    def set_text(self, text):
        self.text = text

    def set_active(self, on):
        self.active = on

    def raise_topmost(self):
        self.raised += 1


@pytest.fixture
def env(monkeypatch):
    state = {"geom": G, "hidden": False, "fullscreen": False, "fg": 1}
    monkeypatch.setattr(ui, "taskbar_geometry", lambda: state["geom"])
    monkeypatch.setattr(ui, "taskbar_hidden", lambda g: state["hidden"])
    monkeypatch.setattr(ui, "foreground_is_fullscreen", lambda g, own: state["fullscreen"])
    monkeypatch.setattr(ui, "light_theme", lambda: False)
    monkeypatch.setattr(ui, "foreground_window", lambda: state["fg"])
    a = app_mod.WidgetApp(bar=FakeWin(1), flyout=FakeWin(2), settings_key=TEST_KEY,
                          tooltip=FakeTooltip())
    yield a, state
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
    except FileNotFoundError:
        pass


def test_refresh_shows_bar(env):
    a, _ = env
    a.refresh()
    assert a.bar.visible


def test_render_error_hides_bar_and_flyout(env, monkeypatch):
    a, _ = env
    a.refresh()
    a.open_flyout()
    assert a.flyout.visible
    def boom(*args, **kw):
        raise OSError("UpdateLayeredWindow")
    monkeypatch.setattr(app_mod, "render_bar", boom)
    a.refresh(force=True)
    assert not a.bar.visible and not a.flyout.visible and not a.flyout_open


def test_hidden_taskbar_hides_bar(env):
    a, state = env
    a.refresh()
    state["hidden"] = True
    a.refresh()
    assert not a.bar.visible


def test_autohide_collapse_keeps_open_flyout(env):
    # Ocultar automático: ao ir com o mouse até o painel a barra recolhe; o painel tem
    # que continuar aberto (fecha ao perder o foco, como sempre).
    a, state = env
    a.refresh()
    a.open_flyout()
    state["fg"] = a.flyout.hwnd
    state["hidden"] = True
    a.refresh(); a.refresh(); a.refresh()
    assert a.flyout_open and a.flyout.visible and not a.bar.visible
    state["fg"] = 999                      # clicou em outro app
    a.refresh(); a.refresh()
    assert not a.flyout_open


def test_missing_taskbar_closes_flyout(env):
    a, state = env
    a.refresh()
    a.open_flyout()
    state["geom"] = None
    a.refresh()
    assert not a.flyout_open


def test_hide_resets_hover(env):
    a, state = env
    a.refresh()
    a.hover = True
    state["fullscreen"] = True
    a.refresh()
    assert not a.hover


def test_flyout_closes_when_focus_elsewhere(env):
    a, state = env
    a.refresh()
    a.open_flyout()
    state["fg"] = 999           # outra janela em primeiro plano (flyout nunca ativou)
    a.refresh()                 # 1º tick: tolera
    assert a.flyout_open
    a.refresh()                 # 2º tick: fecha
    assert not a.flyout_open


def test_flyout_stays_while_focused(env):
    a, state = env
    a.refresh()
    a.open_flyout()
    state["fg"] = 2
    a.refresh(); a.refresh(); a.refresh()
    assert a.flyout_open


def test_flyout_hit_uses_click_point(env):
    a, _ = env
    a.refresh()
    a.open_flyout()
    x0, y0, x1, y1 = a._flyout_regions["pct"]
    before = a.settings.show_pct
    lparam = ((y0 + 5) << 16) | (x0 + 5)
    a._flyout_event(ui.WM_LBUTTONUP, 0, lparam)
    assert a.settings.show_pct != before


def test_maximized_window_is_not_fullscreen():
    mon = (0, 0, 1920, 1080)
    over = (-8, -8, 1928, 1088)
    assert not ui.is_fullscreen(over, ui.WS_MAXIMIZE | ui.WS_CAPTION, mon)
    assert not ui.is_fullscreen(over, ui.WS_CAPTION, mon)
    assert ui.is_fullscreen((0, 0, 1920, 1080), 0x80000000, mon)  # WS_POPUP borderless
    assert not ui.is_fullscreen((0, 0, 1280, 720), 0x80000000, mon)


def test_handle_restypes_are_pointer_sized():
    import ctypes
    assert ui.kernel32.GetModuleHandleW.restype is not ctypes.c_int
    assert ui.user32.LoadCursorW.restype is not ctypes.c_int


LOW = app_mod.MouseStatus(name="G703", percent=12, charging=False, full=False,
                          hours_left=None, dpi=None)


def test_low_battery_sends_one_toast(env, monkeypatch):
    a, _ = env
    sent = []
    a.notify = lambda title, body: sent.append((title, body))
    monkeypatch.setattr(a.poller, "current", lambda: [LOW])
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert len(sent) == 1 and "12%" in sent[0][1]


def test_low_battery_toast_respects_setting(env, monkeypatch):
    a, _ = env
    sent = []
    a.notify = lambda title, body: sent.append((title, body))
    a._update_settings(alert=False)
    monkeypatch.setattr(a.poller, "current", lambda: [LOW])
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert sent == []


def test_resume_from_suspend_invalidates_reading(env):
    a, _ = env
    called = []
    a.poller.invalidate = lambda: called.append(1)
    a._bar_event(ui.WM_POWERBROADCAST, ui.PBT_APMRESUMEAUTOMATIC, 0)
    a._bar_event(ui.WM_POWERBROADCAST, ui.PBT_APMSUSPEND, 0)
    assert called == [1, 1]


def test_tooltip_follows_status(env, monkeypatch):
    a, _ = env
    a.refresh()
    assert "não detectado" in a.tooltip.text
    monkeypatch.setattr(a.poller, "current", lambda: [LOW])
    a.refresh()
    assert a.tooltip.text.startswith("G703 — 12%")


def test_tooltip_off_while_flyout_open(env):
    a, _ = env
    a.refresh()
    a.open_flyout()
    assert not a.tooltip.active
    a.close_flyout()
    assert a.tooltip.active


def test_tooltip_kept_above_bar(env):
    a, _ = env
    a.refresh()
    assert a.tooltip.raised >= 1


def test_native_tooltip_registers_tool():
    win = ui.LayeredWindow("G703TooltipTest", lambda m, w, l: None, activatable=False)
    tip = ui.Tooltip(win.hwnd)
    TTM_GETTOOLCOUNT = ui.WM_USER + 13
    assert ui.user32.SendMessageW(tip.hwnd, TTM_GETTOOLCOUNT, 0, 0) == 1
    tip.set_text("G703 — 38%")
    tip.set_active(False)
    tip.set_active(True)
    ui.user32.DestroyWindow(tip.hwnd)
    ui.user32.DestroyWindow(win.hwnd)


LIT = app_mod.MouseStatus(name="G703", percent=60, charging=False, full=False,
                          hours_left=None, dpi=None, brightness=0.6)
DARKENED = app_mod.MouseStatus(name="G703", percent=60, charging=False, full=False,
                               hours_left=None, dpi=None, brightness=0.0)


def _click(a, key):
    x0, y0, x1, y1 = a._flyout_regions[key]
    a._flyout_event(ui.WM_LBUTTONUP, 0, ((y0 + 5) << 16) | (x0 + 5))


def _capture_actions(a, monkeypatch):
    actions = []
    monkeypatch.setattr(a.poller, "submit", lambda fn: actions.append(fn) or len(actions))
    monkeypatch.setattr(a.poller, "applied", lambda seq: False)
    return actions


def test_lights_off_saves_brightness_and_sends_zero(env, monkeypatch):
    a, _ = env
    monkeypatch.setattr(a.poller, "current", lambda: [LIT])
    actions = _capture_actions(a, monkeypatch)
    sent = []
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: sent.append(v) or True)
    a.refresh(); a.open_flyout()
    _click(a, "lights")
    assert a.settings.lights_restore == 600
    assert a.lights_shown() is False            # interruptor muda na hora
    actions[0]()
    assert sent == [0.0]


def test_lights_on_restores_saved_brightness(env, monkeypatch):
    a, _ = env
    a._update_settings(lights_restore=750)
    monkeypatch.setattr(a.poller, "current", lambda: [DARKENED])
    actions = _capture_actions(a, monkeypatch)
    sent = []
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: sent.append(v) or True)
    a.refresh(); a.open_flyout()
    _click(a, "lights")
    assert a.lights_shown() is True
    actions[0]()
    assert sent == [0.75]


def test_lights_override_ends_when_reading_arrives(env, monkeypatch):
    a, _ = env
    monkeypatch.setattr(a.poller, "current", lambda: [LIT])
    _capture_actions(a, monkeypatch)
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: True)
    a.refresh(); a.open_flyout()
    _click(a, "lights")
    assert a.lights_shown() is False
    monkeypatch.setattr(a.poller, "applied", lambda seq: True)
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert a.lights_shown() is True             # G HUB não aplicou: mostra o estado real


def test_no_lights_row_without_reading(env):
    a, _ = env
    a.refresh(); a.open_flyout()
    assert "lights" not in a._flyout_regions


def _status(**kw):
    base = dict(name="G703", percent=60, charging=False, full=False, hours_left=None, dpi=None)
    base.update(kw)
    return app_mod.MouseStatus(**base)


def test_alerts_are_per_device(env, monkeypatch):
    a, _ = env
    sent = []
    a.notify = lambda title, body: sent.append(title)
    mouse = _status(percent=12, id="m")
    head = _status(name="PRO", percent=10, kind="headset", id="h")
    monkeypatch.setattr(a.poller, "current", lambda: [mouse, head])
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert sent == ["Bateria do mouse baixa", "Bateria do headset baixa"]


def test_full_charge_toast_and_setting(env, monkeypatch):
    a, _ = env
    sent = []
    a.notify = lambda title, body: sent.append(title)
    reading = [[_status(percent=95, charging=True, id="m")]]
    monkeypatch.setattr(a.poller, "current", lambda: reading[0])
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    reading[0] = [_status(percent=100, charging=True, full=True, id="m")]
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert sent == ["Mouse carregado"]

    a.refresh(); a.open_flyout()
    _click(a, "full")
    assert a.settings.full_alert is False
    reading[0] = [_status(percent=95, charging=True, id="m")]
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    reading[0] = [_status(percent=100, charging=True, full=True, id="m")]
    a._bar_event(app_mod.WM_STATUS, 0, 0)
    assert sent == ["Mouse carregado"]


def test_lights_follow_mouse_not_other_devices(env, monkeypatch):
    a, _ = env
    head = _status(name="PRO", kind="headset", id="h", brightness=0.5)
    monkeypatch.setattr(a.poller, "current", lambda: [head])
    assert a.lights_shown() is None
    a.refresh()
    assert "Headset" not in a.tooltip.text and "PRO" in a.tooltip.text


# ---- correções da revisão

def test_borderless_fullscreen_with_ws_border_counts():
    mon = (0, 0, 1920, 1080)
    WS_POPUP, WS_BORDER = 0x80000000, 0x00800000
    assert ui.is_fullscreen((0, 0, 1920, 1080), WS_POPUP | WS_BORDER, mon)
    # Brave/Chrome maximizado que entra em tela cheia (F11 ou vídeo do YouTube): mantém
    # WS_MAXIMIZE, sem barra de título (estilo real medido: 0x170b0000).
    assert ui.is_fullscreen((0, 0, 1920, 1080), 0x170B0000, mon)
    # a mesma janela só maximizada, com barra de título (medido: 0x17cf0000), não conta,
    # nem quando transborda o monitor com a barra em ocultar automático
    assert not ui.is_fullscreen((-8, -8, 1928, 1088), 0x17CF0000, mon)


def test_d3d_exclusive_fullscreen_counts(monkeypatch):
    monkeypatch.setattr(ui, "user_notification_state", lambda: ui.QUNS_RUNNING_D3D_FULL_SCREEN)
    g = ui.TaskbarGeometry(bar=(0, 1002, 1920, 1080), tray_left=1580,
                           monitor=(0, 0, 1920, 1080), dpi=96)
    assert ui.foreground_is_fullscreen(g, set())


def test_lights_hidden_without_mouse_reading_even_with_override(env, monkeypatch):
    a, _ = env
    monkeypatch.setattr(a.poller, "current", lambda: [LIT])
    _capture_actions(a, monkeypatch)
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: True)
    a.toggle_lights()
    assert a.lights_shown() is False
    monkeypatch.setattr(a.poller, "current", lambda: None)   # suspendeu: leitura descartada
    assert a.lights_shown() is None


def test_resume_clears_lights_override(env, monkeypatch):
    a, _ = env
    monkeypatch.setattr(a.poller, "current", lambda: [LIT])
    _capture_actions(a, monkeypatch)
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: True)
    a.toggle_lights()
    a.poller.invalidate = lambda: None
    a._bar_event(ui.WM_POWERBROADCAST, ui.PBT_APMRESUMEAUTOMATIC, 0)
    assert a._lights_override is None


def test_dim_brightness_is_saved_not_lost(env, monkeypatch):
    a, _ = env
    dim = _status(brightness=0.0004)
    monkeypatch.setattr(a.poller, "current", lambda: [dim])
    _capture_actions(a, monkeypatch)
    monkeypatch.setattr(app_mod, "set_brightness", lambda v: True)
    a.toggle_lights()
    assert a.settings.lights_restore == 1


def test_context_menu_survives_registry_error(env, monkeypatch):
    a, _ = env
    def denied(*args, **kw):
        raise PermissionError("acesso negado")
    monkeypatch.setattr(app_mod, "is_enabled", denied)
    monkeypatch.setattr(app_mod, "set_enabled", denied)
    monkeypatch.setattr(ui, "popup_menu", lambda hwnd, items: app_mod.CMD_AUTOSTART)
    sent = []
    a.notify = lambda title, body: sent.append(title)
    a._context_menu()                     # não levanta
    assert sent                           # e avisa que não conseguiu


def test_context_menu_owner_is_activatable_window(env, monkeypatch):
    a, _ = env
    owners = []
    monkeypatch.setattr(ui, "popup_menu", lambda hwnd, items: owners.append(hwnd) or 0)
    monkeypatch.setattr(app_mod, "is_enabled", lambda: False)
    a._context_menu()
    assert owners == [a.flyout.hwnd]


def test_context_menu_gives_focus_back(env, monkeypatch):
    a, state = env
    state["fg"] = 4242                     # app em que o usuário estava digitando
    focused = []
    monkeypatch.setattr(ui, "set_foreground", lambda hwnd: focused.append(hwnd))
    def menu(hwnd, items):                 # o menu põe o painel (invisível) em primeiro plano
        state["fg"] = hwnd                 # e fecha com Esc
        return 0
    monkeypatch.setattr(ui, "popup_menu", menu)
    monkeypatch.setattr(app_mod, "is_enabled", lambda: False)
    a._context_menu()
    assert focused == [4242]


def test_context_menu_closed_by_clicking_other_app_keeps_that_focus(env, monkeypatch):
    a, state = env
    state["fg"] = 4242
    focused = []
    monkeypatch.setattr(ui, "set_foreground", lambda hwnd: focused.append(hwnd))
    def menu(hwnd, items):
        state["fg"] = 7777                 # fechou o menu clicando em outro app
        return 0
    monkeypatch.setattr(ui, "popup_menu", menu)
    monkeypatch.setattr(app_mod, "is_enabled", lambda: False)
    a._context_menu()
    assert focused == []


def test_context_menu_keeps_focus_when_flyout_open(env, monkeypatch):
    a, state = env
    a.refresh(); a.open_flyout()
    state["fg"] = a.flyout.hwnd
    focused = []
    monkeypatch.setattr(ui, "set_foreground", lambda hwnd: focused.append(hwnd))
    monkeypatch.setattr(ui, "popup_menu", lambda hwnd, items: 0)
    monkeypatch.setattr(app_mod, "is_enabled", lambda: False)
    a._context_menu()
    assert focused == []
