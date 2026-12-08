"""Aba Downloads: campo do link, fila em cartões e painel de detalhes (layout do Plasma 6)."""
import os

from PySide6.QtCore import QItemSelectionModel, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QGridLayout, QHBoxLayout, QLabel,
                               QLayout, QLineEdit, QListWidget, QListWidgetItem, QMenu, QScrollArea, QSplitter,
                               QStackedWidget, QVBoxLayout, QWidget)

from scopekit import anim, theme
from scopekit.ui import MessageBar, btn, set_icon, set_prop

from ..core import formats
from ..core.jobs import ACTIVE
from .widgets import KeyVal, Thumb

ROW_H = 86


def speed_text(v):
    return f"{formats.human_size(v)}/s" if v else "—"


def open_path(path):
    if path:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def looks_like_url(t):
    t = (t or "").strip()
    return t.startswith(("http://", "https://")) or ("." in t and " " not in t and len(t) > 4
                                                     and not t.startswith("/"))


def status_color(status):
    """Cor do status, tirada da paleta em uso (positivo, negativo, neutro, inativo)."""
    return {"done": theme.GREEN, "error": theme.ERROR, "paused": theme.MUTED, "canceled": theme.MUTED,
            "queued": theme.MUTED, "processing": theme.WARN}.get(status)


def bar_state(status):
    return {"done": "done", "error": "error", "paused": "paused", "canceled": "paused"}.get(status, "")


def primary_action(status):
    """Texto e ícone da ação principal de um download, conforme o estado."""
    return {
        "done": ("Abrir arquivo", "media-playback-start"), "paused": ("Retomar", "media-playback-start"),
        "error": ("Tentar novamente", "view-refresh"), "canceled": ("Baixar novamente", "edit-redo"),
    }.get(status, ("Pausar", "media-playback-pause"))


def progress_line(job):
    """'63% · 4,0 MB/s · 0:48 restantes' enquanto baixa; o status nos outros casos."""
    if job.status == "downloading":
        parts = [f"{job.progress:.0f}%"]
        if job.speed:
            parts.append(speed_text(job.speed))
        if job.eta is not None:
            parts.append(f"{formats.human_time(job.eta)} restantes")
        return "  ·  ".join(parts)
    if job.status == "paused" and job.progress:
        return f"Pausado em {job.progress:.0f}%"
    return job.status_text


class DownloadRow(QWidget):
    """Cartão de um download na lista: miniatura, título, detalhes, progresso e ações rápidas.
    O fundo de seleção/realce é desenhado aqui, com cantos arredondados e realce que aparece suave."""

    def __init__(self, page, job):
        super().__init__()
        self.page = page
        self.job_id = job.id
        self.selected = False
        self.hover = anim.HoverFader(self)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 14, 10)
        lay.setSpacing(14)
        self.thumb = Thumb(116, 65, radius=5)
        self.thumb.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(self.thumb)
        col = QVBoxLayout()
        col.setSpacing(4)
        trow = QHBoxLayout()
        trow.setSpacing(12)
        self.title = QLabel()
        self.title.setObjectName("RowTitle")
        self.title.setMinimumWidth(80)
        trow.addWidget(self.title, 1)
        self.state = QLabel()
        self.state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        trow.addWidget(self.state)
        col.addLayout(trow)
        self.sub = QLabel()
        self.sub.setObjectName("Muted")
        col.addWidget(self.sub)
        col.addSpacing(4)
        self.bar = anim.SmoothProgress()
        col.addWidget(self.bar)
        lay.addLayout(col, 1)
        for w in (self.title, self.sub, self.state):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.b_main = btn("", "tool", self._main)
        self.b_folder = btn("", "tool", self._folder, "Abrir pasta", icon="document-open-folder")
        self.b_more = btn("", "tool", self._more, "Mais ações", icon="overflow-menu")
        for b in (self.b_main, self.b_folder, self.b_more):
            b.setFixedSize(34, 34)
            lay.addWidget(b)
        self._full_title = ""
        self._thumb_url = object()
        self.set_job(job)

    # ------------------------------------------------------------ dados
    def set_job(self, job):
        if self._thumb_url != job.thumb_url:
            self._thumb_url = job.thumb_url
            self.thumb.load(job.thumb_url)
        self._full_title = job.title or job.url
        self._elide()
        parts = [job.site or "—", formats.describe(job.choice)]
        size = job.total or (job.downloaded if job.status == "done" else None)
        if size:
            parts.append(formats.human_size(size))
        self.sub.setText("  ·  ".join(parts))
        self.bar.set_smooth(job.progress * 10)
        st = bar_state(job.status)
        if self.bar.property("state") != st:
            set_prop(self.bar, "state", st)
        self.state.setText(progress_line(job))
        c = status_color(job.status)
        self.state.setStyleSheet(f"color:{c};" if c else "")
        text, ic = primary_action(job.status)
        self.b_main.setToolTip(text)
        set_icon(self.b_main, ic)
        self.b_main.setEnabled(not job.stop)

    def _elide(self):
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(self._full_title, Qt.ElideRight, max(60, self.title.width())))
        self.title.setToolTip(self._full_title)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def set_selected(self, on):
        if self.selected != on:
            self.selected = on
            self.update()

    # ------------------------------------------------------------ ações
    def _job(self):
        return self.page.m.by_id.get(self.job_id)

    def _main(self):
        j = self._job()
        if j:
            self.page.do_primary(j)

    def _folder(self):
        j = self._job()
        if j:
            self.page.open_folder_of(j)

    def _more(self):
        self.page.select_job(self.job_id)
        self.page._menu_at(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft()))

    # ------------------------------------------------------------ desenho
    def paintEvent(self, _):
        lv = self.hover.level
        if not self.selected and lv <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(6.5, 3.5, -6.5, -3.5)
        a = QColor(theme.ACCENT)
        if self.selected:
            a.setAlphaF(0.28 if theme.DARK else 0.2)
            p.setBrush(a)
            p.setPen(QPen(QColor(theme.ACCENT), 1))
        else:
            a.setAlphaF(0.12 * lv)
            p.setBrush(a)
            b = QColor(theme.ACCENT)
            b.setAlphaF(0.45 * lv)
            p.setPen(QPen(b, 1))
        p.drawRoundedRect(r, 5, 5)


