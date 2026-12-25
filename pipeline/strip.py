"""Полоса света: одна вертикальная полоса на выпуск. Верх — там, низ — здесь.

Цвет считается из освещённости Солнцем (pipeline/light.py) в минуту публикации.
Верх холодный, низ тёплый, граница между ними — горизонт. Рубрика «не вышло» —
единственная цветная полоса. Рисует скрипт, генерации изображений здесь нет.
"""
from . import base, light
from .base import PUBLISHED, rows

THERE = ["#0b0d11", "#2a323b", "#66727d", "#a9b3ba", "#e9ecec"]
HERE = ["#100e0b", "#352c22", "#77695a", "#b9ab98", "#efe6d8"]
EMBER = "#c8743a"


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    c = max(0, min(1, c))
    return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))


def _oklab(h):
    r, g, b = (_lin(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    x = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    y = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    z = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * x + 0.7936177850 * y - 0.0040720468 * z,
            1.9779984951 * x - 2.4285922050 * y + 0.4505937099 * z,
            0.0259040371 * x + 0.7827717662 * y - 0.8086757660 * z)


def _hex(lum, a, b):
    x = (lum + 0.3963377774 * a + 0.2158037573 * b) ** 3
    y = (lum - 0.1055613458 * a - 0.0638541728 * b) ** 3
    z = (lum - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return "#%02x%02x%02x" % tuple(_srgb(c) for c in (
        4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z,
        -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z,
        -0.0041960863 * x - 0.7034186147 * y + 1.7076147010 * z))


def tone(level, scale):
    """Цвет по уровню света: шаги между опорными тонами ровные для глаза."""
    x = max(0, min(1, level)) * (len(scale) - 1)
    i = min(int(x), len(scale) - 2)
    a, b = _oklab(scale[i]), _oklab(scale[i + 1])
    return _hex(*(p + (q - p) * (x - i) for p, q in zip(a, b)))


def columns(last=None):
    """По выпускам: пара уровней света или «misfit»."""
    lit = {r["n"]: r for r in light.strip()}
    out = []
    for r in rows(PUBLISHED):
        out.append("misfit" if r["rubric"] == "не вышло" else (lit[r["n"]]["there"], lit[r["n"]]["here"]))
    return out[-last:] if last else out


def svg(cols, w, h, label, empty="#17150f"):
    cw = w / max(1, len(cols))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'role="img" aria-label="{label}">']
    for i, c in enumerate(cols):
        x, ww = round(i * cw, 2), round(cw + 0.5, 2)
        if c is None or c == "misfit":
            out.append(f'<rect x="{x}" y="0" width="{ww}" height="{h}" fill="{EMBER if c else empty}"/>')
        else:
            out.append(f'<rect x="{x}" y="0" width="{ww}" height="{h / 2}" fill="{tone(c[0], THERE)}"/>'
                       f'<rect x="{x}" y="{h / 2}" width="{ww}" height="{h / 2}" fill="{tone(c[1], HERE)}"/>')
    return "".join(out) + "</svg>\n"


def write(last=30):
    cols = columns(last)
    label = "Полоса света: верх — сколько солнечного света там, низ — сколько в Москве, по выпускам слева направо"
    with open(base.path("docs", "strip.svg"), "w", encoding="utf-8") as f:
        f.write(svg(cols, 1200, 240, label))
