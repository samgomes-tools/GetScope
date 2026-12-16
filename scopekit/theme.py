"""Tema visual dos apps *Scope no padrão do KDE Plasma (Breeze).

As cores vêm do esquema de cores do KDE em uso (~/.config/kdeglobals) quando ele existe; fora do KDE
usa o Breeze Escuro ou o Breeze Claro. Chame use() antes de importar a interface.
"""
import configparser
import os
import re
import tempfile

# Breeze (Plasma 6): https://invent.kde.org/plasma/breeze/-/tree/master/colors
BREEZE_DARK = {
    "window": "#202326", "window_alt": "#292c30", "view": "#141618", "view_alt": "#1d1f22",
    "button": "#292c30", "header": "#2a2e32", "tooltip": "#292c30",
    "text": "#fcfcfc", "inactive": "#a1a9b1", "accent": "#3daee9", "link": "#1d99f3",
    "negative": "#da4453", "neutral": "#f67400", "positive": "#27ae60", "selected_text": "#fcfcfc",
}
BREEZE_LIGHT = {
    "window": "#eff0f1", "window_alt": "#e3e5e7", "view": "#ffffff", "view_alt": "#f7f7f7",
    "button": "#fcfcfc", "header": "#dee0e2", "tooltip": "#f7f7f7",
    "text": "#232629", "inactive": "#707d8a", "accent": "#3daee9", "link": "#2980b9",
    "negative": "#da4453", "neutral": "#f67400", "positive": "#27ae60", "selected_text": "#ffffff",
}
MODES = [("auto", "Seguir o sistema (KDE)"), ("dark", "Breeze Escuro"), ("light", "Breeze Claro")]

P = dict(BREEZE_DARK)
DARK = True
FONT = '"Noto Sans", "Segoe UI", "Cantarell", "Arial"'
FONT_SIZE = 10.0
MONO = '"Hack", "JetBrains Mono", "Noto Sans Mono", "DejaVu Sans Mono", monospace'

# nomes usados pelo restante do código (preenchidos por use())
BG = HEADER = PANEL = PANEL_ALT = INPUT = INPUT_BORDER = TEXT = MUTED = TITLE = ACCENT = ""
GREEN = WARN = ERROR = DISABLED = BORDER = ""


# ------------------------------------------------------------------ cores
def _hex(c):
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, round(x))) for x in c))


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Mistura a com b; t=0 dá a, t=1 dá b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ra, rb)])


def luma(c):
    r, g, b = _rgb(c)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def rgba(c, alpha):
    r, g, b = _rgb(c)
    return f"rgba({r},{g},{b},{alpha})"


def _kdeglobals_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "kdeglobals")


def kde_scheme(path=None):
    """Lê as cores e a fonte do esquema do KDE. Devolve None se não houver esquema."""
    path = path or _kdeglobals_path()
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            cp.read_file(f)
    except (OSError, configparser.Error):
        return None

    def col(sec, key):
        try:
            v = cp.get(sec, key)
        except (configparser.Error, KeyError):
            return None
        parts = [p.strip() for p in v.split(",")]
        if len(parts) < 3 or not all(p.isdigit() for p in parts[:3]):
            return None
        return _hex([int(p) for p in parts[:3]])

    win = col("Colors:Window", "BackgroundNormal")
    if not win:
        return None
    out = dict(BREEZE_DARK if luma(win) < 0.5 else BREEZE_LIGHT)
    pairs = {
        "window": ("Colors:Window", "BackgroundNormal"), "window_alt": ("Colors:Window", "BackgroundAlternate"),
        "view": ("Colors:View", "BackgroundNormal"), "view_alt": ("Colors:View", "BackgroundAlternate"),
        "button": ("Colors:Button", "BackgroundNormal"), "header": ("Colors:Header", "BackgroundNormal"),
        "tooltip": ("Colors:Tooltip", "BackgroundNormal"),
        "text": ("Colors:Window", "ForegroundNormal"), "inactive": ("Colors:Window", "ForegroundInactive"),
        "accent": ("Colors:Selection", "BackgroundNormal"), "link": ("Colors:View", "ForegroundLink"),
        "negative": ("Colors:View", "ForegroundNegative"), "neutral": ("Colors:View", "ForegroundNeutral"),
        "positive": ("Colors:View", "ForegroundPositive"), "selected_text": ("Colors:Selection", "ForegroundNormal"),
    }
    for k, (sec, key) in pairs.items():
        v = col(sec, key)
        if v:
            out[k] = v
    accent = col("General", "AccentColor")
    if accent:
        out["accent"] = accent
    try:
        font = cp.get("General", "font").split(",")
        out["_font"] = font[0].strip()
        out["_font_size"] = float(font[1])
    except (configparser.Error, KeyError, IndexError, ValueError):
        pass
    return out


