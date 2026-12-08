"""Свои бейджи для README в стиле shields.io «for-the-badge»: картинка SVG лежит в репозитории
и не зависит от внешних сервисов.

  python tools/badge.py "шлюз" "OctavApi" 7c3aed docs/badges/octavapi.svg --icon plug

Ширина надписей считается по шрифту DejaVu Sans Bold, как у shields.io, поэтому текст не вылезает за края."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import ImageFont

H = 28
FONT_PX = 10
SPACING = 1.2  # разрядка букв, как у for-the-badge
PAD = 12

# простые значки 14x14, рисуются белым
ICONS = {
    # вилка подключения: «шлюз к API»
    "plug": '<path d="M5 1.5v3M9 1.5v3" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>'
            '<path d="M3 4.5h8v2.2a4 4 0 0 1-8 0z" fill="#fff"/>'
            '<path d="M7 10.6v2.4" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>',
}


def _font():
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/verdanab.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, FONT_PX * 10)  # меряем крупно, потом делим: точнее
        except OSError:
            continue
    return None


def text_w(t):
    f = _font()
    base = f.getlength(t) / 10 if f else len(t) * FONT_PX * 0.68
    return base + SPACING * max(0, len(t) - 1)


def badge(label, message, color, icon=None, label_color="555555"):
    label, message = label.upper(), message.upper()
    ico_w = 14 + 6 if icon else 0
    lw = round(PAD + ico_w + text_w(label) + PAD) if label else 0
    mw = round(PAD + text_w(message) + PAD)
    w = lw + mw
    ty = 17.5
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{H}" role="img" aria-label="{escape(label)}: {escape(message)}">',
             f'<title>{escape(label)}: {escape(message)}</title>',
             f'<g shape-rendering="crispEdges"><rect width="{lw}" height="{H}" fill="#{label_color}"/>'
             f'<rect x="{lw}" width="{mw}" height="{H}" fill="#{color}"/></g>',
             f'<g fill="#fff" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="{FONT_PX}" font-weight="bold" '
             f'letter-spacing="{SPACING}" text-rendering="geometricPrecision">']
    if label:
        parts.append(f'<text x="{PAD + ico_w}" y="{ty}">{escape(label)}</text>')
    parts.append(f'<text x="{lw + PAD}" y="{ty}">{escape(message)}</text></g>')
    if icon:
        parts.append(f'<g transform="translate({PAD} 7)">{ICONS[icon]}</g>')
    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("label")
    a.add_argument("message")
    a.add_argument("color", help="цвет правой части без #, например 7c3aed")
    a.add_argument("out")
    a.add_argument("--icon", choices=sorted(ICONS))
    a.add_argument("--label-color", default="555555")
    o = a.parse_args()
    Path(o.out).parent.mkdir(parents=True, exist_ok=True)
    Path(o.out).write_text(badge(o.label, o.message, o.color, o.icon, o.label_color), encoding="utf-8")
    print("готово:", o.out)
