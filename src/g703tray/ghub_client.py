"""Leitura do estado do mouse pelo serviço local do Logitech G HUB (WebSocket)."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass

import websocket

GHUB_URL = "ws://127.0.0.1:9010"   # não usar "localhost": ::1 primeiro custa ~2 s por conexão


@dataclass(frozen=True)
class DeviceStatus:
    name: str
    percent: int
    charging: bool
    full: bool
    hours_left: float | None
    dpi: int | None
    brightness: float | None = None   # brilho da iluminação 0..1; None = desconhecido
    kind: str = "mouse"               # mouse, keyboard, headset ou other
    id: str = ""                      # id do G HUB (ex.: "dev00000000")


MouseStatus = DeviceStatus   # nome antigo, mantido por compatibilidade

_KINDS = {"MOUSE": "mouse", "KEYBOARD": "keyboard", "HEADSET": "headset"}
_KIND_ORDER = {"mouse": 0, "keyboard": 1, "headset": 2, "other": 3}


def device_kind(device: dict) -> str:
    return _KINDS.get(str(device.get("deviceType") or "").upper(), "other")


def _display_name(device: dict) -> str:
    return device.get("extendedDisplayName") or device.get("displayName") or ""


def pick_device(device_infos: list[dict]) -> dict | None:
    """Só considera dispositivos conectados (state ACTIVE); ausentes = mouse desligado."""
    device_infos = [d for d in device_infos if d.get("state") == "ACTIVE"]
    for d in device_infos:
        if "G703" in _display_name(d).upper():
            return d
    for d in device_infos:   # outro mouse com bateria (sem deviceType = dado antigo: aceita)
        if ((d.get("capabilities") or {}).get("hasBatteryStatus")
                and str(d.get("deviceType") or "MOUSE").upper() == "MOUSE"):
            return d
    return None


def battery_devices(device_infos: list[dict]) -> list[dict]:
    """Dispositivos conectados com bateria: o mouse escolhido por `pick_device` primeiro,
    depois teclados, headsets e o resto (ordem estável dentro de cada tipo)."""
    mouse = pick_device(device_infos)
    others = [d for d in device_infos
              if d.get("state") == "ACTIVE" and d is not mouse
              and (d.get("capabilities") or {}).get("hasBatteryStatus")]
    others.sort(key=lambda d: _KIND_ORDER[device_kind(d)])
    return ([mouse] if mouse is not None else []) + others


def _ok(msg: dict | None) -> dict | None:
    """Devolve o payload se a resposta for SUCCESS e tiver payload; senão None."""
    if not msg or (msg.get("result") or {}).get("code") != "SUCCESS":
        return None
    payload = msg.get("payload")
    return payload if isinstance(payload, dict) else None


def _brightness(msg: dict | None) -> float | None:
    payload = _ok(msg)
    if payload is None:
        return None
    value = payload.get("value", 0.0)   # o G HUB omite "value" quando o brilho é 0
    return max(0.0, min(1.0, float(value))) if isinstance(value, (int, float)) else None


def build_status(device: dict, battery_msg: dict, dpi_msg: dict | None,
                 brightness_msg: dict | None = None) -> DeviceStatus | None:
    bat = _ok(battery_msg)
    if bat is None or not isinstance(bat.get("percentage"), (int, float)):
        return None
    percent = max(0, min(100, int(bat["percentage"])))

    mileage = bat.get("mileage")
    hours_left = float(mileage) if isinstance(mileage, (int, float)) and mileage > 0 else None

    dpi_payload = _ok(dpi_msg)
    dpi = dpi_payload.get("dpi") if dpi_payload else None
    dpi = int(dpi) if isinstance(dpi, (int, float)) and dpi > 0 else None

    full_name = _display_name(device)
    name = full_name.split()[0] if full_name else "Mouse"

    return DeviceStatus(
        name=name,
        percent=percent,
        charging=bool(bat.get("charging")),
        full=bool(bat.get("fullyCharged")),
        hours_left=hours_left,
        dpi=dpi,
        brightness=_brightness(brightness_msg),
        kind=device_kind(device) if device.get("deviceType") else "mouse",
        id=str(device.get("id") or ""),
    )


def _request(ws: websocket.WebSocket, path: str, deadline: float) -> dict | None:
    """Envia um GET e espera a resposta com o mesmo msgId (ignora eventos não solicitados)."""
    ws.send(json.dumps({"msgId": path, "verb": "GET", "path": path}))
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        ws.settimeout(remaining)
        msg = json.loads(ws.recv())
        if msg.get("msgId") == path:
            return msg


def _set(ws: websocket.WebSocket, path: str, payload: dict, deadline: float) -> dict | None:
    """Envia um SET e espera a resposta com o mesmo msgId."""
    msg_id = "SET " + path
    ws.send(json.dumps({"msgId": msg_id, "verb": "SET", "path": path, "payload": payload}))
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        ws.settimeout(remaining)
        msg = json.loads(ws.recv())
        if msg.get("msgId") == msg_id:
            return msg


def _connect(url: str, timeout: float) -> websocket.WebSocket:
    return websocket.create_connection(url, subprotocols=["json"], timeout=timeout,
                                       suppress_origin=True)


def set_brightness(value: float, url: str = GHUB_URL, timeout: float = 3.0) -> bool:
    """Ajusta o brilho da iluminação do mouse (0 apaga). Devolve True se o G HUB aceitou."""
    deadline = time.monotonic() + timeout
    ws = None
    try:
        ws = _connect(url, timeout)
        devices = _ok(_request(ws, "/devices/list", deadline))
        device = pick_device((devices or {}).get("deviceInfos") or [])
        if device is None:
            return False
        reply = _set(ws, f"/lighting/{device['id']}/brightness", {"value": value}, deadline)
        return ((reply or {}).get("result") or {}).get("code") == "SUCCESS"
    except Exception:
        return False
    finally:
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass


def _read_device(ws: websocket.WebSocket, device: dict, deadline: float,
                 extras: bool) -> DeviceStatus | None:
    dev_id = device["id"]
    battery = _request(ws, f"/battery/{dev_id}/state", deadline)
    dpi = brightness = None
    if extras:   # DPI e iluminação só do mouse; opcionais: não derrubam a bateria
        try:
            dpi = _request(ws, f"/mouse/{dev_id}/dpi", deadline)
        except Exception:
            dpi = None
        try:
            brightness = _request(ws, f"/lighting/{dev_id}/brightness", deadline)
        except Exception:
            brightness = None
    return build_status(device, battery, dpi, brightness)


def fetch_statuses(url: str = GHUB_URL, timeout: float = 3.0) -> list[DeviceStatus] | None:
    """Consulta o G HUB: um status por dispositivo com bateria (o mouse primeiro).
    None = sem dado (G HUB inacessível, ou o mouse está listado mas não deu para ler);
    lista vazia = nenhum dispositivo com bateria conectado. Cada dispositivo tem o próprio
    prazo, e um extra que falha é omitido sem derrubar os outros."""
    ws = None
    try:
        ws = _connect(url, timeout)
        devices = _ok(_request(ws, "/devices/list", time.monotonic() + timeout))
        if devices is None:
            return None
        found = battery_devices(devices.get("deviceInfos") or [])
        mouse = pick_device(devices.get("deviceInfos") or [])
        out = []
        for device in found:
            try:
                status = _read_device(ws, device, time.monotonic() + timeout,
                                      extras=device is mouse)
            except Exception:
                status = None
            if status is not None:
                out.append(status)
            elif device is mouse:
                return None   # senão o mouse apareceria como "desligado" estando ligado
        return out
    except Exception:
        return None
    finally:
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass


def fetch_status(url: str = GHUB_URL, timeout: float = 3.0) -> DeviceStatus | None:
    """Só o mouse (compatibilidade). Qualquer falha → None."""
    statuses = fetch_statuses(url, timeout)
    return next((s for s in statuses or [] if s.kind == "mouse"), None)
