"""Animações no estilo do Plasma 6 (Kirigami): durações curtas, curva OutCubic e a velocidade definida em
Configurações do Sistema › Geral › Velocidade das animações (AnimationDurationFactor no kdeglobals; 0 desliga).
"""
import configparser
import math
import os

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QParallelAnimationGroup, QPoint,
                            QPropertyAnimation, QRectF, QTimer, QVariantAnimation, Qt, Property, Signal)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QProgressBar, QStackedWidget, QWidget

# Kirigami.Units (ms)
VERY_SHORT, SHORT, LONG, VERY_LONG = 50, 100, 200, 400

_FACTOR = None
_ENABLED = True


def kde_factor(path=None):
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        with open(path or os.path.join(base, "kdeglobals"), encoding="utf-8", errors="replace") as f:
            cp.read_file(f)
        return max(0.0, min(8.0, float(cp.get("KDE", "AnimationDurationFactor"))))
    except (OSError, configparser.Error, ValueError, KeyError):
        return 1.0


def set_enabled(on, path=None):
    global _ENABLED, _FACTOR
    _ENABLED = bool(on)
    _FACTOR = kde_factor(path)


def factor():
    global _FACTOR
    if _FACTOR is None:
        _FACTOR = kde_factor()
    return _FACTOR if _ENABLED else 0.0


def enabled():
    return factor() > 0


def ms(base):
    return int(base * factor())


def _anim(target, prop, start, end, duration, curve=QEasingCurve.OutCubic):
    a = QPropertyAnimation(target, prop, target)
    a.setDuration(duration)
    a.setStartValue(start)
    a.setEndValue(end)
    a.setEasingCurve(curve)
    return a


class SlidingStack(QStackedWidget):
    """Troca de página como no Plasma 6: a página antiga esmaece enquanto a nova sobe alguns pixels."""

    def set_page(self, w):
        old = self.currentWidget()
        if old is w or old is None or not enabled() or not self.isVisible():
            self.setCurrentWidget(w)
            return
        overlay = QLabel(self)
        overlay.setPixmap(old.grab())
        overlay.setGeometry(old.geometry())
        self.setCurrentWidget(w)
        overlay.show()
        overlay.raise_()
        eff = QGraphicsOpacityEffect(overlay)
        overlay.setGraphicsEffect(eff)
        g = w.geometry()
        grp = QParallelAnimationGroup(self)
        grp.addAnimation(_anim(eff, b"opacity", 1.0, 0.0, ms(LONG)))
        grp.addAnimation(_anim(w, b"pos", g.topLeft() + QPoint(0, 18), g.topLeft(), ms(LONG + SHORT)))

        def done():
            overlay.deleteLater()
            w.setGeometry(g)
        grp.finished.connect(done)
        grp.start(QParallelAnimationGroup.DeleteWhenStopped)
        self._grp = grp


