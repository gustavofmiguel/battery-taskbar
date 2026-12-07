"""Desenho do design A (anel em volta do ícone): botão da barra e painel.

Medidas em px de design (1x = 96 DPI), multiplicadas por `scale`. Cada forma é desenhada
numa máscara em supersampling e reduzida, para bordas suaves com alfa correto.
"""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from g703tray.view import DeviceView, Theme

SS = 4                 # fator de supersampling
BAR_H = 40
PAD_X = 10
RING = 22
RING_W = 2.25          # traço do anel da barra (máscara 100%-2.5px .. 100%-2px)
GAP_NUM = 6
GAP_DEV = 12
PANEL_W = 360
SHADOW = (48, 32, 48, 12)  # margens esq., topo, dir., baixo (baixo = folga até a barra)

_FONT_FILE = "SegUIVar.ttf"
_FONT_FALLBACK = "segoeui.ttf"
_FEATURES = ["tnum"]


# ---------------------------------------------------------------- utilidades

def _rgba(color, opacity: float = 1.0) -> tuple[int, int, int, int]:
    if isinstance(color, str):
        h = color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = 255
    else:
        r, g, b, a = color
    return r, g, b, round(a * opacity)


@lru_cache(maxsize=64)
def _font(size_px: float, weight: int = 400) -> ImageFont.FreeTypeFont:
    try:
        f = ImageFont.truetype(_FONT_FILE, size_px)
        f.set_variation_by_axes([weight, 10])  # Segoe UI Variable Text
        return f
    except OSError:
        bold = "segoeuisb.ttf" if weight >= 600 else _FONT_FALLBACK
        try:
            return ImageFont.truetype(bold, size_px)
        except OSError:
            return ImageFont.load_default(size_px)


def text_width(text: str, size: float, weight: int = 400) -> float:
    """Largura em px de design."""
    return _font(size, weight).getlength(text, features=_FEATURES)


