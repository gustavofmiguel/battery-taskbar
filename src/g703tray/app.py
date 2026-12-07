"""Widget de bateria na barra de tarefas (design A: anel em volta do ícone)."""
from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from dataclasses import replace

from g703tray import win32ui as ui
from g703tray.autostart import is_enabled, set_enabled, sync_command
from g703tray.ghub_client import DeviceStatus, MouseStatus, fetch_statuses, set_brightness
from g703tray.notify import (FullChargeAlert, LowBatteryAlert, full_message, low_message,
                             show_toast)
from g703tray.settings import DEFAULT_KEY, Settings, clamp_brightness, load, save
from g703tray.view import DARK, LIGHT, device_views, tooltip_text
from g703tray.widget_render import render_bar, render_flyout

POLL_SECONDS = 5
STALE_SECONDS = 20           # sem leitura nova há mais que isso → desconectado
UI_TICK_MS = 500             # posição, tela cheia, tema, topo
FORCE_REDRAW_SECONDS = 30    # reenvia a imagem mesmo sem mudança
MUTEX_NAME = "G703BatteryTray"
ERROR_ALREADY_EXISTS = 183
WM_STATUS = ui.WM_APP + 1
TIMER_ID = 1
CMD_AUTOSTART, CMD_QUIT = 1, 2


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    run_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "run.py"))
    return f'"{pythonw}" "{run_py}"'


class Poller:
    """Consulta o G HUB em segundo plano e guarda a última leitura com horário."""

    def __init__(self, on_update=lambda: None, clock=time.monotonic):
        self._lock = threading.Lock()
        self._status: list[DeviceStatus] | None = None
        self._at = float("-inf")
        self._clock = clock
        self._on_update = on_update
        self._generation = 0
        self._actions: list = []
        self._submitted = 0       # nº de ações já enfileiradas
        self._done = 0            # nº de ações já executadas
        self._read_after = 0      # ações executadas antes da leitura guardada
        self._wake = threading.Event()
        self.stop_event = threading.Event()

    def invalidate(self) -> None:
        """Descarta a leitura atual (ex.: suspensão/retomada) e pede uma nova já.
        Uma leitura em andamento quando isto é chamado também é descartada."""
        with self._lock:
            self._generation += 1
            self._status, self._at = None, float("-inf")
        self._wake.set()

    def submit(self, action) -> int:
        """Enfileira uma ação (ex.: gravar no G HUB) para rodar nesta thread antes da
        próxima leitura, que é pedida já. Devolve o número de sequência da ação."""
        with self._lock:
            self._actions.append(action)
            self._submitted += 1
            seq = self._submitted
        self._wake.set()
        return seq

    def applied(self, seq: int) -> bool:
        """True quando a leitura guardada já foi feita depois da ação `seq`."""
        with self._lock:
            return self._read_after >= seq

    def stop(self) -> None:
        self.stop_event.set()
        self._wake.set()

    def _tick(self) -> None:
        with self._lock:
            actions, self._actions = self._actions, []
        for action in actions:
            try:
                action()
            except Exception:
                pass
        with self._lock:
            self._done += len(actions)
            done = self._done
            generation = self._generation
        try:
            status = fetch_statuses()
        except Exception:
            status = None
        with self._lock:
            if generation != self._generation:
                return
            self._status, self._at = status, self._clock()
            self._read_after = done
        try:
            self._on_update()
        except Exception:
            pass

    def current(self) -> list[DeviceStatus] | None:
        """Última leitura: um status por dispositivo (o mouse primeiro); None = sem dados."""
        with self._lock:
            if self._clock() - self._at > STALE_SECONDS:
                return None
            return self._status

    def run(self) -> None:
        while not self.stop_event.is_set():
            self._wake.clear()          # antes do tick: um pedido feito durante ele não se perde
            self._tick()
            self._wake.wait(POLL_SECONDS)


class _NoTooltip:
    def set_text(self, text): pass
    def set_active(self, on): pass
    def raise_topmost(self): pass