class Highlight(QWidget):
    """Destaque que desliza até o item escolhido, como nas listas do Kirigami (barra lateral)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("NavHighlight")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._target = None
        self._a = None
        parent.installEventFilter(self)
        self.hide()

    def move_to(self, w, animate=True):
        self._target = w
        r = w.geometry()
        if not self.isVisible() or not animate or not enabled():
            self.setGeometry(r)
            self.show()
            self.lower()
            return
        if self._a:
            self._a.stop()
        self._a = _anim(self, b"geometry", self.geometry(), r, ms(LONG + SHORT))
        self._a.start()

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest) and self._target is not None:
            QTimer.singleShot(0, lambda: self._target and self.setGeometry(self._target.geometry()))
        return False


def reveal(w, show=True, after=None):
    """Mostra/esconde abrindo a altura e esmaecendo (KMessageWidget.animatedShow)."""
    if not enabled() or not w.parentWidget() or not w.parentWidget().isVisible():
        w.setVisible(show)
        w.setMaximumHeight(16777215)
        if after:
            after()
        return
    if show == w.isVisible() and not getattr(w, "_revealing", False):
        return
    w._revealing = True
    w.setMaximumHeight(0 if show else w.height())
    w.setVisible(True)
    h = w.sizeHint().height()
    a = _anim(w, b"maximumHeight", 0 if show else w.height(), h if show else 0, ms(LONG))

    def done():
        w._revealing = False
        w.setMaximumHeight(16777215)
        if not show:
            w.hide()
        if after:
            after()
    a.finished.connect(done)
    a.start(QPropertyAnimation.DeleteWhenStopped)
    w._reveal_anim = a


def fade_in(w, start=0.0, duration=None):
    """Esmaece um widget para dentro (conteúdo novo de um painel)."""
    if not enabled():
        return
    eff = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(eff)
    a = _anim(eff, b"opacity", start, 1.0, duration or ms(LONG))
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    a.start(QPropertyAnimation.DeleteWhenStopped)
    w._fade_anim = a


def window_fade_in(win):
    if not enabled():
        return
    win.setWindowOpacity(0.0)
    a = _anim(win, b"windowOpacity", 0.0, 1.0, ms(LONG))
    a.start(QPropertyAnimation.DeleteWhenStopped)
    win._fade_anim = a


class SmoothProgress(QProgressBar):
    """Barra de progresso que anda suavemente até o valor novo (como a ProgressBar do Plasma)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRange(0, 1000)
        self.setTextVisible(False)
        self._a = None

    def set_smooth(self, value):
        value = int(value)
        if not enabled() or not self.isVisible() or value < self.value() or abs(value - self.value()) < 2:
            if self._a:
                self._a.stop()
            self.setValue(value)
            return
        if self._a:
            self._a.stop()
        self._a = _anim(self, b"value", self.value(), value, ms(VERY_LONG), QEasingCurve.OutQuad)
        self._a.start()


class BusyIndicator(QWidget):
    """Indicador de ocupado do Plasma: arco girando na cor de destaque."""

    def __init__(self, size=22, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._angle = 0.0
        self._a = QVariantAnimation(self)
        self._a.setStartValue(0.0)
        self._a.setEndValue(360.0)
        self._a.setDuration(1000)
        self._a.setLoopCount(-1)
        self._a.valueChanged.connect(self._tick)
        self.hide()

    def _tick(self, v):
        self._angle = v
        self.update()

    def start(self):
        self.show()
        self._a.start()

    def stop(self):
        self._a.stop()
        self.hide()

    def paintEvent(self, _):
        from . import theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        w = max(2.0, s / 9)
        r = QRectF(w, w, s - 2 * w, s - 2 * w)
        p.setPen(QPen(QColor(theme.mix(theme.BG, theme.TEXT, 0.15)), w))
        p.drawEllipse(r)
        pen = QPen(QColor(theme.ACCENT), w)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        # arco que cresce e encolhe enquanto gira
        span = 90 + 120 * (0.5 + 0.5 * math.sin(math.radians(self._angle * 2)))
        p.drawArc(r, int(-self._angle * 16), int(span * 16))


class HoverFader(QObject):
    """Anima um nível de 0 a 1 quando o mouse entra/sai (fundo de destaque que aparece suave)."""
    changed = Signal()

    def __init__(self, widget):
        super().__init__(widget)
        self._level = 0.0
        self._a = QPropertyAnimation(self, b"level", self)
        self._a.setEasingCurve(QEasingCurve.OutCubic)
        widget.installEventFilter(self)
        widget.setAttribute(Qt.WA_Hover, True)
        self.w = widget

    def _get(self):
        return self._level

    def _set(self, v):
        self._level = v
        self.w.update()
        self.changed.emit()

    level = Property(float, _get, _set)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Enter:
            self._go(1.0)
        elif ev.type() == QEvent.Leave:
            self._go(0.0)
        return False

    def _go(self, v):
        if not enabled():
            self._set(v)
            return
        self._a.stop()
        self._a.setDuration(ms(SHORT + 50))
        self._a.setStartValue(self._level)
        self._a.setEndValue(v)
        self._a.start()


def grow_in(list_widget, item, height):
    """Item novo da lista abre a altura aos poucos (transição de inserção do Kirigami)."""
    from PySide6.QtCore import QSize
    if not enabled() or not list_widget.isVisible():
        item.setSizeHint(QSize(0, height))
        return
    a = QVariantAnimation(list_widget)
    a.setStartValue(0)
    a.setEndValue(height)
    a.setDuration(ms(LONG + SHORT))
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.valueChanged.connect(lambda v: item.setSizeHint(QSize(0, int(v))))
    a.start(QVariantAnimation.DeleteWhenStopped)