class _Canvas:
    def __init__(self, w: float, h: float, scale: float):
        self.s = scale
        self.W, self.H = max(1, round(w * scale)), max(1, round(h * scale))
        self.img = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))

    def u(self, v: float) -> float:
        return v * self.s * SS

    def mask(self):
        m = Image.new("L", (self.W * SS, self.H * SS), 0)
        return m, ImageDraw.Draw(m)

    def paint(self, m: Image.Image, color, opacity: float = 1.0) -> None:
        small = m.reduce(SS)
        r, g, b, a = _rgba(color, opacity)
        if a < 255:
            small = small.point(lambda v: v * a // 255)
        layer = Image.new("RGBA", small.size, (r, g, b, 0))
        layer.putalpha(small)
        self.img.alpha_composite(layer)

    # formas --------------------------------------------------------------
    def rrect(self, x0, y0, x1, y1, radius, color, opacity=1.0):
        m, d = self.mask()
        d.rounded_rectangle([self.u(x0), self.u(y0), self.u(x1) - 1, self.u(y1) - 1],
                            radius=self.u(radius), fill=255)
        self.paint(m, color, opacity)

    def rrect_border(self, x0, y0, x1, y1, radius, width, color):
        m, d = self.mask()
        d.rounded_rectangle([self.u(x0), self.u(y0), self.u(x1) - 1, self.u(y1) - 1],
                            radius=self.u(radius), fill=255)
        d.rounded_rectangle([self.u(x0 + width), self.u(y0 + width),
                             self.u(x1 - width) - 1, self.u(y1 - width) - 1],
                            radius=self.u(max(0, radius - width)), fill=0)
        self.paint(m, color)

    def ring(self, cx, cy, d, width, degrees, color, track):
        r = d / 2
        ann, da = self.mask()
        da.ellipse([self.u(cx - r), self.u(cy - r), self.u(cx + r) - 1, self.u(cy + r) - 1], fill=255)
        ri = r - width
        da.ellipse([self.u(cx - ri), self.u(cy - ri), self.u(cx + ri) - 1, self.u(cy + ri) - 1], fill=0)
        pie, dp = self.mask()
        if degrees >= 360:
            pie.paste(255, (0, 0, pie.size[0], pie.size[1]))
        elif degrees > 0:
            dp.pieslice([self.u(cx - r - 1), self.u(cy - r - 1), self.u(cx + r + 1), self.u(cy + r + 1)],
                        start=-90, end=-90 + degrees, fill=255)
        self.paint(ImageChops.subtract(ann, pie), track)
        self.paint(ImageChops.multiply(ann, pie), color)

    def dashed_ring(self, cx, cy, d, width, color, dashes=13):
        r = d / 2
        m, dm = self.mask()
        box = [self.u(cx - r), self.u(cy - r), self.u(cx + r) - 1, self.u(cy + r) - 1]
        period = 360 / dashes
        for i in range(dashes):
            start = -90 + i * period
            dm.arc(box, start=start, end=start + period * 0.6, fill=255, width=round(self.u(width)))
        self.paint(m, color)

    def line(self, x0, y0, x1, y1, width, color, opacity=1.0, round_caps=True):
        m, d = self.mask()
        d.line([self.u(x0), self.u(y0), self.u(x1), self.u(y1)], fill=255, width=round(self.u(width)))
        if round_caps:
            hw = width / 2
            for x, y in ((x0, y0), (x1, y1)):
                d.ellipse([self.u(x - hw), self.u(y - hw), self.u(x + hw), self.u(y + hw)], fill=255)
        self.paint(m, color, opacity)

    def polygon(self, pts, color):
        m, d = self.mask()
        d.polygon([(self.u(x), self.u(y)) for x, y in pts], fill=255)
        self.paint(m, color)

    def text(self, x, y, s, size, color, weight=400, anchor="lm", underline=False):
        m, d = self.mask()
        f = _font(size * self.s * SS, weight)
        d.text((self.u(x), self.u(y)), s, font=f, fill=255, anchor=anchor, features=_FEATURES)
        if underline:
            w = text_width(s, size, weight)
            left = x - w if anchor[0] == "r" else x
            uy = y + size * 0.5 + 3 - 0.5  # text-underline-offset: 3px
            d.rectangle([self.u(left), self.u(uy), self.u(left + w), self.u(uy + 1)], fill=255)
        self.paint(m, color)

    # ícones --------------------------------------------------------------
    def mouse_icon(self, cx, cy, size, stroke_vb, color, opacity=1.0):
        k = size / 20
        ox, oy = cx - size / 2, cy - size / 2
        sw = stroke_vb * k
        h = stroke_vb / 2
        m, d = self.mask()
        d.rounded_rectangle([self.u(ox + (5 - h) * k), self.u(oy + (2 - h) * k),
                             self.u(ox + (15 + h) * k), self.u(oy + (18 + h) * k)],
                            radius=self.u((5 + h) * k), outline=255, width=max(1, round(self.u(sw))))
        self.paint(m, color, opacity)
        self.line(ox + 10 * k, oy + 5.5 * k, ox + 10 * k, oy + 8.5 * k, sw, color, opacity)

    def keyboard_icon(self, cx, cy, size, stroke_vb, color, opacity=1.0):
        """viewBox 20: corpo 1.5,5.5→18.5,14.5 rx 2; duas fileiras de teclas e espaço."""
        k = size / 20
        ox, oy = cx - size / 2, cy - size / 2
        sw = stroke_vb * k
        h = stroke_vb / 2
        m, d = self.mask()
        d.rounded_rectangle([self.u(ox + (1.5 - h) * k), self.u(oy + (5 - h) * k),
                             self.u(ox + (18.5 + h) * k), self.u(oy + (15 + h) * k)],
                            radius=self.u((2 + h) * k), outline=255, width=max(1, round(self.u(sw))))
        self.paint(m, color, opacity)
        dot = sw * 0.9
        for row_y, xs in ((8.2, (5, 8.3, 11.7, 15)), (11.8, (5, 15))):
            for px in xs:
                self.line(ox + px * k, oy + row_y * k, ox + px * k + 0.01, oy + row_y * k,
                          dot, color, opacity)
        self.line(ox + 8 * k, oy + 11.8 * k, ox + 12 * k, oy + 11.8 * k, sw, color, opacity)

    def headset_icon(self, cx, cy, size, stroke_vb, color, opacity=1.0):
        """viewBox 20: arco da haste (centro 10,10.5, raio 7) e duas conchas."""
        k = size / 20
        ox, oy = cx - size / 2, cy - size / 2
        sw = stroke_vb * k
        m, d = self.mask()
        r = 7 * k
        d.arc([self.u(ox + 10 * k - r), self.u(oy + 10.5 * k - r),
               self.u(ox + 10 * k + r), self.u(oy + 10.5 * k + r)],
              start=180, end=360, fill=255, width=max(1, round(self.u(sw))))
        self.paint(m, color, opacity)
        for x0 in (2.2, 13.3):
            self.rrect(ox + x0 * k, oy + 10.5 * k, ox + (x0 + 4.5) * k, oy + 17.5 * k,
                       1.6 * k, color, opacity)

    def battery_icon(self, cx, cy, size, stroke_vb, color, opacity=1.0):
        """viewBox 20: pilha em pé 6,4→14,18 rx 2 com polo em cima."""
        k = size / 20
        ox, oy = cx - size / 2, cy - size / 2
        sw = stroke_vb * k
        h = stroke_vb / 2
        m, d = self.mask()
        d.rounded_rectangle([self.u(ox + (6 - h) * k), self.u(oy + (4 - h) * k),
                             self.u(ox + (14 + h) * k), self.u(oy + (18 + h) * k)],
                            radius=self.u((2 + h) * k), outline=255, width=max(1, round(self.u(sw))))
        self.paint(m, color, opacity)
        self.line(ox + 8.5 * k, oy + 2 * k, ox + 11.5 * k, oy + 2 * k, sw, color, opacity)

    def device_icon(self, kind, cx, cy, size, stroke_vb, color, opacity=1.0):
        draw = {"mouse": self.mouse_icon, "keyboard": self.keyboard_icon,
                "headset": self.headset_icon}.get(kind, self.battery_icon)
        draw(cx, cy, size, stroke_vb, color, opacity)

    def charge_badge(self, x, y, badge_color, bolt_color):
        """Selo de 11 px com canto superior esquerdo em (x, y)."""
        self.rrect(x, y, x + 11, y + 11, 5.5, badge_color)
        k = 9 / 20
        pts = [(11.5, 1), (4, 11.5), (9, 11.5), (8, 19), (15.5, 8.5), (10.5, 8.5)]
        self.polygon([(x + 1 + px * k, y + 1 + py * k) for px, py in pts], bolt_color)

    def warn_icon(self, x, y, color):
        """Triângulo de alerta 16 px, traço 1.5, canto superior esquerdo em (x, y)."""
        pts = [(8, 2), (1.5, 13.5), (14.5, 13.5)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            self.line(x + ax, y + ay, x + bx, y + by, 1.5, color)
        self.line(x + 8, y + 6.5, x + 8, y + 9.5, 1.5, color)
        self.line(x + 8, y + 11.5, x + 8, y + 11.51, 1.5, color)


# ---------------------------------------------------------------- botão da barra

def _device_width(dv: DeviceView, show_pct: bool) -> float:
    return RING + (GAP_NUM + text_width(dv.pct_text, 12) if show_pct else 0)


def _ring_glyph(c: _Canvas, dv: DeviceView, theme: Theme, x: float, y: float, d: float,
                width: float, icon: float, icon_stroke: float, dashed_w: float) -> None:
    cx, cy = x + d / 2, y + d / 2
    if dv.connected:
        c.ring(cx, cy, d, width, (dv.percent or 0) * 3.6, dv.color, theme.track)
        c.device_icon(dv.kind, cx, cy, icon, icon_stroke, theme.fg)
    else:
        c.dashed_ring(cx, cy, d, dashed_w, theme.dashed)
        c.device_icon(dv.kind, cx, cy, icon, icon_stroke, theme.fg, opacity=0.5)


def render_bar(devices: list[DeviceView], theme: Theme, scale: float, show_pct: bool,
               highlighted: bool) -> Image.Image:
    widths = [_device_width(dv, show_pct) for dv in devices]
    w = 2 * PAD_X + sum(widths) + GAP_DEV * max(0, len(devices) - 1)
    c = _Canvas(w, BAR_H, scale)
    # Fundo: destaque quando aberto/hover; senão alfa mínimo para receber cliques.
    c.rrect(0, 0, w, BAR_H, 6, theme.hover if highlighted else (0, 0, 0, 1))
    x = PAD_X
    ry = (BAR_H - RING) / 2
    for dv, dw in zip(devices, widths):
        _ring_glyph(c, dv, theme, x, ry, RING, RING_W, 12, 2, 1.5)
        if dv.charging:
            c.charge_badge(x + RING + 4 - 11, ry + RING + 3 - 11, theme.badge, dv.color)
        if show_pct:
            c.text(x + RING + GAP_NUM, BAR_H / 2, dv.pct_text, 12, dv.text_color)
        x += dw + GAP_DEV
    return c.img


# ---------------------------------------------------------------- painel

def _wrap(words: list[tuple[str, int]], size: float, max_w: float) -> list[list[tuple[str, int]]]:
    lines, cur, cur_w = [], [], 0.0
    space = text_width(" ", size)
    for word, weight in words:
        ww = text_width(word, size, weight)
        if cur and cur_w + space + ww > max_w:
            lines.append(cur)
            cur, cur_w = [], 0.0
        cur_w += (space if cur else 0) + ww
        cur.append((word, weight))
    if cur:
        lines.append(cur)
    return lines


def _ellipsize(s: str, size: float, max_w: float, weight: int = 400) -> str:
    if text_width(s, size, weight) <= max_w:
        return s
    while s and text_width(s + "…", size, weight) > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def _header_text(devices: list[DeviceView]) -> str:
    n = sum(1 for d in devices if d.connected)
    if n == 0:
        return "Nenhum dispositivo conectado"
    return "1 dispositivo conectado" if n == 1 else f"{n} dispositivos conectados"


def _switch(c: _Canvas, x: float, y: float, on: bool, theme: Theme) -> None:
    if on:
        c.rrect(x, y, x + 40, y + 20, 10, theme.ok)
        c.rrect(x + 23, y + 4, x + 35, y + 16, 6, theme.knob_on)
    else:
        c.rrect_border(x, y, x + 40, y + 20, 10, 1, theme.panel_sub)
        c.rrect(x + 4, y + 4, x + 16, y + 16, 6, theme.panel_sub)


def render_flyout(devices: list[DeviceView], theme: Theme, scale: float, show_pct: bool,
                  alert_on: bool, lights_on: bool | None = None, full_alert_on: bool = True
                  ) -> tuple[Image.Image, dict[str, tuple[int, int, int, int]]]:
    ml, mt, mr, mb = SHADOW
    switches = [("pct", "Mostrar porcentagem na barra de tarefas", show_pct),
                ("alert", "Avisar quando ficar abaixo de 20%", alert_on),
                ("full", "Avisar quando terminar de carregar", full_alert_on)]
    if lights_on is not None:   # só com leitura do G HUB
        switches.append(("lights", "Iluminação do mouse", lights_on))
    inner = PANEL_W - 32
    low_dev = next((d for d in devices if d.low), None) if alert_on else None

    # --- medir alturas
    alert_lines = []
    alert_h = 0.0
    if low_dev:
        words = [(low_dev.name, 600)] + [(w, 400) for w in
                 f"está com {low_dev.pct_text}. Conecte o cabo para não ficar sem.".split()]
        alert_lines = _wrap(words, 12, inner - 20 - 2 - 16 - 8)
        alert_h = 2 + 16 + max(16, 16 * len(alert_lines))
    card_h = 78
    h = 16 + 20 + 12
    if low_dev:
        h += alert_h + 12
    h += len(devices) * card_h + max(0, len(devices) - 1) * 12
    h += 12 + 1 + 12 + 44 * len(switches) + 12 + 32 + 16

    c = _Canvas(ml + PANEL_W + mr, mt + h + mb, scale)
    px, py = ml, mt

    # --- sombra (0 16px 48px rgba(0,0,0,.35))
    sm, sd = c.mask()
    sd.rounded_rectangle([c.u(px), c.u(py + 16), c.u(px + PANEL_W), c.u(py + 16 + h)],
                         radius=c.u(8), fill=255)
    sm = sm.reduce(SS).filter(ImageFilter.GaussianBlur(24 * scale))
    shadow = Image.new("RGBA", sm.size, (0, 0, 0, 0))
    shadow.putalpha(sm.point(lambda v: v * 89 // 255))
    c.img.alpha_composite(shadow)

    # --- fundo e borda
    c.rrect(px, py, px + PANEL_W, py + h, 8, theme.fly)
    c.rrect_border(px, py, px + PANEL_W, py + h, 8, 1, theme.line)

    x0, x1 = px + 16, px + PANEL_W - 16
    y = py + 16
    c.text(x0, y + 15, "Baterias", 14, theme.fg, 600, anchor="ls")
    c.text(x1, y + 15, _header_text(devices), 12, theme.panel_sub, anchor="rs")
    y += 20 + 12

    if low_dev:
        c.rrect_border(x0, y, x1, y + alert_h, 6, 1, theme.low)
        text_top = y + 1 + 8
        text_h = 16 * len(alert_lines)
        c.warn_icon(x0 + 1 + 10, text_top + (text_h - 16) / 2, theme.low)
        tx = x0 + 1 + 10 + 16 + 8
        for i, line in enumerate(alert_lines):
            lx = tx
            for word, weight in line:
                c.text(lx, text_top + 16 * i + 8, word, 12, theme.fg, weight)
                lx += text_width(word, 12, weight) + text_width(" ", 12)
        y += alert_h + 12

    for i, dv in enumerate(devices):
        c.rrect(x0, y, x1, y + card_h, 6, theme.card)
        rx, ry = x0 + 12, y + 12
        _ring_glyph(c, dv, theme, rx, ry, 40, 3.25, 18, 1.6, 2)
        pct_w = text_width(dv.pct_text, 20, 600)
        c.text(x1 - 12, ry + 20, dv.pct_text, 20, dv.text_color, 600, anchor="rm")
        tx = rx + 40 + 12
        avail = (x1 - 12 - pct_w - 12) - tx
        c.text(tx, ry + 2.5 + 8.5, _ellipsize(dv.name, 13, avail, 600), 13, theme.fg, 600)
        c.text(tx, ry + 2.5 + 17 + 2 + 8, _ellipsize(dv.status, 12, avail), 12, theme.panel_sub)
        by = ry + 40 + 10
        c.rrect(rx, by, x1 - 12, by + 4, 2, theme.track)
        if dv.connected and dv.percent:
            c.rrect(rx, by, rx + (x1 - 12 - rx) * dv.percent / 100, by + 4, 2, dv.color)
        y += card_h + (12 if i < len(devices) - 1 else 0)

    y += 12
    c.rrect(x0, y, x1, y + 1, 0, theme.line)
    y += 1 + 12

    regions: dict[str, tuple[float, float, float, float]] = {}
    for key, label, on in switches:
        c.text(x0, y + 22, label, 13, theme.fg)
        _switch(c, x1 - 40, y + 12, on, theme)
        regions[key] = (x0, y, x1, y + 44)
        y += 44
    y += 12

    link = "Configurações de Bluetooth e dispositivos"
    c.text(x0, y + 16, link, 12, theme.panel_sub, underline=True)
    regions["settings"] = (x0, y, x0 + text_width(link, 12), y + 32)
    regions["panel"] = (px, py, px + PANEL_W, py + h)

    s = scale
    return c.img, {k: (round(a * s), round(b * s), round(cc * s), round(d * s))
                   for k, (a, b, cc, d) in regions.items()}