def _system_prefers_dark():
    """Fora do KDE: segue GTK_THEME / o tema do GNOME quando dá para saber; senão, escuro."""
    gtk = os.environ.get("GTK_THEME", "")
    if gtk:
        return gtk.lower().endswith(":dark") or "dark" in gtk.lower()
    return True


def use(mode="auto", kdeglobals=None):
    """Escolhe a paleta: 'auto' (esquema do KDE), 'dark' ou 'light'."""
    global P, DARK, FONT, FONT_SIZE
    scheme = kde_scheme(kdeglobals) if mode == "auto" else None
    if scheme:
        P = scheme
    elif mode == "light" or (mode == "auto" and not _system_prefers_dark()):
        P = dict(BREEZE_LIGHT)
    else:
        P = dict(BREEZE_DARK)
    DARK = luma(P["window"]) < 0.5
    if P.get("_font"):
        FONT = f'"{P["_font"]}", "Noto Sans", "Segoe UI", "Arial"'
    if P.get("_font_size"):
        FONT_SIZE = max(8.0, min(16.0, P["_font_size"]))
    _derive()
    _ICON_CACHE.clear()
    return P


def _derive():
    global BG, HEADER, PANEL, PANEL_ALT, INPUT, INPUT_BORDER, TEXT, MUTED, TITLE, ACCENT
    global GREEN, WARN, ERROR, DISABLED, BORDER
    BG = P["window"]
    HEADER = P["header"]
    PANEL = P["view"]
    PANEL_ALT = P["view_alt"]
    INPUT = P["view"]
    TEXT = P["text"]
    MUTED = P["inactive"]
    TITLE = P["text"]
    ACCENT = P["accent"]
    GREEN = P["positive"]
    WARN = P["neutral"]
    ERROR = P["negative"]
    BORDER = mix(P["window"], P["text"], 0.2 if DARK else 0.25)
    INPUT_BORDER = BORDER
    DISABLED = mix(P["window"], P["text"], 0.4)


_derive()


# ------------------------------------------------------------------ ícones Breeze (embutidos, LGPL-3)
ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
_ICON_CACHE = {}


def _svg_bytes(path, color, mono=False):
    with open(path, encoding="utf-8") as f:
        svg = f.read()
    repl = {"Text": color, "Highlight": P["accent"], "NegativeText": P["negative"],
            "NeutralText": P["neutral"], "PositiveText": P["positive"], "Background": P["window"],
            "ButtonText": color, "ViewText": color}
    if mono:
        repl = {k: (P["window"] if k == "Background" else color) for k in repl}
    for cls, c in repl.items():
        svg = re.sub(r"(\.ColorScheme-%s\s*\{[^}]*?color:\s*)#[0-9a-fA-F]{3,8}" % cls, r"\g<1>" + c, svg)
    return svg.encode()


def _render(path, size, color, mono=False):
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    r = QSvgRenderer(QByteArray(_svg_bytes(path, color, mono)))
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    r.render(p)
    p.end()
    return pm


STATUS = {"dialog-positive": "ok", "data-success": "ok", "dialog-warning": "warn", "data-warning": "warn",
          "dialog-error": "error", "data-error": "error", "dialog-information": "info", "data-information": "info"}


