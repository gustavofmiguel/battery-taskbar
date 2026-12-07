"""Preferências do widget em HKCU\\Software\\G703Battery."""
from __future__ import annotations

import winreg
from dataclasses import dataclass

DEFAULT_KEY = r"Software\G703Battery"


@dataclass(frozen=True)
class Settings:
    show_pct: bool = True
    alert: bool = True
    full_alert: bool = True   # avisar quando terminar de carregar
    offset_x: int = 0   # ajuste fino da posição (px de design), para barras personalizadas
    offset_y: int = 0
    lights_restore: int = 1000   # brilho a restaurar ao religar a luz (milésimos, 0..1000)


def clamp_brightness(v: int) -> int:
    """Brilho em milésimos, 1..1000 (0 não serve: religar a luz precisa acender)."""
    return max(1, min(1000, int(v)))


def _signed(v: int) -> int:
    return v - (1 << 32) if v >= 1 << 31 else v


def load(key: str = DEFAULT_KEY) -> Settings:
    d = Settings()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            def get(name, default):
                try:
                    return _signed(winreg.QueryValueEx(k, name)[0])
                except (FileNotFoundError, TypeError):
                    return default
            return Settings(show_pct=bool(get("ShowPercent", d.show_pct)),
                            alert=bool(get("LowAlert", d.alert)),
                            full_alert=bool(get("FullAlert", d.full_alert)),
                            offset_x=get("OffsetX", d.offset_x),
                            offset_y=get("OffsetY", d.offset_y),
                            lights_restore=clamp_brightness(
                                get("LightsRestore", d.lights_restore)))
    except OSError:
        return d


def save(s: Settings, key: str = DEFAULT_KEY) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        for name, v in (("ShowPercent", int(s.show_pct)), ("LowAlert", int(s.alert)),
                        ("FullAlert", int(s.full_alert)),
                        ("OffsetX", s.offset_x), ("OffsetY", s.offset_y),
                        ("LightsRestore", s.lights_restore)):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, v & 0xFFFFFFFF)
