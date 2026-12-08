"""Componentes reutilizáveis dos apps *Scope, no padrão visual do KDE (Breeze)."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout,
                               QWidget)

from . import theme


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def set_prop(w, name, value):
    w.setProperty(name, value)
    repolish(w)


def btn(text, kind=None, slot=None, tip=None, parent=None, icon=None):
    """Botão. kind: None (normal), 'primary', 'danger', 'tool' (plano), 'nav' (barra lateral)."""
    b = QPushButton(text, parent)
    if kind:
        b.setProperty("kind", kind)
    if icon:
        set_icon(b, icon)
    if slot:
        b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    return b


def set_icon(b, name, size=16, mono=False):
    b.setIcon(theme.icon(name, mono=mono))
    b.setIconSize(QSize(size, size))


def vsep(height=22):
    f = QFrame()
    f.setObjectName("VSep")
    f.setFixedWidth(1)
    f.setFixedHeight(height)
    return f


def hsep():
    f = QFrame()
    f.setObjectName("HSep")
    f.setFixedHeight(1)
    return f


def label(text="", obj=None, wrap=False, size=None, bold=False, color=None):
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    if wrap:
        lb.setWordWrap(True)
    css = []
    if size:
        css.append(f"font-size: {size}pt;")
    if bold:
        css.append("font-weight: 600;")
    if color:
        css.append(f"color: {color};")
    if css:
        lb.setStyleSheet(" ".join(css))
    return lb


def icon_label(name, size):
    lb = QLabel()
    lb.setPixmap(theme.pixmap(name, size))
    lb.setFixedSize(size, size)
    return lb


def clear_layout(layout):
    """Remove widgets antigos sem deixá-los sobrepostos por um instante."""
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif it.layout() is not None:
            clear_layout(it.layout())


STATUS_ICONS = {"info": "dialog-information", "warn": "dialog-warning", "error": "dialog-error",
                "ok": "dialog-positive"}


class MessageBar(QWidget):
    """Mensagem em linha, como o KMessageWidget do KDE: ícone, texto, botão de ação e fechar."""

    def __init__(self, text="", kind="warn", closable=True, parent=None):
        super().__init__(parent)
        self.setObjectName("Banner")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 6, 6)
        lay.setSpacing(10)
        self.ic = QLabel()
        self.ic.setFixedSize(22, 22)
        lay.addWidget(self.ic, 0, Qt.AlignVCenter)
        self.text = QLabel(text)
        self.text.setObjectName("BannerText")
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.text, 1)
        self.button = btn("", None)
        self.button.hide()
        lay.addWidget(self.button)
        self._action = None
        self.button.clicked.connect(lambda: self._action and self._action())
        self.close_btn = None
        if closable:
            self.close_btn = btn("", "tool", self.hide, "Fechar")
            set_icon(self.close_btn, "window-close", mono=True)
            self.close_btn.setFixedSize(28, 28)
            lay.addWidget(self.close_btn)
        self.set_kind(kind)

    def set_kind(self, kind):
        self.ic.setPixmap(theme.pixmap(STATUS_ICONS.get(kind, "dialog-information"), 22))
        set_prop(self, "kind", kind)

    def set_message(self, text, kind="warn", button=None, action=None, icon=None):
        self.text.setText(text)
        self.set_kind(kind)
        self._action = action
        self.button.setVisible(bool(button))
        if button:
            self.button.setText(button)
            if icon:
                set_icon(self.button, icon)
            else:
                self.button.setIcon(theme.icon(""))
        self.show()


class ScopeDialog(QDialog):
    """Diálogo no padrão KDE: título na barra da janela, cabeçalho opcional no corpo e botões à direita
    (ação principal antes de Cancelar, como no KDE)."""

    def __init__(self, parent, title, subtitle="", width=560, heading=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(width)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        body = QWidget()
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(18, 16, 18, 14)
        self.body.setSpacing(10)
        self.body.setSizeConstraint(QLayout.SetMinimumSize)
        if heading is not False:
            t = QLabel(heading or title)
            t.setObjectName("Section")
            self.body.addWidget(t)
            self.subtitle = QLabel(subtitle)
            self.subtitle.setObjectName("Muted")
            self.subtitle.setWordWrap(True)
            self.subtitle.setVisible(bool(subtitle))
            self.body.addWidget(self.subtitle)
            self.body.addSpacing(2)
        outer.addWidget(body, 1)
        foot = QWidget()
        foot.setObjectName("DlgFoot")
        foot.setAttribute(Qt.WA_StyledBackground, True)
        self.foot = QHBoxLayout(foot)
        self.foot.setContentsMargins(18, 10, 18, 10)
        self.foot.setSpacing(8)
        self.foot.addStretch(1)
        outer.addWidget(foot)

    def showEvent(self, e):
        super().showEvent(e)
        from . import anim
        anim.window_fade_in(self)

    def add_button(self, text, kind=None, slot=None, icon=None):
        b = btn(text, kind, slot, icon=icon)
        b.setMinimumWidth(96)
        self.foot.addWidget(b)
        return b


def _msg_dialog(parent, title, text, kind, details=None):
    d = ScopeDialog(parent, title, width=460, heading=False)
    row = QHBoxLayout()
    row.setSpacing(16)
    row.addWidget(icon_label(STATUS_ICONS.get(kind, "dialog-information"), 48), 0, Qt.AlignTop)
    col = QVBoxLayout()
    col.setSpacing(6)
    t = QLabel(text)
    t.setWordWrap(True)
    t.setObjectName("Section")
    t.setTextInteractionFlags(Qt.TextSelectableByMouse)
    col.addWidget(t)
    if details:
        dl = QLabel(details)
        dl.setWordWrap(True)
        dl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(dl)
    col.addStretch(1)
    row.addLayout(col, 1)
    d.body.addLayout(row)
    return d


def message(parent, title, text, kind="info", details=None):
    d = _msg_dialog(parent, title, text, kind, details)
    d.add_button("OK", "primary", d.accept, icon="dialog-ok").setDefault(True)
    d.exec()


def ask(parent, title, text, yes="Confirmar", no="Cancelar", kind="warn", yes_kind="primary", details=None,
        confirm=None, yes_icon="dialog-ok"):
    """confirm: texto de um checkbox que precisa ser marcado (ações destrutivas)."""
    d = _msg_dialog(parent, title, text, kind, details)
    ck = None
    if confirm:
        from PySide6.QtWidgets import QCheckBox
        ck = QCheckBox(confirm)
        d.body.addWidget(ck)
    if yes_kind == "danger" and yes_icon == "dialog-ok":
        yes_icon = "edit-delete"
    ok = d.add_button(yes, yes_kind, d.accept, icon=yes_icon)
    d.add_button(no, None, d.reject, icon="dialog-cancel")
    if ck:
        ok.setEnabled(False)
        ck.toggled.connect(ok.setEnabled)
    else:
        ok.setDefault(True)
    return d.exec() == QDialog.Accepted