def _status(kind, size):
    """Ícone de status no desenho do Breeze 6: círculo (ou triângulo, no aviso) com símbolo branco."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)
    color = {"ok": P["positive"], "warn": P["neutral"], "error": P["negative"], "info": P["accent"]}[kind]
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    if kind == "warn":
        path = QPainterPath()
        r = s * 0.08
        pts = [QPointF(s * 0.5, s * 0.06), QPointF(s * 0.97, s * 0.9), QPointF(s * 0.03, s * 0.9)]
        path.moveTo(pts[0])
        path.lineTo(pts[1])
        path.lineTo(pts[2])
        path.closeSubpath()
        p.setPen(QPen(QColor(color), r * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
    else:
        p.drawEllipse(QRectF(s * 0.03, s * 0.03, s * 0.94, s * 0.94))
    white = QColor("#ffffff")
    pen = QPen(white, max(1.5, s * 0.1), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if kind == "ok":
        p.drawPolyline([QPointF(s * 0.29, s * 0.52), QPointF(s * 0.44, s * 0.67), QPointF(s * 0.72, s * 0.36)])
    elif kind == "error":
        p.drawLine(QPointF(s * 0.34, s * 0.34), QPointF(s * 0.66, s * 0.66))
        p.drawLine(QPointF(s * 0.66, s * 0.34), QPointF(s * 0.34, s * 0.66))
    elif kind == "warn":
        p.drawLine(QPointF(s * 0.5, s * 0.36), QPointF(s * 0.5, s * 0.6))
        p.drawPoint(QPointF(s * 0.5, s * 0.76))
    else:
        p.drawLine(QPointF(s * 0.5, s * 0.46), QPointF(s * 0.5, s * 0.72))
        p.drawPoint(QPointF(s * 0.5, s * 0.29))
    p.end()
    return pm


def icon(name, color=None, mono=False):
    """Ícone Breeze recolorido com a cor do texto (como faz o KDE nos ícones monocromáticos).
    mono=True pinta também as partes coloridas (vermelho do fechar, etc.) com a cor do texto."""
    from PySide6.QtGui import QIcon
    if not name:
        return QIcon()
    key = (name, color, mono)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    ic = QIcon()
    if name in STATUS:
        for size in (16, 22, 32, 48):
            ic.addPixmap(_status(STATUS[name], size))
        _ICON_CACHE[key] = ic
        return ic
    normal = color or P["text"]
    for size, folder in ((16, "16"), (22, "22"), (32, "22"), (44, "22")):
        path = os.path.join(ICON_DIR, folder, name + ".svg")
        if not os.path.exists(path):
            path = os.path.join(ICON_DIR, "22", name + ".svg")
        if not os.path.exists(path):
            continue
        ic.addPixmap(_render(path, size, normal, mono), QIcon.Normal)
        ic.addPixmap(_render(path, size, DISABLED, mono), QIcon.Disabled)
        ic.addPixmap(_render(path, size, P["selected_text"], mono), QIcon.Selected)
    _ICON_CACHE[key] = ic
    return ic


def color_pixmap(name, size):
    """Ícones coloridos (pastas, discos) de icons/color, com a cor de destaque do esquema nas pastas."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap
    path = os.path.join(ICON_DIR, "color", name + ".svg")
    if not os.path.exists(path):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        return pm
    return _render(path, size, P["text"])


def pixmap(name, size, color=None):
    """Ícone em pixmap; os de status (dialog-*, data-*) são desenhados nas cores de status."""
    if name in STATUS:
        return _status(STATUS[name], size)
    for folder in ("22", "16"):
        path = os.path.join(ICON_DIR, folder, name + ".svg")
        if os.path.exists(path):
            return _render(path, size, color or P["text"])
    from PySide6.QtGui import QPixmap
    return QPixmap()


# ------------------------------------------------------------------ indicadores em PNG para o QSS
_PNGS = {}


def _png(kind, color):
    """Setas e marcas desenhadas em PNG (o QSS não desenha setas/checks sozinho)."""
    key = (kind, color)
    if key in _PNGS:
        return _PNGS[key]
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF
    s = 32
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 3.2 if kind != "check" else 4.2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if kind == "down":
        p.drawPolyline(QPolygonF([QPointF(8, 12), QPointF(16, 20), QPointF(24, 12)]))
    elif kind == "up":
        p.drawPolyline(QPolygonF([QPointF(8, 20), QPointF(16, 12), QPointF(24, 20)]))
    elif kind == "check":
        p.drawPolyline(QPolygonF([QPointF(8, 16.5), QPointF(13.5, 22), QPointF(24, 10)]))
    elif kind == "dot":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(16, 16), 7, 7)
    p.end()
    d = os.path.join(tempfile.gettempdir(), f"scopekit-{os.getuid()}")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{kind}-{color.strip('#')}.png")
    pm.save(path)
    _PNGS[key] = path
    return path


