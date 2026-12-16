"""Widgets de apoio: logo, miniaturas, linhas chave/valor e cartões."""
from PySide6.QtCore import QPointF, QRectF, Qt, QThreadPool
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from scopekit import theme

from ..core.jobs import FetchWorker

_THUMBS = {}


_DARK = "#232629"


def _logo_stripes(p, s, x0, y0, w, h, flip=False):
    """Listras diagonais pretas sobre a faixa branca da claquete."""
    p.setBrush(QColor(_DARK))
    step = s * 0.12
    x = x0 - step
    while x < x0 + w + step:
        if flip:
            pts = [QPointF(x, y0), QPointF(x + step * 0.5, y0), QPointF(x + step * 0.5 - h * 0.6, y0 + h),
                   QPointF(x - h * 0.6, y0 + h)]
        else:
            pts = [QPointF(x + h * 0.6, y0), QPointF(x + step * 0.5 + h * 0.6, y0), QPointF(x + step * 0.5, y0 + h),
                   QPointF(x, y0 + h)]
        p.drawPolygon(QPolygonF(pts))
        x += step


def paint_logo(p, size):
    """Logo do GetScope no estilo dos ícones de apps do Plasma 6: claquete de cinema com a seta verde de
    download, sobre um quadrado arredondado azul."""
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)
    base = QRectF(s * 0.06, s * 0.05, s * 0.88, s * 0.88)
    radius = s * 0.19
    if s >= 48:  # sombra suave, só onde aparece
        for i, a in ((3, 18), (2, 26), (1, 34)):
            path = QPainterPath()
            path.addRoundedRect(base.adjusted(-i * s / 256, i * s / 128, i * s / 256, i * s / 96), radius, radius)
            p.fillPath(path, QColor(0, 0, 0, a))
    path = QPainterPath()
    path.addRoundedRect(base, radius, radius)
    g = QLinearGradient(0, base.top(), 0, base.bottom())
    g.setColorAt(0, QColor("#3daee9"))
    g.setColorAt(1, QColor("#1d82d6"))
    p.fillPath(path, g)
    hl = QLinearGradient(0, base.top(), 0, base.center().y())
    hl.setColorAt(0, QColor(255, 255, 255, 38))
    hl.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, hl)
    # corpo da claquete
    body = QRectF(s * 0.2, s * 0.4, s * 0.6, s * 0.38)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(_DARK))
    p.drawRoundedRect(body, s * 0.05, s * 0.05)
    # faixa listrada no topo do corpo
    band = QRectF(body.left(), body.top(), body.width(), s * 0.09)
    bp = QPainterPath()
    bp.addRoundedRect(band, s * 0.03, s * 0.03)
    p.save()
    p.setClipPath(bp)
    p.fillRect(band, QColor("#fcfcfc"))
    _logo_stripes(p, s, band.left(), band.top(), band.width(), band.height())
    p.restore()
    # tampa inclinada
    p.save()
    p.translate(body.left(), body.top() - s * 0.015)
    p.rotate(-14)
    lid = QRectF(0, -s * 0.09, body.width(), s * 0.09)
    lp = QPainterPath()
    lp.addRoundedRect(lid, s * 0.03, s * 0.03)
    p.fillPath(lp, QColor("#fcfcfc"))
    p.setClipPath(lp)
    _logo_stripes(p, s, 0, -s * 0.09, body.width(), s * 0.09, flip=True)
    p.restore()
    # seta de download
    cx, top, w, h = s * 0.5, s * 0.5, s * 0.22, s * 0.24
    sw, head = w * 0.36, h * 0.52
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2ecc71"))
    p.drawRoundedRect(QRectF(cx - sw / 2, top, sw, h - head + s * 0.01), s * 0.012, s * 0.012)
    p.drawPolygon(QPolygonF([QPointF(cx - w / 2, top + h - head), QPointF(cx + w / 2, top + h - head),
                             QPointF(cx, top + h)]))


def logo_pixmap(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint_logo(p, size)
    p.end()
    return pm


def app_icon():
    ic = QIcon()
    for s in (16, 22, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(logo_pixmap(s))
    return ic


def placeholder_thumb(w, h, text="▶"):
    pm = QPixmap(w, h)
    pm.fill(QColor(theme.PANEL))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor(theme.mix(theme.PANEL, theme.ACCENT, 0.18)))
    g.setColorAt(1, QColor(theme.PANEL))
    p.fillRect(0, 0, w, h, g)
    p.setPen(QColor(theme.MUTED))
    f = p.font()
    f.setPointSizeF(max(10, h / 5))
    p.setFont(f)
    p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, text)
    p.end()
    return pm


