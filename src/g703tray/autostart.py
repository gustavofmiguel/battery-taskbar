"""Liga/desliga a inicialização com o Windows (HKCU\\...\\Run)."""
from __future__ import annotations

import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULT_NAME = "G703Battery"


def is_enabled(name: str = DEFAULT_NAME) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, name)
            return True
    except OSError:   # inexistente ou sem permissão: trata como desligado
        return False


def set_enabled(enabled: bool, command: str, name: str = DEFAULT_NAME) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


def sync_command(command: str, name: str = DEFAULT_NAME) -> bool:
    """Se a inicialização está ligada com outro comando (ex.: o exe foi movido), regrava
    com `command`. Não liga quando está desligada. Devolve True se regravou."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            current = winreg.QueryValueEx(key, name)[0]
    except OSError:
        return False
    if current == command:
        return False
    set_enabled(True, command, name)
    return True