def palette():
    """QPalette equivalente, para o que o QSS não cobre (diálogos do Qt, menus de contexto…)."""
    from PySide6.QtGui import QColor, QPalette
    pal = QPalette()
    c = QColor
    for group in (QPalette.Active, QPalette.Inactive):
        pal.setColor(group, QPalette.Window, c(P["window"]))
        pal.setColor(group, QPalette.WindowText, c(P["text"]))
        pal.setColor(group, QPalette.Base, c(P["view"]))
        pal.setColor(group, QPalette.AlternateBase, c(P["view_alt"]))
        pal.setColor(group, QPalette.Text, c(P["text"]))
        pal.setColor(group, QPalette.Button, c(P["button"]))
        pal.setColor(group, QPalette.ButtonText, c(P["text"]))
        pal.setColor(group, QPalette.Highlight, c(P["accent"]))
        pal.setColor(group, QPalette.HighlightedText, c(P["selected_text"]))
        pal.setColor(group, QPalette.ToolTipBase, c(P["tooltip"]))
        pal.setColor(group, QPalette.ToolTipText, c(P["text"]))
        pal.setColor(group, QPalette.PlaceholderText, c(P["inactive"]))
        pal.setColor(group, QPalette.Link, c(P["link"]))
        pal.setColor(group, QPalette.Mid, c(BORDER))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, c(DISABLED))
    pal.setColor(QPalette.Disabled, QPalette.Base, c(P["window"]))
    pal.setColor(QPalette.Disabled, QPalette.Button, c(P["window"]))
    return pal


def apply(app, mode="auto"):
    """Aplica estilo, paleta e folha de estilo no QApplication."""
    use(mode)
    app.setStyle("Fusion")
    app.setPalette(palette())
    app.setStyleSheet(build_qss())