def cover(pm, w, h):
    """Redimensiona preenchendo (corta as bordas), como object-fit: cover."""
    sc = pm.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x = (sc.width() - w) // 2
    y = (sc.height() - h) // 2
    return sc.copy(x, y, w, h)


def rounded(pm, radius):
    """Recorta o pixmap com cantos arredondados."""
    if radius <= 0:
        return pm
    out = QPixmap(pm.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, pm.width(), pm.height()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


class Thumb(QLabel):
    """Miniatura carregada em segundo plano, com cache e cantos arredondados."""

    def __init__(self, w, h, parent=None, radius=6):
        super().__init__(parent)
        self.w, self.h = w, h
        self.radius = radius
        self.setFixedSize(w, h)
        self._url = None
        self._set(placeholder_thumb(w, h))

    def _set(self, pm):
        self.setPixmap(rounded(pm, self.radius))

    def load(self, url, fallback="▶"):
        self._url = url
        if not url:
            self._set(placeholder_thumb(self.w, self.h, fallback))
            return
        if url in _THUMBS:
            self._apply(url, _THUMBS[url])
            return
        self._set(placeholder_thumb(self.w, self.h, "…"))
        wk = FetchWorker(url)
        wk.sig.done.connect(self._fetched)
        QThreadPool.globalInstance().start(wk)

    def _fetched(self, url, data):
        pm = QPixmap()
        if data and pm.loadFromData(data):
            _THUMBS[url] = pm
        else:
            _THUMBS[url] = None
        if url == self._url:
            self._apply(url, _THUMBS[url])

    def _apply(self, url, pm):
        if pm is None or pm.isNull():
            self._set(placeholder_thumb(self.w, self.h))
        else:
            self._set(cover(pm, self.w, self.h))


class KeyVal(QWidget):
    """Grade de pares chave (cinza) / valor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(1, 1)
        self.rows = {}

    def set(self, key, value, color=None):
        if key not in self.rows:
            k = QLabel(key)
            k.setObjectName("Key")
            v = QLabel()
            v.setObjectName("Val")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            r = len(self.rows)
            self.grid.addWidget(k, r, 0, Qt.AlignTop)
            self.grid.addWidget(v, r, 1)
            self.rows[key] = (k, v)
        k, v = self.rows[key]
        v.setText(str(value) if value not in (None, "") else "—")
        v.setStyleSheet(f"color:{color};" if color else "")
        k.setVisible(True)
        v.setVisible(True)

    def hide_row(self, key):
        if key in self.rows:
            for w in self.rows[key]:
                w.setVisible(False)


def card(title=None):
    """Cartão no estilo FormCard do Kirigami (fundo de lista, borda e cantos arredondados).
    O título, se houver, fica acima do cartão, como nas Configurações do Sistema do Plasma."""
    w = QWidget()
    w.setObjectName("Card")
    w.setAttribute(Qt.WA_StyledBackground, True)
    lay = QVBoxLayout(w)
    lay.setContentsMargins(16, 12, 16, 14)
    lay.setSpacing(10)
    if not title:
        return w, lay
    outer = QWidget()
    ol = QVBoxLayout(outer)
    ol.setContentsMargins(0, 0, 0, 0)
    ol.setSpacing(6)
    t = QLabel(title)
    t.setObjectName("Section")
    ol.addWidget(t)
    ol.addWidget(w)
    return outer, lay


def status_dot(state, size=32):
    """Ícone de status do Breeze (dialog-positive, dialog-warning…)."""
    name = {"ok": "dialog-positive", "warn": "dialog-warning", "error": "dialog-error",
            "info": "dialog-information"}[state]
    lb = QLabel()
    lb.setPixmap(theme.pixmap(name, size))
    lb.setFixedSize(size, size)
    return lb


def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, int):
            lay.addSpacing(it)
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


def centered_scroll(max_width=920, margins=(18, 16, 18, 16), spacing=14):
    """Área rolável com uma coluna centralizada de largura máxima, como as páginas das
    Configurações do Sistema do Plasma 6. Devolve (scroll, layout da coluna)."""
    from PySide6.QtWidgets import QLayout, QScrollArea
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner = QWidget()
    hl = QHBoxLayout(inner)
    hl.setContentsMargins(*margins)
    hl.setSpacing(0)
    col = QWidget()
    col.setMaximumWidth(max_width)
    vl = QVBoxLayout(col)
    vl.setContentsMargins(0, 0, 0, 0)
    vl.setSpacing(spacing)
    vl.setSizeConstraint(QLayout.SetMinimumSize)
    hl.addStretch(1)
    hl.addWidget(col, 100)
    hl.addStretch(1)
    sc.setWidget(inner)
    return sc, vl