class DownloadsPage(QWidget):
    analyze_requested = Signal(str)
    go_settings = Signal()

    def __init__(self, manager, settings):
        super().__init__()
        self.m = manager
        self.settings = settings
        self.items = {}
        self.rows = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- ações no cabeçalho da página (como as ações de página do Kirigami)
        self.header_actions = QWidget()
        hl = QHBoxLayout(self.header_actions)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(2)
        hl.addStretch(1)
        self.summary = QLabel()
        self.summary.setObjectName("Muted")
        hl.addWidget(self.summary)
        hl.addSpacing(10)
        hl.addWidget(btn("Pausar tudo", "tool", self.m.pause_all, icon="media-playback-pause"))
        hl.addWidget(btn("Retomar tudo", "tool", self.m.resume_all, icon="media-playback-start"))
        hl.addWidget(btn("Limpar concluídos", "tool", self.m.clear_finished, icon="edit-clear-all"))
        hl.addWidget(btn("Abrir pasta", "tool", self._open_downloads, "Abrir a pasta de downloads",
                         icon="document-open-folder"))

        # ---- campo do link
        top = QWidget()
        top.setObjectName("Hero")
        top.setAttribute(Qt.WA_StyledBackground, True)
        tl = QVBoxLayout(top)
        tl.setContentsMargins(18, 14, 18, 12)
        tl.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.url = QLineEdit()
        self.url.setObjectName("BigUrl")
        self.url.setPlaceholderText("Cole aqui o link do vídeo, playlist ou canal…")
        self.url.setClearButtonEnabled(True)
        self.url.addAction(theme.icon("globe"), QLineEdit.LeadingPosition)
        self.url.returnPressed.connect(self._analyze)
        row.addWidget(self.url, 1)
        self.busy = anim.BusyIndicator(24)
        row.addWidget(self.busy)
        self.b_paste = btn("Colar", None, self._paste, "Colar da área de transferência e analisar",
                           icon="edit-paste")
        self.b_paste.setMinimumHeight(36)
        row.addWidget(self.b_paste)
        self.b_go = btn("Analisar", "primary", self._analyze, "Buscar as informações do link", icon="download")
        self.b_go.setMinimumHeight(36)
        self.b_go.setMinimumWidth(124)
        row.addWidget(self.b_go)
        tl.addLayout(row)
        sub = QHBoxLayout()
        hint = QLabel("YouTube, Instagram, TikTok, X, Facebook, Vimeo, Twitch, SoundCloud e mais de 1.000 sites.")
        hint.setObjectName("Muted")
        sub.addWidget(hint, 1)
        self.ck_direct = QCheckBox("Baixar direto com o formato padrão")
        self.ck_direct.setToolTip("Pula a tela de opções e usa o formato definido em Configurações.")
        self.ck_direct.setChecked(settings["paste_action"] == "direct")
        self.ck_direct.toggled.connect(lambda v: settings.update({"paste_action": "direct" if v else "ask"}))
        sub.addWidget(self.ck_direct)
        tl.addLayout(sub)
        root.addWidget(top)

        # ---- lista + painel lateral
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(1)
        self.stack = QStackedWidget()
        self.empty = self._empty_state()
        self.stack.addWidget(self.empty)
        self.list = QListWidget()
        self.list.setObjectName("Cards")
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.itemSelectionChanged.connect(self._sel_changed)
        self.list.itemDoubleClicked.connect(lambda *_: self._primary())
        self.stack.addWidget(self.list)
        split.addWidget(self.stack)
        self.side = self._side_panel()
        split.addWidget(self.side)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([900, 360])
        root.addWidget(split, 1)

        QShortcut(QKeySequence.Delete, self.list, activated=self._remove_selected)
        self.m.job_added.connect(self._on_added)
        self.m.job_changed.connect(self._on_changed)
        self.m.job_removed.connect(self._on_removed)
        self._side_job = None
        self._refresh_side()
        self._update_summary()

    # ------------------------------------------------------------ montagem
    def _empty_state(self):
        w = QWidget()
        w.setObjectName("EmptyView")
        w.setAttribute(Qt.WA_StyledBackground, True)
        w.setStyleSheet(f"QWidget#EmptyView {{ background: {theme.PANEL}; }}")
        l = QVBoxLayout(w)
        l.addStretch(1)
        # como o PlaceholderMessage do Kirigami: ícone grande esmaecido, título e explicação
        ic = QLabel()
        ic.setPixmap(theme.pixmap("download", 64, theme.mix(theme.PANEL, theme.TEXT, 0.35)))
        ic.setAlignment(Qt.AlignCenter)
        l.addWidget(ic)
        t = QLabel("Nenhum download por enquanto")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet(f"font-size:{theme.FONT_SIZE + 4:.0f}pt; color:{theme.MUTED};")
        l.addWidget(t)
        s = QLabel("Copie o link de um vídeo e clique em Colar, ou arraste o link para esta janela.")
        s.setObjectName("Muted")
        s.setAlignment(Qt.AlignCenter)
        l.addWidget(s)
        l.addStretch(2)
        return w

    def _side_panel(self):
        side = QWidget()
        side.setObjectName("Side")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setMinimumWidth(320)
        side.setMaximumWidth(420)
        outer = QVBoxLayout(side)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(10)
        lay.setSizeConstraint(QLayout.SetMinimumSize)
        self.s_thumb = Thumb(320, 180, radius=8)
        lay.addWidget(self.s_thumb, 0, Qt.AlignHCenter)
        lay.addSpacing(2)
        self.s_title = QLabel()
        self.s_title.setWordWrap(True)
        self.s_title.setStyleSheet(f"font-size:{theme.FONT_SIZE + 3:.0f}pt;")
        self.s_title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.s_title)
        self.s_sub = QLabel()
        self.s_sub.setObjectName("Muted")
        self.s_sub.setWordWrap(True)
        lay.addWidget(self.s_sub)
        self.s_bar = anim.SmoothProgress()
        lay.addWidget(self.s_bar)
        self.s_main = btn("", "primary", self._primary)
        self.s_main.setMinimumHeight(36)
        lay.addWidget(self.s_main)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.s_btns = {}
        acts = [("cancel", "Cancelar", self._cancel_selected, "dialog-cancel"),
                ("remove", "Remover", self._remove_selected, "edit-delete"),
                ("folder", "Abrir pasta", self._open_folder, "document-open-folder"),
                ("copy", "Copiar link", self._copy_link, "edit-copy"),
                ("web", "Abrir página", self._open_web, "globe"),
                ("again", "Baixar de novo", self._again, "edit-redo")]
        for i, (k, t, fn, ic) in enumerate(acts):
            b = btn(t, None, fn, icon=ic)
            self.s_btns[k] = b
            grid.addWidget(b, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        self.s_err = MessageBar(kind="error", closable=False)
        self.s_err.hide()
        lay.addWidget(self.s_err)
        lay.addSpacing(4)
        sec = QLabel("Detalhes")
        sec.setObjectName("Section")
        lay.addWidget(sec)
        self.s_kv = KeyVal()
        lay.addWidget(self.s_kv)
        lay.addStretch(1)
        self.s_none = QWidget()
        nl = QVBoxLayout(self.s_none)
        nl.addStretch(1)
        nic = QLabel()
        nic.setPixmap(theme.pixmap("help-about", 48, theme.mix(theme.BG, theme.TEXT, 0.3)))
        nic.setAlignment(Qt.AlignCenter)
        nl.addWidget(nic)
        nt = QLabel("Selecione um download na lista para ver os detalhes.")
        nt.setObjectName("Muted")
        nt.setWordWrap(True)
        nt.setAlignment(Qt.AlignCenter)
        nl.addWidget(nt)
        nl.addStretch(1)
        self.s_content = inner
        self.s_scroll = sc
        sc.setWidget(inner)
        outer.addWidget(sc)
        outer.addWidget(self.s_none, 1)
        return side

    # ------------------------------------------------------------ link
    def _paste(self):
        t = QApplication.clipboard().text().strip()
        if t:
            self.url.setText(t)
            self._analyze()

    def _analyze(self):
        t = self.url.text().strip()
        if not t:
            self.url.setFocus()
            return
        if not t.startswith(("http://", "https://")):
            t = "https://" + t
            self.url.setText(t)
        self.analyze_requested.emit(t)

    def set_busy(self, busy):
        self.b_go.setEnabled(not busy)
        self.b_paste.setEnabled(not busy)
        self.url.setReadOnly(busy)
        self.b_go.setText("Analisando…" if busy else "Analisar")
        (self.busy.start if busy else self.busy.stop)()

    def _open_downloads(self):
        os.makedirs(self.settings["download_dir"], exist_ok=True)
        open_path(self.settings["download_dir"])

    # ------------------------------------------------------------ lista
    def _on_added(self, job):
        it = QListWidgetItem()
        it.setData(Qt.UserRole, job.id)
        it.setSizeHint(QSize(0, 0))
        self.list.addItem(it)
        row = DownloadRow(self, job)
        self.list.setItemWidget(it, row)
        self.items[job.id] = it
        self.rows[job.id] = row
        self.stack.setCurrentWidget(self.list)
        anim.grow_in(self.list, it, ROW_H)
        if self.list.count() == 1 or not self.list.selectedItems():
            self.list.setCurrentItem(it)
        self._update_summary()

    def _on_changed(self, jid):
        job = self.m.by_id.get(jid)
        if job and jid in self.rows:
            self.rows[jid].set_job(job)
            if self._current() is job:
                self._refresh_side()
        self._update_summary()

    def _on_removed(self, jid):
        it = self.items.pop(jid, None)
        self.rows.pop(jid, None)
        if it:
            self.list.takeItem(self.list.row(it))
        if not self.items:
            self.stack.setCurrentWidget(self.empty)
        self._refresh_side()
        self._update_summary()

    def _update_summary(self):
        jobs = self.m.jobs
        act = [j for j in jobs if j.status in ACTIVE]
        q = sum(1 for j in jobs if j.status == "queued")
        done = sum(1 for j in jobs if j.status == "done")
        sp = sum(j.speed or 0 for j in act)
        parts = []
        if act:
            parts.append(f"{len(act)} baixando")
        if q:
            parts.append(f"{q} na fila")
        if done:
            parts.append(f"{done} concluído{'s' if done > 1 else ''}")
        if sp:
            parts.append(speed_text(sp))
        self.summary.setText("  ·  ".join(parts))

    def select_job(self, jid):
        it = self.items.get(jid)
        if it and not it.isSelected():
            self.list.setCurrentItem(it, QItemSelectionModel.ClearAndSelect)

    def _selected_jobs(self):
        out = []
        for it in self.list.selectedItems():
            j = self.m.by_id.get(it.data(Qt.UserRole))
            if j:
                out.append(j)
        return out

    def _current(self):
        js = self._selected_jobs()
        return js[0] if js else None

    def _sel_changed(self):
        sel = {it.data(Qt.UserRole) for it in self.list.selectedItems()}
        for jid, row in self.rows.items():
            row.set_selected(jid in sel)
        self._refresh_side()

    # ------------------------------------------------------------ painel lateral
    def _refresh_side(self):
        j = self._current()
        self.s_scroll.setVisible(j is not None)
        self.s_none.setVisible(j is None)
        if not j:
            self._side_job = None
            return
        if self._side_job != j.id:
            self._side_job = j.id
            self.s_thumb.load(j.thumb_url)
            self.s_bar.setValue(int(j.progress * 10))
            anim.fade_in(self.s_content, 0.3)
        self.s_title.setText(j.title)
        sub = [x for x in (j.uploader, formats.human_time(j.duration) if j.duration else None, j.site) if x]
        self.s_sub.setText("  ·  ".join(sub))
        self.s_bar.set_smooth(j.progress * 10)
        st = bar_state(j.status)
        if self.s_bar.property("state") != st:
            set_prop(self.s_bar, "state", st)
        text, ic = primary_action(j.status)
        self.s_main.setText(text)
        set_icon(self.s_main, ic)
        self.s_main.setEnabled(not j.stop)
        self.s_btns["cancel"].setEnabled(j.status not in ("done", "canceled") and j.stop != "cancel")
        self.s_btns["folder"].setEnabled(True)
        self.s_btns["again"].setEnabled(j.status in ("done", "canceled", "error"))
        if j.status == "error" and j.error:
            self.s_err.set_message(f"<b>{j.error}</b>" + (f"<br>{j.error_hint}" if j.error_hint else ""), "error")
        else:
            self.s_err.hide()
        kv = self.s_kv
        kv.set("Status", j.status_text, status_color(j.status))
        kv.set("Formato", formats.describe(j.choice))
        kv.set("Tamanho", formats.human_size(j.total) if j.total else None)
        if j.status in ACTIVE:
            kv.set("Baixado", f"{formats.human_size(j.downloaded)}  ({j.progress:.1f}%)" if j.downloaded else None)
            kv.set("Velocidade", speed_text(j.speed))
            kv.set("Restante", formats.human_time(j.eta) if j.eta is not None else None)
        else:
            for k in ("Baixado", "Velocidade", "Restante"):
                kv.hide_row(k)
        kv.set("Pasta", self._folder_of(j))
        if j.filepath:
            kv.set("Arquivo", os.path.basename(j.filepath))
        else:
            kv.hide_row("Arquivo")
        kv.set("Link", j.url)

    def _folder_of(self, j):
        if j.filepath:
            return os.path.dirname(j.filepath)
        d = j.outdir or self.settings["download_dir"]
        return os.path.join(d, j.subdir) if j.subdir else d

    # ------------------------------------------------------------ ações
    def do_primary(self, j):
        if j.status == "done":
            if j.filepath and os.path.exists(j.filepath):
                open_path(j.filepath)
            else:
                open_path(self._folder_of(j))
        elif j.status in ("paused", "error", "canceled"):
            self.m.resume(j.id)
        else:
            self.m.pause(j.id)

    def _primary(self):
        j = self._current()
        if j:
            self.do_primary(j)

    def _cancel_selected(self):
        for j in self._selected_jobs():
            self.m.cancel(j.id)

    def _remove_selected(self):
        for j in self._selected_jobs():
            self.m.remove(j.id)

    def open_folder_of(self, j):
        d = self._folder_of(j)
        os.makedirs(d, exist_ok=True)
        open_path(d)

    def _open_folder(self):
        j = self._current()
        if j:
            self.open_folder_of(j)

    def _copy_link(self):
        js = self._selected_jobs()
        if js:
            QApplication.clipboard().setText("\n".join(j.url for j in js))

    def _open_web(self):
        j = self._current()
        if j:
            QDesktopServices.openUrl(QUrl(j.url))

    def _again(self):
        for j in self._selected_jobs():
            if j.status in ("done", "canceled", "error"):
                self.m.add(j.url, j.choice, j.title, site=j.site, uploader=j.uploader, duration=j.duration,
                           thumb_url=j.thumb_url, subdir=j.subdir, outdir=j.outdir)

    def _menu(self, pos):
        self._menu_at(self.list.viewport().mapToGlobal(pos))

    def _menu_at(self, gpos):
        j = self._current()
        if not j:
            return
        m = QMenu(self)
        if j.status in ACTIVE or j.status == "queued":
            m.addAction(theme.icon("media-playback-pause"), "Pausar",
                        lambda: [self.m.pause(x.id) for x in self._selected_jobs()])
        if j.status in ("paused", "error", "canceled"):
            m.addAction(theme.icon("media-playback-start"), "Retomar",
                        lambda: [self.m.resume(x.id) for x in self._selected_jobs()])
        if j.status == "done":
            m.addAction(theme.icon("media-playback-start"), "Abrir arquivo", self._primary)
        m.addAction(theme.icon("document-open-folder"), "Abrir pasta", self._open_folder)
        m.addSeparator()
        m.addAction(theme.icon("edit-copy"), "Copiar link", self._copy_link)
        m.addAction(theme.icon("globe"), "Abrir página", self._open_web)
        if j.status in ("done", "canceled", "error"):
            m.addAction(theme.icon("edit-redo"), "Baixar de novo", self._again)
        m.addSeparator()
        if j.status not in ("done", "canceled"):
            m.addAction(theme.icon("dialog-cancel"), "Cancelar", self._cancel_selected)
        m.addAction(theme.icon("edit-delete"), "Remover da lista", self._remove_selected)
        m.exec(gpos)
