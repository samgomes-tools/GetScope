"""Opções de ícone do GetScope, desenhadas no estilo dos ícones de apps do Plasma 6 (Breeze):
formas simples, cores chapadas com gradiente suave, cantos arredondados e uma sombra leve."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient

DEFAULT = "classico"


def _shadow(p, s, rect, radius):
    """Sombra suave sob a base (só aparece bem em tamanhos grandes)."""
    for i, a in ((3, 18), (2, 26), (1, 34)):
        r = QRectF(rect).adjusted(-i * s / 256, i * s / 128, i * s / 256, i * s / 96)
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        p.fillPath(path, QColor(0, 0, 0, a))


def _base(p, s, top, bottom, circle=False, border=None):
    rect = QRectF(s * 0.06, s * 0.05, s * 0.88, s * 0.88)
    radius = s * 0.44 if circle else s * 0.19
    if s >= 48:
        _shadow(p, s, rect, radius)
    g = QLinearGradient(0, rect.top(), 0, rect.bottom())
    g.setColorAt(0, QColor(top))
    g.setColorAt(1, QColor(bottom))
    path = QPainterPath()
    if circle:
        path.addEllipse(rect)
    else:
        path.addRoundedRect(rect, radius, radius)
    p.fillPath(path, g)
    # brilho discreto na metade de cima, como nos ícones Breeze
    hl = QLinearGradient(0, rect.top(), 0, rect.center().y())
    hl.setColorAt(0, QColor(255, 255, 255, 38))
    hl.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, hl)
    if border:
        p.setPen(QPen(QColor(border), max(1.0, s / 128)))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    return rect


def _arrow(p, s, cx, top, w, h, color, stem=0.36):
    """Seta de download: haste + ponta."""
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    sw = w * stem
    head = h * 0.52
    p.drawRoundedRect(QRectF(cx - sw / 2, top, sw, h - head + s * 0.01), s * 0.012, s * 0.012)
    p.drawPolygon(QPolygonF([QPointF(cx - w / 2, top + h - head), QPointF(cx + w / 2, top + h - head),
                             QPointF(cx, top + h)]))


def _tray(p, s, cx, y, w, color):
    """Bandeja embaixo da seta (o 'salvar no computador')."""
    pen = QPen(QColor(color), s * 0.045, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    h = s * 0.07
    p.drawPolyline(QPolygonF([QPointF(cx - w / 2, y - h), QPointF(cx - w / 2, y), QPointF(cx + w / 2, y),
                              QPointF(cx + w / 2, y - h)]))


def _play(p, cx, cy, r, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(cx - r * 0.55, cy - r), QPointF(cx - r * 0.55, cy + r),
                             QPointF(cx + r, cy)]))


# ---------------------------------------------------------------- opções
def classico(p, s):
    """O ícone atual: tela com play e seta verde (igual ao das versões 1.0 e 1.1)."""
    g = QLinearGradient(0, 0, 0, s)
    g.setColorAt(0, QColor("#3daee9"))
    g.setColorAt(1, QColor("#1d99f3"))
    path = QPainterPath()
    path.addRoundedRect(QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92), s * 0.2, s * 0.2)
    p.fillPath(path, g)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(35, 38, 41, 70))
    p.drawRoundedRect(QRectF(s * 0.18, s * 0.2, s * 0.64, s * 0.42), s * 0.06, s * 0.06)
    p.setBrush(QColor("#ffffff"))
    p.drawPolygon(QPolygonF([QPointF(s * 0.45, s * 0.29), QPointF(s * 0.45, s * 0.53), QPointF(s * 0.6, s * 0.41)]))
    p.setBrush(QColor("#27ae60"))
    p.drawRect(QRectF(s * 0.45, s * 0.6, s * 0.1, s * 0.12))
    p.drawPolygon(QPolygonF([QPointF(s * 0.34, s * 0.7), QPointF(s * 0.66, s * 0.7), QPointF(s * 0.5, s * 0.84)]))


def nuvem(p, s):
    """Nuvem branca com seta de download saindo dela."""
    _base(p, s, "#1abc9c", "#16a085")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#fcfcfc"))
    path = QPainterPath()
    path.addEllipse(QRectF(s * 0.16, s * 0.32, s * 0.28, s * 0.28))
    path.addEllipse(QRectF(s * 0.3, s * 0.17, s * 0.38, s * 0.38))
    path.addEllipse(QRectF(s * 0.54, s * 0.3, s * 0.3, s * 0.3))
    path.addRoundedRect(QRectF(s * 0.24, s * 0.42, s * 0.52, s * 0.18), s * 0.09, s * 0.09)
    p.drawPath(path.simplified())
    # seta com contorno da cor do fundo, para "recortar" a nuvem
    cx, top, w, h = s * 0.5, s * 0.36, s * 0.3, s * 0.44
    sw, head = w * 0.36, h * 0.5
    arrow = QPainterPath()
    arrow.addRect(QRectF(cx - sw / 2, top, sw, h - head + s * 0.01))
    arrow.addPolygon(QPolygonF([QPointF(cx - w / 2, top + h - head), QPointF(cx + w / 2, top + h - head),
                                QPointF(cx, top + h)]))
    arrow = arrow.simplified()
    p.setPen(QPen(QColor("#17a589"), s * 0.05, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#fcfcfc"))
    p.drawPath(arrow)
    p.setPen(Qt.NoPen)
    p.drawPath(arrow)


def mira(p, s):
    """Lente de mira (o 'Scope' do nome) com a seta dentro."""
    _base(p, s, "#3b4045", "#232629")
    c = QPointF(s * 0.5, s * 0.47)
    r = s * 0.27
    glow = QRadialGradient(c, r)
    glow.setColorAt(0, QColor(61, 174, 233, 90))
    glow.setColorAt(1, QColor(61, 174, 233, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(glow)
    p.drawEllipse(c, r, r)
    pen = QPen(QColor("#3daee9"), s * 0.05)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(c, r, r)
    pen.setWidthF(s * 0.035)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        p.drawLine(QPointF(c.x() + dx * r * 1.12, c.y() + dy * r * 1.12),
                   QPointF(c.x() + dx * r * 1.38, c.y() + dy * r * 1.38))
    _arrow(p, s, c.x(), c.y() - r * 0.6, r * 0.95, r * 1.25, "#fcfcfc", stem=0.34)


def play(p, s):
    """Botão de play redondo vermelho com selo verde de download."""
    _base(p, s, "#ed5565", "#da4453", circle=True)
    _play(p, s * 0.52, s * 0.47, s * 0.2, "#ffffff")
    c = QPointF(s * 0.74, s * 0.73)
    r = s * 0.17
    p.setPen(QPen(QColor("#fcfcfc"), s * 0.03))
    p.setBrush(QColor("#27ae60"))
    p.drawEllipse(c, r, r)
    _arrow(p, s, c.x(), c.y() - r * 0.6, r * 0.95, r * 1.15, "#ffffff", stem=0.36)


def filme(p, s):
    """Quadro de filme com furos e seta de download."""
    _base(p, s, "#9b59b6", "#8e44ad")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#fcfcfc"))
    frame = QRectF(s * 0.2, s * 0.2, s * 0.6, s * 0.56)
    path = QPainterPath()
    path.addRoundedRect(frame, s * 0.05, s * 0.05)
    holes = QPainterPath()
    for i in range(4):
        x = frame.left() + s * 0.065 + i * s * 0.135
        holes.addRoundedRect(QRectF(x, frame.top() + s * 0.035, s * 0.07, s * 0.055), s * 0.012, s * 0.012)
        holes.addRoundedRect(QRectF(x, frame.bottom() - s * 0.09, s * 0.07, s * 0.055), s * 0.012, s * 0.012)
    p.drawPath(path.subtracted(holes))
    p.setBrush(QColor("#8e44ad"))
    p.drawRect(QRectF(frame.left(), frame.top() + s * 0.12, frame.width(), frame.height() - s * 0.24))
    _arrow(p, s, s * 0.5, s * 0.35, s * 0.24, s * 0.27, "#fcfcfc", stem=0.36)


def onda(p, s):
    """Vídeo e áudio: play e ondas sonoras sobre laranja, com bandeja de download."""
    _base(p, s, "#fdbc4b", "#f67400")
    _play(p, s * 0.36, s * 0.42, s * 0.14, "#ffffff")
    pen = QPen(QColor("#ffffff"), s * 0.05, Qt.SolidLine, Qt.RoundCap)
    p.setPen(pen)
    for i, h in enumerate((0.1, 0.22, 0.15)):
        x = s * (0.58 + i * 0.09)
        p.drawLine(QPointF(x, s * 0.42 - s * h / 2), QPointF(x, s * 0.42 + s * h / 2))
    _arrow(p, s, s * 0.5, s * 0.56, s * 0.2, s * 0.17, "#ffffff", stem=0.36)
    _tray(p, s, s * 0.5, s * 0.8, s * 0.36, "#ffffff")


def papel(p, s):
    """Versão clara, como os ícones de 'papel' do Breeze: tela azul e seta verde sobre fundo claro."""
    _base(p, s, "#fcfcfc", "#e3e5e7", border="#bdc3c7")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3daee9"))
    p.drawRoundedRect(QRectF(s * 0.2, s * 0.2, s * 0.6, s * 0.38), s * 0.05, s * 0.05)
    _play(p, s * 0.515, s * 0.39, s * 0.1, "#ffffff")
    _arrow(p, s, s * 0.5, s * 0.6, s * 0.24, s * 0.16, "#27ae60", stem=0.34)
    _tray(p, s, s * 0.5, s * 0.84, s * 0.4, "#31363b")


STYLES = {
    "classico": ("Clássico", classico),
    "nuvem": ("Nuvem", nuvem),
    "mira": ("Mira", mira),
    "play": ("Play", play),
    "filme": ("Filme", filme),
    "onda": ("Vídeo e áudio", onda),
    "papel": ("Papel (claro)", papel),
}

_current = DEFAULT


def set_current(name):
    global _current
    _current = name if name in STYLES else DEFAULT


def current():
    return _current


def paint(p, size, name=None):
    p.setRenderHint(QPainter.Antialiasing)
    STYLES.get(name or _current, STYLES[DEFAULT])[1](p, float(size))


def pixmap(size, name=None):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint(p, size, name)
    p.end()
    return pm
