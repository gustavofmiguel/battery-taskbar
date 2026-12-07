"""Avisos de bateria (baixa e carga completa) por notificação do Windows (toast).

O toast é mostrado pelo Windows PowerShell 5.1 (que carrega as APIs WinRT), em um processo
separado e sem janela — evita dependências extras e não bloqueia a interface.
"""
from __future__ import annotations

import os
import subprocess
import winreg
from xml.sax.saxutils import escape

from g703tray.ghub_client import DeviceStatus

APP_ID = "G703Battery"
APP_NAME = "Bateria dos periféricos"
LOW_PERCENT = 20
REARM_PERCENT = 25   # histerese: oscilar 19/21% não repete o aviso
FULL_REARM_PERCENT = 95   # idem para "carregado": oscilar 99/100% no cabo não repete
CREATE_NO_WINDOW = 0x08000000


class LowBatteryAlert:
    """Decide quando avisar: uma vez ao ficar abaixo de 20% sem carregar; volta a valer
    depois de carregar ou de subir para 25%. Sem leitura (None) o estado não muda."""

    def __init__(self) -> None:
        self._armed = True

    def update(self, status: DeviceStatus | None) -> bool:
        if status is None:
            return False
        if status.charging or status.percent >= REARM_PERCENT:
            self._armed = True
            return False
        if self._armed and status.percent < LOW_PERCENT:
            self._armed = False
            return True
        return False


class FullChargeAlert:
    """Avisa uma vez quando um dispositivo que estava carregando chega a 100%. Só vale
    depois de ver a carga em andamento (já carregado ao abrir o app não avisa); tirar o
    cabo antes do fim desarma. Depois de avisar, só volta a valer ao tirar o cabo ou
    cair abaixo de 95%. Sem leitura (None) o estado não muda."""

    def __init__(self) -> None:
        self._charging_seen = False
        self._latched = False   # já chegou a 100% e segue no cabo perto disso

    def update(self, status: DeviceStatus | None) -> bool:
        if status is None:
            return False
        done = status.full or (status.charging and status.percent >= 100)
        if done:
            fire, self._charging_seen = self._charging_seen, False
            self._latched = True
            return fire
        if self._latched and status.charging and status.percent >= FULL_REARM_PERCENT:
            return False
        self._latched = False
        self._charging_seen = status.charging
        return False


_ARTICLE = {"mouse": "do mouse", "keyboard": "do teclado", "headset": "do headset"}
_DONE = {"mouse": "Mouse carregado", "keyboard": "Teclado carregado",
         "headset": "Headset carregado"}


def low_message(status: DeviceStatus) -> tuple[str, str]:
    title = f"Bateria {_ARTICLE.get(status.kind, 'do dispositivo')} baixa"
    return title, (f"{status.name} está com {status.percent}%. "
                   "Conecte o cabo para não ficar sem.")


def full_message(status: DeviceStatus) -> tuple[str, str]:
    title = _DONE.get(status.kind, "Dispositivo carregado")
    return title, f"{status.name} chegou a 100%. Já pode tirar o cabo."


def toast_xml(title: str, body: str) -> str:
    return ('<toast><visual><binding template="ToastGeneric">'
            f"<text>{escape(title)}</text><text>{escape(body)}</text>"
            "</binding></visual></toast>")


def _powershell() -> str:
    root = os.environ.get("SystemRoot", r"C:\Windows")
    return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


TOAST_ENV = "G703BATTERY_TOAST_XML"

# Script fixo e legível: o texto do aviso chega pela variável de ambiente, não pela linha
# de comando. Sem -EncodedCommand e sem -ExecutionPolicy Bypass (nenhum é necessário para
# -Command), que antivírus tratam como sinal de malware.
TOAST_SCRIPT = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
    "ContentType = WindowsRuntime] > $null; "
    "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, "
    "ContentType = WindowsRuntime] > $null; "
    "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; "
    f"$x.LoadXml($env:{TOAST_ENV}); "
    f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{APP_ID}')"
    ".Show([Windows.UI.Notifications.ToastNotification]::new($x))"
)


def toast_command(title: str, body: str) -> tuple[list[str], dict[str, str]]:
    """Linha de comando e ambiente do processo que mostra o toast."""
    env = dict(os.environ)
    env[TOAST_ENV] = toast_xml(title, body)
    return [_powershell(), "-NoProfile", "-NonInteractive", "-Command", TOAST_SCRIPT], env


def register_app_id() -> None:
    """Registra o nome que aparece no toast (AppUserModelId sem atalho no Iniciar)."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                          rf"Software\Classes\AppUserModelId\{APP_ID}") as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)


def show_toast(title: str, body: str) -> None:
    """Dispara o toast sem esperar; falhas são ignoradas (o aviso no painel continua)."""
    try:
        register_app_id()
        cmd, env = toast_command(title, body)
        subprocess.Popen(cmd, env=env, creationflags=CREATE_NO_WINDOW,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    except OSError:
        pass
