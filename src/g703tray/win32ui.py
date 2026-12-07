"""Camada Win32 mínima (ctypes): janelas em camadas com alfa por pixel, barra de tarefas,
tema, tela cheia e menu de contexto."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as W
import winreg
from dataclasses import dataclass
from typing import Callable

from PIL import Image

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

# Mensagens e constantes
WM_DESTROY = 0x0002
WM_ACTIVATE = 0x0006
WM_TIMER = 0x0113
WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND, PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC = 0x0004, 0x0007, 0x0012
WM_MOUSEMOVE = 0x0200
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_MOUSELEAVE = 0x02A3
WM_APP = 0x8000
WA_INACTIVE = 0

WS_POPUP = 0x80000000
WS_MAXIMIZE = 0x01000000
WS_CAPTION = 0x00C00000
WM_NULL = 0x0000
GWL_STYLE = -16
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

SW_HIDE, SW_SHOWNOACTIVATE, SW_SHOW = 0, 4, 5
HWND_TOPMOST = W.HWND(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
ULW_ALPHA = 0x00000002
AC_SRC_OVER, AC_SRC_ALPHA = 0x00, 0x01
TME_LEAVE = 0x00000002
MF_STRING, MF_CHECKED, MF_SEPARATOR = 0x0000, 0x0008, 0x0800
TPM_RETURNCMD, TPM_RIGHTBUTTON, TPM_BOTTOMALIGN = 0x0100, 0x0002, 0x0020
MONITOR_DEFAULTTONEAREST = 2
DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG),
                ("biPlanes", W.WORD), ("biBitCount", W.WORD), ("biCompression", W.DWORD),
                ("biSizeImage", W.DWORD), ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG),
                ("biClrUsed", W.DWORD), ("biClrImportant", W.DWORD)]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", W.UINT), ("style", W.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", W.HINSTANCE), ("hIcon", W.HICON), ("hCursor", W.HANDLE),
                ("hbrBackground", W.HBRUSH), ("lpszMenuName", W.LPCWSTR),
                ("lpszClassName", W.LPCWSTR), ("hIconSm", W.HICON)]


class TRACKMOUSEEVENT(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("dwFlags", W.DWORD), ("hwndTrack", W.HWND),
                ("dwHoverTime", W.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT),
                ("dwFlags", W.DWORD)]


# Assinaturas (evita truncar ponteiros/handles em 64 bits)
kernel32.GetModuleHandleW.argtypes = [W.LPCWSTR]
kernel32.GetModuleHandleW.restype = W.HMODULE
user32.LoadCursorW.argtypes = [W.HINSTANCE, ctypes.c_void_p]
user32.LoadCursorW.restype = W.HANDLE
user32.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = W.ATOM
user32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU,
                                   W.HINSTANCE, W.LPVOID]
user32.CreateWindowExW.restype = W.HWND
user32.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, ctypes.POINTER(W.POINT),
                                       ctypes.POINTER(W.SIZE), W.HDC, ctypes.POINTER(W.POINT),
                                       W.COLORREF, ctypes.POINTER(BLENDFUNCTION), W.DWORD]
user32.SetWindowPos.argtypes = [W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, W.UINT]
user32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.SetTimer.argtypes = [W.HWND, ctypes.c_size_t, W.UINT, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.FindWindowW.restype = W.HWND
user32.FindWindowExW.argtypes = [W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR]
user32.FindWindowExW.restype = W.HWND
user32.GetForegroundWindow.restype = W.HWND
user32.MonitorFromWindow.argtypes = [W.HWND, W.DWORD]
user32.MonitorFromWindow.restype = W.HMONITOR
user32.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.GetDpiForWindow.argtypes = [W.HWND]
user32.CreatePopupMenu.restype = W.HMENU
user32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
user32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  W.HWND, W.LPVOID]
user32.DestroyMenu.argtypes = [W.HMENU]
user32.GetCursorPos.argtypes = [ctypes.POINTER(W.POINT)]
user32.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]
user32.SetForegroundWindow.argtypes = [W.HWND]
user32.ShowWindow.argtypes = [W.HWND, ctypes.c_int]
user32.IsWindowVisible.argtypes = [W.HWND]
user32.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
gdi32.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p),
                                   W.HANDLE, W.DWORD]
gdi32.CreateDIBSection.restype = W.HBITMAP
gdi32.CreateCompatibleDC.argtypes = [W.HDC]
gdi32.CreateCompatibleDC.restype = W.HDC
gdi32.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
gdi32.SelectObject.restype = W.HGDIOBJ
gdi32.DeleteObject.argtypes = [W.HGDIOBJ]
gdi32.DeleteDC.argtypes = [W.HDC]
user32.GetDC.argtypes = [W.HWND]
user32.GetDC.restype = W.HDC
user32.ReleaseDC.argtypes = [W.HWND, W.HDC]


def enable_dpi_awareness() -> None:
    try:
        user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except Exception:
        pass


def _rect(hwnd) -> tuple[int, int, int, int]:
    r = W.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


@dataclass(frozen=True)
class TaskbarGeometry:
    bar: tuple[int, int, int, int]       # retângulo da barra (px físicos)
    tray_left: int                       # borda esquerda da área de notificação
    monitor: tuple[int, int, int, int]
    dpi: int


def taskbar_geometry() -> TaskbarGeometry | None:
    tb = user32.FindWindowW("Shell_TrayWnd", None)
    if not tb:
        return None
    tray = user32.FindWindowExW(tb, None, "TrayNotifyWnd", None)
    bar = _rect(tb)
    tray_left = _rect(tray)[0] if tray else bar[2] - 300
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.GetMonitorInfoW(user32.MonitorFromWindow(tb, MONITOR_DEFAULTTONEAREST), ctypes.byref(mi))
    m = mi.rcMonitor
    return TaskbarGeometry(bar, tray_left, (m.left, m.top, m.right, m.bottom),
                           user32.GetDpiForWindow(tb) or 96)


def taskbar_hidden(g: TaskbarGeometry) -> bool:
    """Barra com ocultar automático recolhida: menos da metade dela visível no monitor."""
    top, bottom = g.bar[1], g.bar[3]
    visible = min(bottom, g.monitor[3]) - max(top, g.monitor[1])
    return visible < (bottom - top) / 2


_SHELL_CLASSES = {"Shell_TrayWnd", "Progman", "WorkerW", "Shell_SecondaryTrayWnd"}


def is_fullscreen(rect: tuple[int, int, int, int], style: int,
                  monitor: tuple[int, int, int, int]) -> bool:
    """Tela cheia = janela sem barra de título cobrindo o monitor inteiro.
    Janelas com barra de título não contam: maximizadas, transbordam ~8 px com a barra em
    ocultar automático. WS_MAXIMIZE não decide nada: o Brave/Chrome maximizado mantém o bit
    ao entrar em tela cheia (F11, vídeo do YouTube)."""
    # WS_CAPTION = WS_BORDER | WS_DLGFRAME: só conta como barra de título com os dois bits
    # (jogos em "janela sem borda" costumam manter só WS_BORDER).
    if (style & WS_CAPTION) == WS_CAPTION:
        return False
    l, t, r, b = rect
    ml, mt, mr, mb = monitor
    return l <= ml and t <= mt and r >= mr and b >= mb


def set_foreground(hwnd) -> None:
    user32.SetForegroundWindow(hwnd)


def foreground_window() -> int:
    return user32.GetForegroundWindow() or 0


QUNS_RUNNING_D3D_FULL_SCREEN = 3

_shell32 = ctypes.WinDLL("shell32")
_shell32.SHQueryUserNotificationState.argtypes = [ctypes.POINTER(ctypes.c_int)]
_shell32.SHQueryUserNotificationState.restype = ctypes.c_long


def user_notification_state() -> int:
    """Estado do Windows para notificações (QUNS_*); 0 se a consulta falhar."""
    state = ctypes.c_int(0)
    try:
        if _shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return 0
    except OSError:
        return 0
    return state.value


def foreground_is_fullscreen(g: TaskbarGeometry, own: set[int]) -> bool:
    # Jogo em tela cheia exclusiva (Direct3D): a janela pode nem ter o tamanho do monitor.
    if user_notification_state() == QUNS_RUNNING_D3D_FULL_SCREEN:
        return True
    fg = user32.GetForegroundWindow()
    if not fg or fg in own:
        return False
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(fg, buf, 256)
    if buf.value in _SHELL_CLASSES:
        return False
    style = user32.GetWindowLongW(fg, GWL_STYLE) & 0xFFFFFFFF
    return is_fullscreen(_rect(fg), style, g.monitor)


def light_theme() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "SystemUsesLightTheme")[0])
    except OSError:
        return False


def cursor_pos() -> tuple[int, int]:
    p = W.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def popup_menu(hwnd, items: list[tuple[int, str, bool] | None]) -> int:
    """items: (id, texto, marcado) ou None para separador. Devolve o id escolhido ou 0."""
    menu = user32.CreatePopupMenu()
    try:
        for it in items:
            if it is None:
                user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            else:
                cid, text, checked = it
                user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if checked else 0), cid, text)
        x, y = cursor_pos()
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_BOTTOMALIGN,
                                    x, y, 0, hwnd, None)
        user32.PostMessageW(hwnd, WM_NULL, 0, 0)   # KB135788: o menu fecha ao clicar fora
        return cmd
    finally:
        user32.DestroyMenu(menu)


Handler = Callable[[int, int, int], int | None]  # (msg, wparam, lparam) -> resultado ou None

_hinstance = kernel32.GetModuleHandleW(None)
_handlers: dict[int, Handler] = {}


@WNDPROC
def _wndproc(hwnd, msg, wparam, lparam):
    h = _handlers.get(hwnd)
    if h is not None:
        try:
            r = h(msg, wparam, lparam)
            if r is not None:
                return r
        except Exception:
            pass  # nunca deixar uma exceção atravessar o callback do Windows
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


_registered: set[str] = set()


def _register(name: str) -> None:
    if name in _registered:
        return
    wc = WNDCLASSEXW(cbSize=ctypes.sizeof(WNDCLASSEXW), lpfnWndProc=_wndproc,
                     hInstance=_hinstance, hCursor=user32.LoadCursorW(None, ctypes.c_void_p(32512)),
                     lpszClassName=name)
    if not user32.RegisterClassExW(ctypes.byref(wc)):
        raise ctypes.WinError(ctypes.get_last_error())
    _registered.add(name)


class LayeredWindow:
    def __init__(self, class_name: str, handler: Handler, activatable: bool):
        _register(class_name)
        ex = WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
        if not activatable:
            ex |= WS_EX_NOACTIVATE
        self.activatable = activatable
        self.hwnd = user32.CreateWindowExW(ex, class_name, class_name, WS_POPUP,
                                           0, 0, 1, 1, None, None, _hinstance, None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        _handlers[self.hwnd] = handler
        self.visible = False
        self._tracking = False

    def show(self, img: Image.Image, x: int, y: int) -> None:
        w, h = img.size
        data = img.convert("RGBa").tobytes("raw", "BGRa")
        bmi = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=w, biHeight=-h,
                               biPlanes=1, biBitCount=32, biCompression=0)
        screen = user32.GetDC(None)
        mem = gdi32.CreateCompatibleDC(screen)
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        try:
            if not hbmp:
                raise ctypes.WinError(ctypes.get_last_error())
            ctypes.memmove(bits, data, len(data))
            old = gdi32.SelectObject(mem, hbmp)
            blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
            ok = user32.UpdateLayeredWindow(self.hwnd, screen, ctypes.byref(W.POINT(x, y)),
                                            ctypes.byref(W.SIZE(w, h)), mem,
                                            ctypes.byref(W.POINT(0, 0)), 0,
                                            ctypes.byref(blend), ULW_ALPHA)
            gdi32.SelectObject(mem, old)
            if not ok:
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            if hbmp:
                gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(None, screen)
        if not self.visible:
            user32.ShowWindow(self.hwnd, SW_SHOW if self.activatable else SW_SHOWNOACTIVATE)
            if self.activatable:
                user32.SetForegroundWindow(self.hwnd)
            self.visible = True

    def hide(self) -> None:
        if self.visible:
            user32.ShowWindow(self.hwnd, SW_HIDE)
            self.visible = False
        self._tracking = False

    def raise_topmost(self) -> None:
        if self.visible:
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def track_leave(self) -> None:
        if not self._tracking:
            tme = TRACKMOUSEEVENT(cbSize=ctypes.sizeof(TRACKMOUSEEVENT), dwFlags=TME_LEAVE,
                                  hwndTrack=self.hwnd, dwHoverTime=0)
            user32.TrackMouseEvent(ctypes.byref(tme))
            self._tracking = True

    def leave_done(self) -> None:
        self._tracking = False

    def origin(self) -> tuple[int, int]:
        return _rect(self.hwnd)[:2]

    def post(self, msg: int) -> None:
        user32.PostMessageW(self.hwnd, msg, 0, 0)

    def set_timer(self, timer_id: int, ms: int) -> None:
        user32.SetTimer(self.hwnd, timer_id, ms, None)


class TOOLINFOW(ctypes.Structure):
    _fields_ = [("cbSize", W.UINT), ("uFlags", W.UINT), ("hwnd", W.HWND),
                ("uId", ctypes.c_size_t), ("rect", W.RECT), ("hinst", W.HINSTANCE),
                ("lpszText", W.LPWSTR), ("lParam", W.LPARAM), ("lpReserved", ctypes.c_void_p)]


class INITCOMMONCONTROLSEX(ctypes.Structure):
    _fields_ = [("dwSize", W.DWORD), ("dwICC", W.DWORD)]


WM_USER = 0x0400
TTM_ACTIVATE = WM_USER + 1
TTM_SETMAXTIPWIDTH = WM_USER + 24
TTM_POP = WM_USER + 28
TTM_ADDTOOLW = WM_USER + 50
TTM_UPDATETIPTEXTW = WM_USER + 57
TTS_ALWAYSTIP, TTS_NOPREFIX = 0x01, 0x02
TTF_IDISHWND, TTF_SUBCLASS = 0x0001, 0x0010
ICC_WIN95_CLASSES = 0x000000FF
# Tamanho sem lpReserved: aceito pelo comctl32 v5 (python.exe) e v6 (exe do PyInstaller).
_TOOLINFO_SIZE = TOOLINFOW.lpReserved.offset

user32.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
user32.SendMessageW.restype = LRESULT
comctl32 = ctypes.WinDLL("comctl32")
comctl32.InitCommonControlsEx.argtypes = [ctypes.POINTER(INITCOMMONCONTROLSEX)]


class Tooltip:
    """Dica nativa do Windows presa a uma janela inteira (aparece ao parar o mouse em cima)."""

    def __init__(self, owner_hwnd):
        icc = INITCOMMONCONTROLSEX(ctypes.sizeof(INITCOMMONCONTROLSEX), ICC_WIN95_CLASSES)
        comctl32.InitCommonControlsEx(ctypes.byref(icc))
        self.hwnd = user32.CreateWindowExW(WS_EX_TOPMOST, "tooltips_class32", None,
                                           WS_POPUP | TTS_ALWAYSTIP | TTS_NOPREFIX,
                                           0, 0, 0, 0, owner_hwnd, None, _hinstance, None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        self._owner = owner_hwnd
        self._text = ""
        self._buf = ctypes.create_unicode_buffer("")
        user32.SendMessageW(self.hwnd, TTM_ADDTOOLW, 0, ctypes.addressof(self._info()))
        user32.SendMessageW(self.hwnd, TTM_SETMAXTIPWIDTH, 0, 480)  # permite várias linhas

    def _info(self) -> TOOLINFOW:
        self._ti = TOOLINFOW(cbSize=_TOOLINFO_SIZE, uFlags=TTF_IDISHWND | TTF_SUBCLASS,
                             hwnd=self._owner, uId=self._owner or 0,
                             lpszText=ctypes.cast(self._buf, W.LPWSTR))
        return self._ti

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._buf = ctypes.create_unicode_buffer(text)
        user32.SendMessageW(self.hwnd, TTM_UPDATETIPTEXTW, 0, ctypes.addressof(self._info()))

    def set_active(self, on: bool) -> None:
        if not on:
            user32.SendMessageW(self.hwnd, TTM_POP, 0, 0)
        user32.SendMessageW(self.hwnd, TTM_ACTIVATE, int(on), 0)

    def raise_topmost(self) -> None:
        if user32.IsWindowVisible(self.hwnd):
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def register_taskbar_created() -> int:
    return user32.RegisterWindowMessageW("TaskbarCreated")


def run_message_loop() -> None:
    msg = W.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


def quit_loop() -> None:
    user32.PostQuitMessage(0)


def open_uri(uri: str) -> None:
    import os
    os.startfile(uri)
