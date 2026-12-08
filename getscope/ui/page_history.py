"""Aba Histórico: downloads concluídos."""
import os
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
                               QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from scopekit import theme
from scopekit.ui import ask, btn, vsep

from ..core import formats
from .page_downloads import open_path


class HistoryPage(QWidget):
    redownload = Signal(dict)

    def __init__(self, history):
        super().__init__()
        self.h = history
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        # ações no cabeçalho da página; as que dependem da seleção ficam só com ícone (como no Plasma 6
        # quando falta espaço) e também no menu de contexto
        self.header_actions = QWidget()
        tl = QHBoxLayout(self.header_actions)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(2)
        tl.addStretch(1)
        self.count = QLabel()
        self.count.setObjectName("Muted")
        tl.addWidget(self.count)
        tl.addSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar no histórico…")
        self.search.addAction(theme.icon("edit-find"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(self.reload)
        tl.addWidget(self.search)
        tl.addSpacing(6)
        self.b_open = btn("", "tool", self._open, "Abrir arquivo", icon="media-playback-start")
        self.b_folder = btn("", "tool", self._folder, "Abrir pasta", icon="document-open-folder")
        self.b_again = btn("", "tool", self._again, "Baixar de novo", icon="edit-redo")
        self.b_rm = btn("", "tool", self._remove, "Remover do histórico", icon="edit-delete")
        for b in (self.b_open, self.b_folder, self.b_again, self.b_rm):
            b.setFixedSize(34, 34)
            tl.addWidget(b)
        tl.addWidget(vsep())
        tl.addWidget(btn("Limpar histórico", "tool", self._clear, icon="edit-clear-all"))

        self.stack = QStackedWidget()
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch(1)
        ic = QLabel()
        ic.setPixmap(theme.pixmap("view-history", 64, theme.mix(theme.BG, theme.TEXT, 0.35)))
        ic.setAlignment(Qt.AlignCenter)
        el.addWidget(ic)
        et = QLabel("Nenhum download no histórico")
        et.setAlignment(Qt.AlignCenter)
        et.setStyleSheet(f"font-size:{theme.FONT_SIZE + 4:.0f}pt; color:{theme.MUTED};")
        el.addWidget(et)
        es = QLabel("Os downloads concluídos aparecem aqui.")
        es.setObjectName("Muted")
        es.setAlignment(Qt.AlignCenter)
        el.addWidget(es)
        el.addStretch(2)
        self.empty = empty
        self.stack.addWidget(empty)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Data", "Título", "Site", "Formato", "Tamanho", "Arquivo"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.itemDoubleClicked.connect(lambda *_: self._open())
        self.tree.itemSelectionChanged.connect(self._sync)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._menu)
        hd = self.tree.header()
        hd.setStretchLastSection(False)
        hd.setSectionResizeMode(1, QHeaderView.Stretch)
        for i, w in ((0, 130), (2, 100), (3, 120), (4, 90), (5, 260)):
            self.tree.setColumnWidth(i, w)
        self.stack.addWidget(self.tree)
        root.addWidget(self.stack, 1)
        self.reload()

    def reload(self, *_):
        q = self.search.text().strip().lower()
        self.tree.clear()
        n = 0
        for x in self.h.items:
            if q and q not in (x.get("title", "") + " " + x.get("site", "") + " " + (x.get("uploader") or "")).lower():
                continue
            path = x.get("filepath") or ""
            exists = bool(path) and os.path.exists(path)
            it = QTreeWidgetItem([
                time.strftime("%d/%m/%Y %H:%M", time.localtime(x.get("date") or 0)),
                x.get("title") or x.get("url"), x.get("site") or "—", x.get("format") or "—",
                formats.human_size(x.get("size")), os.path.basename(path) if exists else "(arquivo não encontrado)"])
            it.setData(0, Qt.UserRole, x)
            it.setToolTip(1, x.get("title") or "")
            it.setToolTip(5, path)
            if not exists:
                for c in range(6):
                    it.setForeground(c, QColor(theme.DISABLED))
            self.tree.addTopLevelItem(it)
            n += 1
        total = len(self.h.items)
        self.count.setText(f"{n} de {total}" if q else f"{total} {'item' if total == 1 else 'itens'}")
        self.stack.setCurrentWidget(self.tree if total else self.empty)
        self._sync()

    def _sel(self):
        return [it.data(0, Qt.UserRole) for it in self.tree.selectedItems()]

    def _sync(self):
        has = bool(self._sel())
        for b in (self.b_open, self.b_folder, self.b_again, self.b_rm):
            b.setEnabled(has)

    def _open(self):
        for x in self._sel()[:1]:
            p = x.get("filepath")
            if p and os.path.exists(p):
                open_path(p)
            else:
                self._folder()

    def _folder(self):
        for x in self._sel()[:1]:
            p = x.get("filepath")
            d = os.path.dirname(p) if p else None
            if d and os.path.isdir(d):
                open_path(d)

    def _again(self):
        for x in self._sel():
            self.redownload.emit(x)

    def _remove(self):
        ids = [x.get("id") for x in self._sel()]
        if ids:
            self.h.remove(ids)
            self.reload()

    def _clear(self):
        if not self.h.items:
            return
        if ask(self, "Limpar histórico",
               "Apagar todo o histórico de downloads?",
               details="Só a lista é apagada. Os arquivos baixados continuam na pasta.",
               yes="Limpar", yes_kind="danger", kind="warn",
               confirm=f"Sim, apagar os {len(self.h.items)} itens do histórico"):
            self.h.clear()
            self.reload()

    def _menu(self, pos):
        if not self._sel():
            return
        m = QMenu(self)
        m.addAction(theme.icon("media-playback-start"), "Abrir arquivo", self._open)
        m.addAction(theme.icon("document-open-folder"), "Abrir pasta", self._folder)
        m.addAction(theme.icon("edit-redo"), "Baixar de novo", self._again)
        m.addSeparator()
        m.addAction(theme.icon("edit-delete"), "Remover do histórico", self._remove)
        m.exec(self.tree.viewport().mapToGlobal(pos))