class WidgetApp:
    def __init__(self, bar=None, flyout=None, settings_key: str = DEFAULT_KEY,
                 tooltip=None) -> None:
        self.settings_key = settings_key
        self.settings: Settings = load(settings_key)
        self._unfocused_ticks = 0
        self.hover = False
        self.flyout_open = False
        self._flyout_closed_at = 0.0
        self._bar_key = None
        self._bar_drawn_at = 0.0
        self._flyout_regions: dict = {}
        self.bar = bar or ui.LayeredWindow("G703BatteryBar", self._bar_event, activatable=False)
        self.flyout = flyout or ui.LayeredWindow("G703BatteryFlyout", self._flyout_event,
                                                 activatable=True)
        self.taskbar_created = ui.register_taskbar_created() if bar is None else -1
        self.tooltip = tooltip or (ui.Tooltip(self.bar.hwnd) if bar is None else _NoTooltip())
        self.poller = Poller(on_update=lambda: self.bar.post(WM_STATUS))
        self._lights_override: tuple[bool, int] | None = None   # (estado mostrado, seq)
        self._alerts: dict[str, tuple[LowBatteryAlert, FullChargeAlert]] = {}
        self.notify = show_toast

    # ------------------------------------------------------------ estado
    def _theme(self):
        return LIGHT if ui.light_theme() else DARK

    def mouse_status(self, statuses=None) -> DeviceStatus | None:
        if statuses is None:
            statuses = self.poller.current()
        statuses = statuses or []
        return statuses[0] if statuses and statuses[0].kind == "mouse" else None

    def lights_shown(self, statuses=None) -> bool | None:
        """Estado do interruptor de luz: o pedido em andamento, senão o lido do G HUB.
        Sem leitura do mouse não há interruptor, nem com pedido em andamento.
        `statuses` permite usar a mesma leitura do resto do desenho."""
        status = self.mouse_status(statuses)
        if status is None:
            return None
        if self._lights_override is not None:
            return self._lights_override[0]
        if status.brightness is None:
            return None
        return status.brightness > 0

    def toggle_lights(self) -> None:
        shown = self.lights_shown()
        if shown is None:
            return
        if shown:
            status = self.mouse_status()
            if status is not None and status.brightness:   # guarda o brilho para religar igual
                self._update_settings(
                    lights_restore=clamp_brightness(round(status.brightness * 1000)))
            value = 0.0
        else:
            value = clamp_brightness(self.settings.lights_restore) / 1000
        seq = self.poller.submit(lambda: set_brightness(value))
        self._lights_override = (not shown, seq)
        self.refresh(force=True)

    # ------------------------------------------------------------ barra
    def refresh(self, force: bool = False) -> None:
        try:
            g = ui.taskbar_geometry()
            if g is None or ui.foreground_is_fullscreen(g, {self.bar.hwnd, self.flyout.hwnd}):
                self._hide_all()
                return
            if ui.taskbar_hidden(g):
                # Barra recolhida (ocultar automático): some só o botão. O painel aberto
                # fica, senão recolher a barra ao ir até ele o fecharia antes do clique.
                self._bar_key, self.hover = None, False
                self.bar.hide()
                if self.flyout_open:
                    self.flyout.raise_topmost()
                    self._check_flyout_focus()
                return
            scale = g.dpi / 96
            theme = self._theme()
            statuses = self.poller.current()   # uma leitura só para todo o desenho
            devices = device_views(statuses, theme)
            highlighted = self.hover or self.flyout_open
            key = (g, theme.dark, devices, self.settings, highlighted, self._lights_override)
            now = time.monotonic()
            if force or key != self._bar_key or now - self._bar_drawn_at > FORCE_REDRAW_SECONDS:
                img = render_bar(devices, theme, scale, self.settings.show_pct, highlighted)
                w, h = img.size
                x = round(g.tray_left - 8 * scale - w + self.settings.offset_x * scale)
                y = round((g.bar[1] + g.bar[3]) / 2 - h / 2 + self.settings.offset_y * scale)
                self.bar.show(img, x, y)
                self._bar_key, self._bar_drawn_at = key, now
                if self.flyout_open:
                    self._draw_flyout(g, theme, devices, self.lights_shown(statuses))
            self.tooltip.set_text(tooltip_text(devices))
            self.bar.raise_topmost()
            self.tooltip.raise_topmost()   # a barra sobe a cada ciclo; a dica fica acima dela
            if self.flyout_open:
                self.flyout.raise_topmost()
                self._check_flyout_focus()
        except Exception:
            # Nunca deixar um número antigo na tela: esconde tudo e tenta no próximo ciclo.
            self._hide_all()

    def _hide_all(self) -> None:
        self._bar_key = None
        self.hover = False
        for action in (self.close_flyout, self.bar.hide):
            try:
                action()
            except Exception:
                pass

    def _check_flyout_focus(self) -> None:
        """Fecha o painel se outra janela está em primeiro plano por mais de um ciclo
        (cobre o caso em que o Windows negou o foco ao painel e WA_INACTIVE nunca chega)."""
        if ui.foreground_window() in (self.bar.hwnd, self.flyout.hwnd):
            self._unfocused_ticks = 0
            return
        self._unfocused_ticks += 1
        if self._unfocused_ticks >= 2:
            self.close_flyout()

    def _bar_event(self, msg, wparam, lparam):
        if msg == WM_STATUS:
            if self._lights_override and self.poller.applied(self._lights_override[1]):
                self._lights_override = None   # a leitura já reflete o pedido (ou a falha)
            self._check_alerts()
            self.refresh()
            return 0
        if msg == ui.WM_TIMER:
            self.refresh()
            return 0
        if msg == ui.WM_POWERBROADCAST:
            if wparam in (ui.PBT_APMSUSPEND, ui.PBT_APMRESUMESUSPEND,
                          ui.PBT_APMRESUMEAUTOMATIC):
                # Leitura de antes de dormir não vale mais: mostra "–" até ler de novo.
                self._lights_override = None
                self.poller.invalidate()
                self.refresh()
            return None
        if msg == self.taskbar_created:
            self.refresh(force=True)
            return 0
        if msg == ui.WM_MOUSEMOVE:
            self.bar.track_leave()
            if not self.hover:
                self.hover = True
                self.refresh()
            return 0
        if msg == ui.WM_MOUSELEAVE:
            self.bar.leave_done()
            self.hover = False
            self.refresh()
            return 0
        if msg == ui.WM_LBUTTONUP:
            if self.flyout_open:
                self.close_flyout()
            elif time.monotonic() - self._flyout_closed_at > 0.3:
                self.open_flyout()
            return 0
        if msg == ui.WM_RBUTTONUP:
            self._context_menu()
            return 0
        return None

    def _check_alerts(self) -> None:
        # Um par de alertas por dispositivo. Sem leitura de um dispositivo o estado dele
        # não muda. O estado é sempre atualizado; as opções só decidem se o toast sai.
        for status in self.poller.current() or []:
            key = status.id or status.kind
            low, full = self._alerts.setdefault(key, (LowBatteryAlert(), FullChargeAlert()))
            if low.update(status) and self.settings.alert:
                self.notify(*low_message(status))
            if full.update(status) and self.settings.full_alert:
                self.notify(*full_message(status))

    def _context_menu(self) -> None:
        try:
            autostart = is_enabled()
        except OSError:
            autostart = False
        # Dono = painel: a barra não pode ser ativada (WS_EX_NOACTIVATE) e, sem foco, o
        # menu não fecha ao clicar fora. Com o painel fechado, o foco volta depois para o
        # app em que o usuário estava (senão fica preso no painel invisível).
        previous = ui.foreground_window()
        cmd = ui.popup_menu(self.flyout.hwnd, [
            (CMD_AUTOSTART, "Iniciar com o Windows", autostart),
            None,
            (CMD_QUIT, "Sair", False),
        ])
        # Só se o foco ainda está no painel: se o menu fechou com um clique em outro app,
        # o foco é desse app e não deve ser tirado dele.
        if (not self.flyout_open and previous
                and previous not in (self.bar.hwnd, self.flyout.hwnd)
                and ui.foreground_window() == self.flyout.hwnd):
            ui.set_foreground(previous)
        if cmd == CMD_AUTOSTART:
            try:
                set_enabled(not autostart, _startup_command())
            except OSError:
                self.notify("Não foi possível mudar a inicialização",
                            "O Windows negou acesso ao registro de inicialização.")
        elif cmd == CMD_QUIT:
            self.quit()

    # ------------------------------------------------------------ painel
    def open_flyout(self) -> None:
        self.flyout_open = True
        self.tooltip.set_active(False)   # o painel já mostra tudo
        self._unfocused_ticks = 0
        self.refresh(force=True)

    def close_flyout(self) -> None:
        if self.flyout_open:
            self.flyout_open = False
            self._flyout_closed_at = time.monotonic()
            self.tooltip.set_active(True)
            self.flyout.hide()
            if self._bar_key is not None:
                self.refresh(force=True)

    def _draw_flyout(self, g, theme, devices, lights) -> None:
        scale = g.dpi / 96
        img, regions = render_flyout(devices, theme, scale, self.settings.show_pct,
                                     self.settings.alert, lights,
                                     self.settings.full_alert)
        px0, py0, px1, py1 = regions["panel"]
        x = round(g.monitor[2] - 12 * scale - px1)
        y = round(g.bar[1] - 12 * scale - py1)
        self.flyout.show(img, x, y)
        self._flyout_regions = regions

    def _flyout_hit(self, lparam: int) -> str | None:
        # Coordenadas do próprio clique (cliente, px físicos em Per-Monitor V2).
        x = ctypes.c_short(lparam & 0xFFFF).value
        y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
        for key in ("pct", "alert", "full", "lights", "settings", "panel"):
            a, b, c, d = self._flyout_regions.get(key, (0, 0, 0, 0))
            if a <= x < c and b <= y < d:
                return key
        return None

    def _flyout_event(self, msg, wparam, lparam):
        if msg == ui.WM_ACTIVATE and (wparam & 0xFFFF) == ui.WA_INACTIVE:
            self.close_flyout()
            return 0
        if msg == ui.WM_LBUTTONUP:
            hit = self._flyout_hit(lparam)
            if hit == "pct":
                self._update_settings(show_pct=not self.settings.show_pct)
            elif hit == "alert":
                self._update_settings(alert=not self.settings.alert)
            elif hit == "full":
                self._update_settings(full_alert=not self.settings.full_alert)
            elif hit == "lights":
                self.toggle_lights()
            elif hit == "settings":
                self.close_flyout()
                ui.open_uri("ms-settings:bluetooth")
            elif hit is None:
                self.close_flyout()
            return 0
        return None

    def _update_settings(self, **changes) -> None:
        self.settings = replace(self.settings, **changes)
        try:
            save(self.settings, self.settings_key)
        except OSError:
            pass
        self.refresh(force=True)

    # ------------------------------------------------------------ ciclo
    def quit(self) -> None:
        self.poller.stop()
        self.flyout.hide()
        self.bar.hide()
        ui.quit_loop()

    def run(self) -> None:
        if getattr(sys, "frozen", False):   # exe movido: corrige o caminho em Run
            try:
                sync_command(_startup_command())
            except OSError:
                pass
        threading.Thread(target=self.poller.run, daemon=True).start()
        self.bar.set_timer(TIMER_ID, UI_TICK_MS)
        self.refresh(force=True)
        ui.run_message_loop()


def main() -> None:
    ui.enable_dpi_awareness()
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _mutex = k32.CreateMutexW(None, False, MUTEX_NAME)  # mantido vivo até o fim do processo
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return
    WidgetApp().run()


if __name__ == "__main__":
    main()