def build_qss():
    p = P
    w, v, t, a = p["window"], p["view"], p["text"], p["accent"]
    border = BORDER
    hover_bg = mix(p["button"], a, 0.18)
    sel_bg = mix(v, a, 0.35 if DARK else 0.25)
    sel_hover = mix(v, a, 0.15 if DARK else 0.10)
    sep = mix(w, t, 0.12 if DARK else 0.16)
    btn_bg = p["button"]
    btn_top = mix(btn_bg, "#ffffff", 0.03) if DARK else btn_bg
    groove = mix(w, t, 0.18 if DARK else 0.2)
    primary = mix(btn_bg, a, 0.35 if DARK else 0.22)
    primary_hover = mix(btn_bg, a, 0.45 if DARK else 0.32)
    neg_bg = mix(btn_bg, p["negative"], 0.22 if DARK else 0.14)
    down = _png("down", t)
    up = _png("up", t)
    check = _png("check", p["selected_text"])
    dot = _png("dot", p["selected_text"])
    radius = 5
    return f"""
* {{ font-family: {FONT}; font-size: {FONT_SIZE}pt; color: {t}; }}
QWidget {{ background: transparent; }}
QMainWindow, QDialog, QWidget#Root {{ background: {w}; }}
QToolTip {{ background: {p["tooltip"]}; color: {t}; border: 1px solid {border}; border-radius: 3px; padding: 4px 6px; }}
QLabel#Title {{ color: {t}; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Section {{ color: {t}; font-size: {FONT_SIZE + 1.5:.1f}pt; font-weight: 600; }}
QLabel#PageTitle {{ color: {t}; font-size: {FONT_SIZE + 3:.1f}pt; font-weight: 400; }}
QLabel#Key {{ color: {MUTED}; }}
QLabel#Val {{ color: {t}; }}
QLabel#AppName {{ color: {t}; font-size: {FONT_SIZE + 2:.1f}pt; font-weight: 600; }}
QLabel[link="true"] {{ color: {p["link"]}; }}

/* ---- barra de título da página (Header do Kirigami) ---- */
QWidget#Header {{ background: {p["header"]}; border-bottom: 1px solid {sep}; }}
QWidget#Toolbar {{ background: {w}; border-bottom: 1px solid {sep}; }}
QWidget#Sidebar {{ background: {w}; border-right: 1px solid {sep}; }}
QWidget#SideHead {{ background: {p["header"]}; border-bottom: 1px solid {sep}; border-right: 1px solid {sep}; }}
QFrame#VSep {{ background: {sep}; max-width: 1px; min-width: 1px; }}
QFrame#HSep {{ background: {sep}; max-height: 1px; min-height: 1px; }}
QWidget#Side {{ background: {w}; border-left: 1px solid {sep}; }}
QWidget#Card {{ background: {v}; border: 1px solid {sep}; border-radius: 6px; }}
QWidget#DlgFoot {{ background: {w}; border-top: 1px solid {sep}; }}

/* ---- mensagens em linha (KMessageWidget) ---- */
QWidget#Banner, QWidget#Banner[kind="warn"] {{ background: {rgba(p["neutral"], 0.2)}; border: 1px solid {p["neutral"]}; border-radius: {radius}px; }}
QWidget#Banner[kind="ok"] {{ background: {rgba(p["positive"], 0.2)}; border-color: {p["positive"]}; }}
QWidget#Banner[kind="error"] {{ background: {rgba(p["negative"], 0.2)}; border-color: {p["negative"]}; }}
QWidget#Banner[kind="info"] {{ background: {rgba(a, 0.2)}; border-color: {a}; }}
QWidget#Banner QLabel {{ background: transparent; border: none; color: {t}; }}
QLabel#BannerText {{ color: {t}; }}

/* ---- botões (Breeze) ---- */
QPushButton, QToolButton {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {btn_top}, stop:1 {btn_bg});
    color: {t}; border: 1px solid {border}; border-radius: {radius}px; min-height: 26px; padding: 2px 12px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {a}; background: {hover_bg}; }}
QPushButton:focus {{ border-color: {a}; }}
QPushButton:pressed, QToolButton:pressed, QToolButton:checked {{ background: {mix(btn_bg, a, 0.3)}; border-color: {a}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {DISABLED}; background: {mix(w, btn_bg, 0.5)}; border-color: {mix(w, border, 0.6)}; }}
QPushButton[kind="green"], QPushButton[kind="blue"], QPushButton[kind="primary"] {{ background: {primary}; border-color: {a}; }}
QPushButton[kind="green"]:hover, QPushButton[kind="blue"]:hover, QPushButton[kind="primary"]:hover {{ background: {primary_hover}; }}
QPushButton[kind="green"]:disabled, QPushButton[kind="blue"]:disabled, QPushButton[kind="primary"]:disabled {{
    background: {mix(w, btn_bg, 0.5)}; border-color: {mix(w, border, 0.6)}; color: {DISABLED}; }}
QPushButton[kind="danger"] {{ color: {p["negative"]}; }}
QPushButton[kind="danger"]:hover {{ background: {neg_bg}; border-color: {p["negative"]}; }}
QPushButton[kind="tool"] {{ background: transparent; border: 1px solid transparent; padding: 2px 8px; }}
QPushButton[kind="tool"]:hover {{ background: {rgba(a, 0.15)}; border-color: {rgba(a, 0.6)}; }}
QPushButton[kind="tool"]:pressed {{ background: {rgba(a, 0.3)}; }}
QPushButton[kind="tool"]:disabled {{ background: transparent; border-color: transparent; }}
QWidget#NavHighlight {{ background: {rgba(a, 0.28 if DARK else 0.2)}; border: 1px solid {a}; border-radius: {radius}px; }}
QPushButton[kind="nav"] {{ background: transparent; border: 1px solid transparent; text-align: left;
    padding: 0 10px; min-height: 36px; max-height: 36px; border-radius: 5px; }}
QPushButton[kind="nav"]:hover {{ background: {rgba(a, 0.15)}; border-color: {rgba(a, 0.4)}; }}
QPushButton[kind="nav"][active="true"], QPushButton[kind="nav"][active="true"]:hover {{ background: transparent; border-color: transparent; }}
QPushButton[kind="pill"] {{ background: transparent; border: 1px solid transparent; text-align: left;
    padding: 0 10px; min-height: 30px; max-height: 30px; border-radius: 4px; color: {p["positive"]}; }}
QPushButton[kind="pill"][state="warn"] {{ color: {p["neutral"]}; }}
QPushButton[kind="pill"][state="error"] {{ color: {p["negative"]}; }}
QPushButton[kind="pill"]:hover {{ background: {rgba(a, 0.15)}; border-color: {rgba(a, 0.4)}; }}
QPushButton[kind="big"] {{ min-height: 34px; }}
QPushButton:default {{ border-color: {a}; }}

/* ---- campos ---- */
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{ background: {v}; border: 1px solid {border};
    border-radius: {radius}px; padding: 3px 6px; min-height: 22px; selection-background-color: {a};
    selection-color: {p["selected_text"]}; color: {t}; }}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {{ border-color: {rgba(a, 0.7)}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {a}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {DISABLED}; background: {w}; }}
QLineEdit#BigUrl {{ min-height: 28px; padding: 3px 8px; }}
QLineEdit QToolButton {{ min-height: 0; padding: 0; margin: 0; border: none; background: transparent; }}
QComboBox {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {btn_top}, stop:1 {btn_bg}); padding-right: 22px; }}
QComboBox:editable {{ background: {v}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url({down}); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{ background: {v}; color: {t}; border: 1px solid {border}; padding: 2px;
    selection-background-color: {sel_bg}; selection-color: {t}; outline: none; }}
QSpinBox::up-button, QSpinBox::down-button {{ border: none; width: 18px; background: transparent; }}
QSpinBox::up-arrow {{ image: url({up}); width: 9px; height: 9px; }}
QSpinBox::down-arrow {{ image: url({down}); width: 9px; height: 9px; }}
QPlainTextEdit#Console {{ font-family: {MONO}; font-size: {FONT_SIZE - 1:.1f}pt; background: {v}; color: {t}; }}

QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator, QTreeWidget::indicator {{ width: 16px; height: 16px;
    background: {v}; border: 1px solid {border}; border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover, QTreeWidget::indicator:hover {{ border-color: {a}; }}
QCheckBox::indicator:checked, QTreeWidget::indicator:checked {{ background: {a}; border-color: {a}; image: url({check}); }}
QRadioButton::indicator:checked {{ background: {a}; border-color: {a}; image: url({dot}); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {w}; border-color: {mix(w, border, 0.6)}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {DISABLED}; }}

/* ---- listas e tabelas ---- */
QTreeWidget, QTableWidget, QListWidget {{ background: {v}; alternate-background-color: {p["view_alt"]};
    border: none; outline: none; }}
QTreeWidget#Framed {{ border: 1px solid {border}; border-radius: {radius}px; }}
QListWidget#Cards {{ background: {v}; border: none; padding: 4px 0; }}
QListWidget#Cards::item, QListWidget#Cards::item:hover, QListWidget#Cards::item:selected {{
    background: transparent; border: none; padding: 0; margin: 0; }}
QListWidget#Places {{ border: 1px solid {border}; border-radius: {radius}px; padding: 4px; }}
QListWidget#Places::item {{ border-radius: {radius}px; padding: 0; margin: 1px 0; }}
QListWidget#Places::item:hover {{ background: {sel_hover}; }}
QListWidget#Places::item:selected {{ background: {mix(v, a, 0.22)}; border: 1px solid {a}; }}
QWidget#Hero {{ background: {w}; border-bottom: 1px solid {sep}; }}
QLabel#RowTitle {{ font-size: {FONT_SIZE + 0.5:.1f}pt; }}
QLabel#Chip {{ color: {MUTED}; background: {rgba(t, 0.07)}; border-radius: 4px; padding: 1px 6px; }}
QTreeWidget::item, QTableWidget::item, QListWidget::item {{ padding: 3px 2px; min-height: 26px; border: none; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {sel_hover}; }}
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {{
    background: {sel_bg}; color: {t}; }}
QHeaderView {{ background: {w}; }}
QHeaderView::section {{ background: {w}; color: {t}; border: none; border-bottom: 1px solid {sep};
    border-right: 1px solid {sep}; padding: 5px 8px; }}
QHeaderView::section:hover {{ background: {hover_bg}; }}

QProgressBar {{ background: {groove}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px;
    text-align: center; color: transparent; }}
QProgressBar::chunk {{ border-radius: 3px; background: {a}; }}
QProgressBar[state="done"]::chunk {{ background: {p["positive"]}; }}
QProgressBar[state="error"]::chunk {{ background: {p["negative"]}; }}
QProgressBar[state="paused"]::chunk {{ background: {MUTED}; }}

QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {mix(w, t, 0.3)}; border-radius: 3px; min-height: 30px; margin: 3px; }}
QScrollBar::handle:vertical:hover {{ background: {a}; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {mix(w, t, 0.3)}; border-radius: 3px; min-width: 30px; margin: 3px; }}
QScrollBar::handle:horizontal:hover {{ background: {a}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollArea {{ border: none; }}

QMenu {{ background: {w}; border: 1px solid {border}; border-radius: 5px; padding: 4px; }}
QMenu::item {{ padding: 5px 24px 5px 8px; color: {t}; border-radius: 3px; border: 1px solid transparent; }}
QMenu::item:selected {{ background: {rgba(a, 0.25)}; border-color: {a}; }}
QMenu::icon {{ padding-left: 6px; }}
QMenu::separator {{ height: 1px; background: {sep}; margin: 4px 6px; }}
QStatusBar {{ background: {w}; color: {MUTED}; border-top: 1px solid {sep}; }}
QStatusBar QLabel {{ color: {MUTED}; padding: 0 4px; }}
QStatusBar::item {{ border: none; }}
QSplitter::handle {{ background: {sep}; }}
"""
