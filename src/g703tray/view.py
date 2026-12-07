"""Modelo de exibição do design A: paletas e estado visual de cada dispositivo."""
from __future__ import annotations

from dataclasses import dataclass, replace

from g703tray.ghub_client import DeviceStatus


@dataclass(frozen=True)
class Theme:
    dark: bool
    fg: str
    sub: str          # texto secundário (Estados)
    track: tuple      # RGBA do trilho do anel / barrinha
    dashed: tuple     # RGBA do anel tracejado (desconectado)
    hover: tuple      # RGBA do fundo do botão em destaque
    fly: str          # fundo do painel
    line: tuple       # RGBA de bordas e divisória
    card: tuple       # RGBA do fundo do cartão
    badge: str        # fundo do selo de carga (cor da barra)
    ok: str
    warn: str
    low: str
    chg: str
    panel_sub: str    # texto secundário no painel (Main)
    knob_on: str      # bolinha do interruptor ligado


DARK = Theme(
    dark=True, fg="#FFFFFF", sub="#BDBDBD",
    track=(255, 255, 255, 51), dashed=(255, 255, 255, 128), hover=(255, 255, 255, 26),
    fly="#2C2C2C", line=(255, 255, 255, 23), card=(255, 255, 255, 13), badge="#202020",
    ok="#6EE7B7", warn="#FBBF24", low="#FF8A80", chg="#93C5FD",
    panel_sub="#C9C9C9", knob_on="#1B1B1B",
)
LIGHT = Theme(
    dark=False, fg="#1B1B1B", sub="#555555",
    track=(0, 0, 0, 38), dashed=(0, 0, 0, 115), hover=(0, 0, 0, 15),
    fly="#F9F9F9", line=(0, 0, 0, 23), card=(0, 0, 0, 10), badge="#F3F3F3",
    ok="#37745C", warn="#B45309", low="#C62828", chg="#1D4ED8",
    panel_sub="#555555", knob_on="#FFFFFF",
)


@dataclass(frozen=True)
class DeviceView:
    kind: str
    name: str
    connected: bool
    percent: int | None
    charging: bool
    color: str
    text_color: str
    status: str
    low: bool
    pct_text: str
    model: str = ""   # nome curto do G HUB (ex.: "G703"); vazio se desconectado
    lights_on: bool | None = None   # iluminação acesa; None = desconhecido


def _autonomy(hours: float) -> str:
    """Abaixo de 1 h mostra minutos (nunca "~0 h")."""
    minutes = round(hours * 60)
    if minutes < 60:
        return f"~{max(1, minutes)} min"
    return f"~{round(hours)} h"


OFF_STATUS = "Desligado ou fora de alcance"

KIND_LABELS = {"mouse": "Mouse", "keyboard": "Teclado", "headset": "Headset"}


def kind_label(kind: str) -> str:
    return KIND_LABELS.get(kind, "Dispositivo")


def device_view(status: DeviceStatus | None, theme: Theme) -> DeviceView:
    if status is None:
        return DeviceView(kind="mouse", name="Mouse", connected=False, percent=None,
                          charging=False, color=theme.sub, text_color=theme.sub,
                          status="Não detectado — o G HUB está aberto?", low=False, pct_text="–")

    p = status.percent
    charging = status.charging and not status.full
    low = p < 20
    warn = p < 40
    if charging:
        color, label = theme.chg, "Carregando"
    elif status.full:
        color, label = theme.ok, "Carregado"
    elif low:
        color, label = theme.low, "Bateria baixa"
    elif warn:
        color, label = theme.warn, "Abaixo de 40%"
    else:
        color, label = theme.ok, "Tudo certo"

    parts = [label]
    if status.hours_left is not None:
        parts.append(_autonomy(status.hours_left))
    if status.dpi is not None:
        parts.append(f"{status.dpi} DPI")

    is_low = low and not charging
    name = KIND_LABELS.get(status.kind) or status.name or "Dispositivo"
    return DeviceView(kind=status.kind, name=name, connected=True, percent=p, charging=charging,
                      color=color, text_color=theme.low if is_low else theme.fg,
                      status=" · ".join(parts), low=is_low, pct_text=f"{p}%",
                      model=status.name,
                      lights_on=None if status.brightness is None else status.brightness > 0)


def device_views(statuses: list[DeviceStatus] | None, theme: Theme) -> list[DeviceView]:
    """O mouse sempre aparece (tracejado sem leitura); os outros só quando conectados."""
    answered = statuses is not None
    statuses = list(statuses or [])
    mouse = statuses.pop(0) if statuses and statuses[0].kind == "mouse" else None
    first = device_view(mouse, theme)
    if mouse is None and answered:   # o G HUB respondeu: o mouse é que está desligado
        first = replace(first, status=OFF_STATUS)
    return [first] + [device_view(s, theme) for s in statuses]


def tooltip_text(devices: list[DeviceView]) -> str:
    """Uma linha por dispositivo: "G703 — 38% · Carregando · ~14 h · 900 DPI"."""
    lines = []
    for d in devices:
        if d.connected:
            lines.append(f"{d.model or d.name} — {d.pct_text} · {d.status}")
        elif d.status == OFF_STATUS:
            lines.append(f"{d.name} — desligado ou fora de alcance")
        else:
            lines.append(f"{d.name} — não detectado (o G HUB está aberto?)")
    return "\n".join(lines)
