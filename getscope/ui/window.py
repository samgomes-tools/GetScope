"""Janela principal do GetScope."""
import os
import subprocess
import sys

from PySide6.QtCore import QThreadPool, QTimer, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QMenu, QStackedWidget,
                               QStatusBar, QVBoxLayout, QWidget)

from scopekit import anim, theme
from scopekit.ui import MessageBar, ask, btn, message, set_icon, set_prop

from ..app import APP_NAME, VERSION
from ..core import engine, formats, paths
from ..core.jobs import ACTIVE, AnalyzeWorker, DownloadManager, Env, History, safe_folder
from ..core.settings import Settings
from .dialogs import AboutDialog, PlaylistDialog, VideoDialog
from .page_diag import DiagPage
from .page_downloads import DownloadsPage, looks_like_url
from .page_history import HistoryPage
from .page_settings import SettingsPage
from .widgets import app_icon, logo_pixmap

NAV = [("downloads", "Downloads", "download"), ("history", "Histórico", "view-history"),
       ("diag", "Diagnóstico", "run-build"), ("settings", "Configurações", "configure")]
TITLES = {"downloads": "Downloads", "history": "Histórico", "diag": "Diagnóstico", "settings": "Configurações"}


class MainWindow(QMainWindow):
    def __init__(self, settings=None, env=None, history=None, manager=None, startup_checks=True):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1320, 820)
        self.setMinimumSize(1000, 640)
        self.setAcceptDrops(True)
        self.settings = settings or Settings()
        self.env = env or Env()
        self.history = history or History()
        self.m = manager or DownloadManager(self.settings, self.env, self.history)
        self._analyzing = None
        self._last_clip = None
        self._restart_ready = None
        self._theme = self.settings["theme"]

        root = QWidget()
        root.setObjectName("Root")
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())
        main = QWidget()
        rl = QVBoxLayout(main)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        outer.addWidget(main, 1)
        rl.addWidget(self._header())
        self.banner = self._banner()
        rl.addWidget(self.banner)
        self.stack = anim.SlidingStack()
        self.p_down = DownloadsPage(self.m, self.settings)
        self.p_hist = HistoryPage(self.history)
        self.p_diag = DiagPage(self.env, self.settings)
        self.p_set = SettingsPage(self.settings)
        self.pages = {"downloads": self.p_down, "history": self.p_hist, "diag": self.p_diag, "settings": self.p_set}
        for p in self.pages.values():
            self.stack.addWidget(p)
        rl.addWidget(self.stack, 1)
        for p in self.pages.values():
            hw = getattr(p, "header_actions", None) or QWidget()
            self.hstack.addWidget(hw)
            p._header_widget = hw
        self.setCentralWidget(root)
        sb = QStatusBar()
        sb.setSizeGripEnabled(False)
        self.status = QLabel()
        sb.addWidget(self.status, 1)
        self.ver = QLabel(f"v{VERSION}")
        sb.addPermanentWidget(self.ver)
        self.setStatusBar(sb)

        self.p_down.analyze_requested.connect(self.analyze)
        self.p_hist.redownload.connect(self._redownload)
        self.p_diag.changed.connect(self._update_status)
        self.p_diag.engine_updated.connect(self._engine_updated)
        self.p_diag.app_updated.connect(self._app_updated)
        self.p_diag.app_available.connect(self._app_available)
        self.p_set.saved.connect(self._settings_saved)
        self.m.log.connect(self.p_diag.log)
        self.m.job_finished.connect(self._job_finished)
        self.m.job_changed.connect(lambda *_: self._update_title())
        QGuiApplication.instance().applicationStateChanged.connect(self._app_state)

        self.go("downloads")
        self._update_status()
        restored = self.m.load_queue()
        if restored:
            self.show_banner(f"{restored} download{'s' if restored > 1 else ''} da última sessão "
                             f"{'ficaram' if restored > 1 else 'ficou'} pausado{'s' if restored > 1 else ''}.",
                             "Retomar todos", lambda: (self.m.resume_all(), self.hide_banner()), "info",
                             "media-playback-start")
        if startup_checks:
            QTimer.singleShot(350, self._check_folder)
            if self.settings["check_engine_on_start"]:
                QTimer.singleShot(2500, lambda: self.p_diag.check_engine(silent=True))
            QTimer.singleShot(400, self._first_run_hint)
            if self.settings["check_app_updates"]:
                QTimer.singleShot(4000, lambda: self.p_diag.check_app(
                    silent=True, auto_install=self.settings["auto_install_updates"]))

    # ------------------------------------------------------------ montagem
    def _sidebar(self):
        """Barra lateral de navegação, como nas aplicações do KDE (Discover, Configurações do Sistema)."""
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setFixedWidth(212)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)
        head = QWidget()
        head.setObjectName("SideHead")
        head.setAttribute(Qt.WA_StyledBackground, True)
        head.setFixedHeight(48)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(14, 0, 10, 0)
        hl.setSpacing(10)
        lg = QLabel()
        lg.setPixmap(logo_pixmap(26))
        hl.addWidget(lg)
        name = QLabel(APP_NAME)
        name.setObjectName("AppName")
        hl.addWidget(name, 1)
        sl.addWidget(head)
        box = QWidget()
        items = QVBoxLayout(box)
        items.setContentsMargins(8, 8, 8, 8)
        items.setSpacing(2)
        self.nav_box = box
        self.highlight = anim.Highlight(box)
        self.nav = {}
        for key, text, ic in NAV:
            b = btn(text, "nav", lambda _=False, k=key: self.go(k), icon=ic)
            set_icon(b, ic, 22)
            self.nav[key] = b
            items.addWidget(b)
        items.addStretch(1)
        self.pill = btn("", "pill", lambda: self.go("diag"))
        items.addWidget(self.pill)
        about = btn("Sobre o GetScope", "nav", self.about, icon="help-about")
        set_icon(about, "help-about", 22)
        items.addWidget(about)
        sl.addWidget(box, 1)
        return side

    def _header(self):
        """Cabeçalho da página (como o cabeçalho de página do Kirigami): título e ações globais."""
        h = QWidget()
        h.setObjectName("Header")
        h.setAttribute(Qt.WA_StyledBackground, True)
        h.setFixedHeight(48)
        l = QHBoxLayout(h)
        l.setContentsMargins(16, 0, 10, 0)
        l.setSpacing(6)
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        l.addWidget(self.page_title)
        l.addSpacing(16)
        self.hstack = QStackedWidget()
        l.addWidget(self.hstack, 1)
        l.addSpacing(4)
        # menu "hambúrguer", como o KHamburgerMenu dos apps do KDE
        menu_btn = btn("", "tool", None, "Menu principal")
        set_icon(menu_btn, "application-menu", 22)
        menu_btn.setFixedSize(36, 36)
        menu = QMenu(menu_btn)
        menu.addAction(theme.icon("view-refresh"), "Verificar FFmpeg, JavaScript e pasta", self.refresh_all)
        menu.addAction(theme.icon("update-low"), "Procurar atualizações do GetScope",
                       lambda: (self.go("diag"), self.p_diag.check_app(silent=False)))
        menu.addAction(theme.icon("document-open-folder"), "Abrir pasta de downloads",
                       lambda: self.p_down._open_downloads())
        menu.addSeparator()
        menu.addAction(theme.icon("configure"), "Configurações", lambda: self.go("settings"))
        menu.addAction(theme.icon("help-about"), "Sobre o GetScope", self.about)
        menu_btn.clicked.connect(lambda: menu.exec(menu_btn.mapToGlobal(menu_btn.rect().bottomLeft())))
        self.menu = menu
        l.addWidget(menu_btn)
        return h

    def _banner(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(10, 8, 10, 0)
        self.msg = MessageBar()
        self.msg.close_btn.clicked.connect(self.hide_banner)
        l.addWidget(self.msg)
        w.hide()
        return w

    def show_banner(self, text, button=None, action=None, kind="warn", icon=None):
        self._folder_banner = False
        self.msg.set_message(text, kind, button, action, icon)
        anim.reveal(self.banner, True)

    def hide_banner(self):
        anim.reveal(self.banner, False)

    def go(self, key):
        self.stack.set_page(self.pages[key])
        self.hstack.setCurrentWidget(self.pages[key]._header_widget)
        self.page_title.setText(TITLES[key])
        for k, b in self.nav.items():
            set_prop(b, "active", "true" if k == key else "false")
        self.highlight.move_to(self.nav[key])
        if key == "history":
            self.p_hist.reload()
        if key == "settings":
            self.p_set.load()

    # ------------------------------------------------------------ estado
    def _update_status(self):
        pr = self.p_diag.problems()
        if pr:
            self.pill.setText(f"{len(pr)} pendência{'s' if len(pr) > 1 else ''}")
            self.pill.setIcon(theme.icon("data-warning"))
            set_prop(self.pill, "state", "warn")
            self.pill.setToolTip("Falta: " + ", ".join(pr) + ". Clique para ver o Diagnóstico.")
        else:
            self.pill.setText("Pronto para baixar")
            self.pill.setIcon(theme.icon("data-success"))
            set_prop(self.pill, "state", "ok")
            self.pill.setToolTip("Motor, FFmpeg e runtime JavaScript encontrados.")
        ei = engine.info()
        ff = "✓" if self.env.ffmpeg else "✕"
        js = self.env.js[0]["name"].capitalize() + " ✓" if self.env.js else "JavaScript ✕"
        folder = self.settings["download_dir"] if self.settings["folder_chosen"] else "não escolhida"
        self.status.setText(f"Pasta: {folder}   ·   Motor yt-dlp {ei['version']}"
                            f"{' (atualizado)' if ei['source'] == 'updated' else ''}   ·   FFmpeg {ff}   ·   {js}")

    def _update_title(self):
        act = [j for j in self.m.jobs if j.status in ACTIVE]
        if act:
            pct = sum(j.progress for j in act) / len(act)
            self.setWindowTitle(f"{pct:.0f}% · {len(act)} baixando — {APP_NAME}")
        else:
            self.setWindowTitle(APP_NAME)

    def _settings_saved(self):
        anim.set_enabled(self.settings["animations"])
        self._update_status()
        self.p_down.ck_direct.setChecked(self.settings["paste_action"] == "direct")
        self.p_diag.refresh(log=False)
        self.m.schedule()
        if self.settings["theme"] != self._theme:
            self.show_banner("O novo esquema de cores é aplicado ao reiniciar o GetScope.", "Reiniciar agora",
                             self.restart, "info", "system-reboot")

    # ------------------------------------------------------------ pasta dos downloads
    def choose_folder(self, first_run=False):
        from .folder_dialog import choose
        d = choose(self, self.settings, first_run)
        if d:
            self.p_set.load()
            self._update_status()
            if self.banner.isVisible() and getattr(self, "_folder_banner", False):
                self.hide_banner()
        return d

    def ensure_folder(self):
        """Antes de baixar: pergunta a pasta se ainda não foi escolhida e confere se o disco está montado."""
        if not self.settings["folder_chosen"]:
            return bool(self.choose_folder(first_run=True))
        return not self._folder_missing(warn=True)

    def _folder_missing(self, warn=False):
        from ..core import volumes
        v = volumes.missing_volume(self.settings["download_dir"])
        if v and warn:
            if v.get("device"):
                self.show_banner(f"O disco “{v['name']}”, onde ficam os downloads, não está montado.", "Montar",
                                 lambda: self._mount_folder_disk(v), "warn", "media-mount")
            else:
                self.show_banner(f"O disco “{v['name']}”, onde ficam os downloads, não está conectado ou montado.",
                                 "Escolher outra pasta", self.choose_folder, "warn", "document-open-folder")
            self._folder_banner = True
        return bool(v)

    def _mount_folder_disk(self, v):
        from ..core import volumes
        mp, err = volumes.mount(v["device"])
        if err:
            message(self, "Não foi possível montar o disco", err, "error")
            return
        self.hide_banner()
        self._update_status()
        if self._folder_missing(warn=True):  # montou em outro lugar (rótulo mudou?)
            return
        self.status.setText(f"Disco “{v['name']}” montado em {mp}.")

    def _check_folder(self):
        if not self.settings["folder_chosen"]:
            self.choose_folder(first_run=True)
        else:
            self._folder_missing(warn=True)

    def _first_run_hint(self):
        pr = self.p_diag.problems()
        if pr and not self.banner.isVisible():
            what = " e ".join(", ".join(pr).rsplit(", ", 1))
            self.show_banner(f"Falta {what} para baixar em todas as qualidades. Dá para resolver em um clique.",
                             "Abrir Diagnóstico", lambda: (self.go("diag"), self.hide_banner()), "warn",
                             "run-build")

    # ------------------------------------------------------------ análise
    def analyze(self, url):
        if self._analyzing:
            return
        if not self.ensure_folder():
            return
        self.p_down.set_busy(True)
        self.status.setText(f"Analisando {url} …")
        w = AnalyzeWorker(url, self.settings, self.env)
        w.sig.done.connect(lambda info: self._analyzed(url, info))
        w.sig.failed.connect(self._analyze_failed)
        self._analyzing = w
        QThreadPool.globalInstance().start(w)

    def _analyze_failed(self, msg, hint, raw):
        self._analyzing = None
        self.p_down.set_busy(False)
        self._update_status()
        self.p_diag.log("error", f"Análise: {raw}")
        message(self, "Não foi possível abrir o link", msg, "error", hint or None)

    def _analyzed(self, url, info):
        self._analyzing = None
        self.p_down.set_busy(False)
        self._update_status()
        direct = self.settings["paste_action"] == "direct"
        is_list = info.get("_type") in ("playlist", "multi_video") or (info.get("entries") is not None)
        if is_list:
            dlg = PlaylistDialog(self, info, self.settings, self.env, on_diag=lambda: self.go("diag"))
            if not dlg.entries:
                message(self, "Playlist vazia", "Não foram encontrados vídeos neste link.", "warn")
                return
            if not dlg.exec():
                return
            choice, folder, sub = dlg.result_data()
            subdir = safe_folder(info.get("title")) if sub else ""
            for e in dlg.selected():
                self.m.add(e["url"], choice, e["title"], site=e["site"], duration=e["duration"],
                           uploader=e["uploader"], thumb_url=e["thumb"], subdir=subdir, outdir=self._outdir(folder))
            self.p_down.url.clear()
            return
        if direct:
            choice = formats.choice_from_settings(self.settings)
            folder = self.settings["download_dir"]
        else:
            dlg = VideoDialog(self, info, self.settings, self.env, on_diag=lambda: self.go("diag"))
            if not dlg.exec():
                return
            choice, folder = dlg.result_data()
        self.m.add(info.get("webpage_url") or url, choice, info.get("title"), site=info.get("extractor_key"),
                   duration=info.get("duration"), uploader=info.get("uploader") or info.get("channel"),
                   thumb_url=formats.best_thumbnail(info), outdir=self._outdir(folder))
        self.p_down.url.clear()

    def _outdir(self, folder):
        folder = os.path.expanduser(folder or "")
        return "" if not folder or folder == self.settings["download_dir"] else folder

    def _redownload(self, x):
        self.m.add(x.get("url"), x.get("choice") or formats.choice_from_settings(self.settings), x.get("title"),
                   site=x.get("site"), uploader=x.get("uploader"), duration=x.get("duration"),
                   thumb_url=x.get("thumb_url"))
        self.go("downloads")

    # ------------------------------------------------------------ eventos
    def _job_finished(self, job):
        self.p_hist.reload()
        if not self.settings["notify_done"] or self.isActiveWindow():
            return
        title = "Download concluído" if job.status == "done" else "Falha no download"
        body = job.title if job.status == "done" else f"{job.title}\n{job.error or ''}"
        icon = os.path.join(paths.data_dir(), "getscope-claquete.png")  # nome muda junto com o ícone
        if not os.path.exists(icon):
            logo_pixmap(128).save(icon)
        try:
            subprocess.Popen(["notify-send", "-a", APP_NAME, "-i", icon, title, body], env=paths.clean_env(),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def _engine_updated(self, v):
        self._restart_ready = v
        self._update_status()
        self.show_banner(f"Motor do yt-dlp pronto: {v}. Reinicie o GetScope para usar a nova versão.",
                         "Reiniciar agora", self.restart, "ok", "system-reboot")

    def _app_available(self, rel):
        self.show_banner(f"GetScope {rel['version']} está disponível (você usa a {VERSION}).",
                         "Atualizar agora", lambda: (self.go("diag"), self.p_diag.install_app(rel)), "info",
                         "update-low")

    def _app_updated(self, v):
        self._restart_ready = v
        self.show_banner(f"GetScope {v} instalado. Reinicie para usar a versão nova.",
                         "Reiniciar agora", self.restart, "ok", "system-reboot")

    def restart(self):
        if [j for j in self.m.jobs if j.status in ACTIVE]:
            if not ask(self, "Reiniciar", "Há downloads em andamento.",
                       details="Eles serão pausados e continuam de onde pararam depois de reiniciar.",
                       yes="Reiniciar", yes_icon="system-reboot"):
                return
        if os.environ.get("APPIMAGE"):
            cmd = [os.environ["APPIMAGE"]]
        elif getattr(sys, "frozen", False):
            cmd = [sys.executable]
        else:
            cmd = [sys.executable, os.path.abspath(sys.argv[0])]
        self._shutdown()
        subprocess.Popen(cmd, env=paths.clean_env(), start_new_session=True)
        QApplication.instance().quit()

    def _app_state(self, state):
        if state != Qt.ApplicationActive or self.p_down.url.text().strip() or self._analyzing:
            return
        t = (QApplication.clipboard().text() or "").strip()
        if t and t != self._last_clip and t.startswith(("http://", "https://")) and "\n" not in t:
            self._last_clip = t
            self.p_down.url.setText(t)
            self.p_down.url.selectAll()
            self.status.setText("Link da área de transferência colado — clique em Analisar.")

    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md.hasUrls() or (md.hasText() and looks_like_url(md.text())):
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        url = md.urls()[0].toString() if md.hasUrls() else md.text().strip()
        if url.startswith("file:"):
            return
        self.go("downloads")
        self.p_down.url.setText(url)
        self.analyze(url)

    def refresh_all(self):
        self.p_diag.refresh()
        self.p_hist.reload()
        self._update_status()
        self.status.setText(self.status.text() + "   ·   verificado agora")

    def about(self):
        AboutDialog(self, self.env).exec()

    def _shutdown(self):
        self.m.pause_all()
        self.m.pool.waitForDone(4000)
        self.m.save_queue()

    def closeEvent(self, e):
        act = [j for j in self.m.jobs if j.status in ACTIVE]
        if act and not ask(self, "Sair do GetScope",
                           f"Há {len(act)} download{'s' if len(act) > 1 else ''} em andamento.",
                           details="Eles serão pausados e você pode retomar na próxima vez que abrir o GetScope.",
                           yes="Sair", yes_icon="window-close"):
            e.ignore()
            return
        self._shutdown()
        e.accept()
        if self.m.pool.activeThreadCount():
            os._exit(0)
