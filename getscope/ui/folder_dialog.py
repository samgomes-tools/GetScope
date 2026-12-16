"""Janela "Onde salvar os downloads?": pastas pessoais e os outros discos do sistema (HDs, SSDs, pendrives),
montados ou não. Aparece na primeira vez que o GetScope abre e em Configurações."""
import os
import threading

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QVBoxLayout, QWidget)

from scopekit import anim, theme
from scopekit.ui import MessageBar, ScopeDialog, btn

from ..core import deps, paths, volumes

SUBFOLDER = "GetScope"


class _Row(QWidget):
    def __init__(self, icon, title, sub, action=None):
        super().__init__()
        self.setAttribute(Qt.WA_TransparentForMouseEvents, action is None)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(theme.color_pixmap(icon, 32))
        ic.setFixedSize(32, 32)
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        col.addWidget(t)
        self.sub = QLabel(sub)
        self.sub.setObjectName("Muted")
        col.addWidget(self.sub)
        lay.addLayout(col, 1)
        if action:
            lay.addWidget(action)


class FolderDialog(ScopeDialog):
    _mounted = Signal(object, object, object)  # item, ponto de montagem, erro

    def __init__(self, parent, current="", first_run=False):
        super().__init__(parent, "Onde salvar os downloads?" if first_run else "Pasta dos downloads",
                         "Escolha onde o GetScope vai salvar os vídeos e áudios. Pode ser em outro HD, SSD ou "
                         "pendrive. Dá para mudar depois em Configurações.", width=640,
                         heading="Onde salvar os downloads?")
        self.list = QListWidget()
        self.list.setObjectName("Places")
        self.list.setMinimumHeight(400)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.currentItemChanged.connect(self._picked)
        self.body.addWidget(self.list, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        lb = QLabel("Pasta:")
        row.addWidget(lb)
        self.ed = QLineEdit()
        self.ed.textChanged.connect(self._check)
        row.addWidget(self.ed, 1)
        row.addWidget(btn("Procurar…", None, self._browse, "Escolher uma pasta dentro do local selecionado",
                          icon="document-open-folder"))
        self.body.addLayout(row)
        self.ck_sub = QCheckBox(f"Salvar numa subpasta “{SUBFOLDER}”")
        self.ck_sub.toggled.connect(self._check)
        self.body.addWidget(self.ck_sub)
        self.msg = MessageBar(closable=False)
        self.msg.hide()
        self.body.addWidget(self.msg)

        self.ok = self.add_button("Usar esta pasta", "primary", self._accept, icon="dialog-ok")
        self.ok.setDefault(True)
        self.add_button("Depois" if first_run else "Cancelar", None, self.reject, icon="dialog-cancel")
        self._mounted.connect(self._after_mount)
        self._fill(current)

    # ------------------------------------------------------------ lista
    def _header(self, text):
        it = QListWidgetItem(text)
        it.setFlags(Qt.NoItemFlags)
        f = it.font()
        f.setBold(True)
        it.setFont(f)
        it.setSizeHint(QSize(0, 30))
        self.list.addItem(it)

    def _add(self, icon, title, sub, path=None, vol=None, action=None):
        it = QListWidgetItem()
        it.setData(Qt.UserRole, path)
        it.setData(Qt.UserRole + 1, vol)
        it.setSizeHint(QSize(0, 52))
        self.list.addItem(it)
        self.list.setItemWidget(it, _Row(icon, title, sub, action))
        return it

    def _fill(self, current):
        self.list.clear()
        self._header("Pasta pessoal")
        home = os.path.expanduser("~")
        places = [("folder-videos", "Vídeos", paths.videos_dir()),
                  ("folder-download", "Downloads", paths.user_dir("DOWNLOAD", ("Downloads", "Transferências"))),
                  ("folder-music", "Músicas", paths.user_dir("MUSIC", ("Músicas", "Music"))),
                  ("user-home", "Pasta pessoal", home)]
        first = None
        for icon, title, p in places:
            if p:
                it = self._add(icon, title, p.replace(home, "~", 1) if p != home else p, p)
                first = first or it
        vols = volumes.list_volumes()
        if vols:
            self._header("Outros discos")
        for v in vols:
            icon = "drive-removable-media" if v["removable"] else "drive-harddisk"
            if v["mountpoint"]:
                sub = f"{v['mountpoint']}  ·  {volumes.human(v['free'])} livres de {volumes.human(v['size'])}"
                self._add(icon, v["name"], sub, v["mountpoint"], v)
            else:
                b = btn("Montar", None, None, "Montar o disco para poder salvar nele", icon="media-mount")
                it = self._add(icon, v["name"], f"Não montado  ·  {volumes.human(v['size'])}  ·  {v['fstype']}",
                               None, v, b)
                b.clicked.connect(lambda _=False, it=it: self._mount(it))
        # pasta atual: seleciona o local que a contém, ou mostra só o caminho
        cur = os.path.expanduser(current or "")
        best = None
        for i in range(self.list.count()):
            p = self.list.item(i).data(Qt.UserRole)
            if p and cur and (cur == p or cur.startswith(p.rstrip("/") + "/")):
                if best is None or len(p) > len(best.data(Qt.UserRole)):
                    best = self.list.item(i)
        self.list.setCurrentItem(best or first)
        if cur:
            sub = cur.endswith("/" + SUBFOLDER)
            self.ck_sub.setChecked(sub)
            self.ed.setText(os.path.dirname(cur) if sub else cur)

    def _picked(self, it, _prev=None):
        if it is None:
            return
        p = it.data(Qt.UserRole)
        if p:
            self.ed.setText(p)
        elif it.data(Qt.UserRole + 1):
            self._mount(it)

    # ------------------------------------------------------------ montar
    def _mount(self, it):
        v = it.data(Qt.UserRole + 1)
        w = self.list.itemWidget(it)
        w.sub.setText("Montando… (o sistema pode pedir a sua senha)")

        def work():
            mp, err = volumes.mount(v["device"])
            self._mounted.emit(it, mp, err)
        threading.Thread(target=work, daemon=True).start()

    def _after_mount(self, it, mp, err):
        v = it.data(Qt.UserRole + 1)
        w = self.list.itemWidget(it)
        if err or not mp:
            w.sub.setText(f"Não montado  ·  {volumes.human(v['size'])}")
            self._show(f"Não foi possível montar “{v['name']}”: {err}", "error")
            return
        v = dict(v, mountpoint=mp)
        it.setData(Qt.UserRole, mp)
        it.setData(Qt.UserRole + 1, v)
        try:
            free = volumes.shutil.disk_usage(mp).free
        except OSError:
            free = 0
        w.sub.setText(f"{mp}  ·  {volumes.human(free)} livres de {volumes.human(v['size'])}")
        if self.list.currentItem() is it:
            self.ed.setText(mp)
        else:
            self.list.setCurrentItem(it)

    # ------------------------------------------------------------ pasta
    def path(self):
        p = os.path.expanduser(self.ed.text().strip())
        if p and self.ck_sub.isChecked() and os.path.basename(p.rstrip("/")) != SUBFOLDER:
            p = os.path.join(p, SUBFOLDER)
        return p

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Escolher pasta", self.ed.text() or os.path.expanduser("~"))
        if d:
            self.ed.setText(d)

    def _show(self, text, kind, button=None, action=None, icon=None):
        was = self.msg.isVisible()
        self.msg.set_message(text, kind, button, action, icon)
        if not was:
            self.msg.hide()
            anim.reveal(self.msg, True)

    def _check(self):
        p = self.path()
        ok = bool(p) and os.path.isabs(p)
        if not ok:
            anim.reveal(self.msg, False)
        elif volumes.missing_volume(p):
            self._show("O disco dessa pasta não está montado. Selecione ele na lista para montar.", "warn")
            ok = False
        elif volumes.needs_permission(p):
            self._show("Você não tem permissão para gravar aqui (comum na raiz de discos Linux, como ext4 e btrfs). "
                       f"Dá para criar a pasta “{SUBFOLDER}” com você como dono; o sistema pede a senha.",
                       "warn", "Criar pasta", self._make_owned, "document-open-folder")
            ok = False
        else:
            anim.reveal(self.msg, False)
        self.ok.setEnabled(ok)

    def _make_owned(self):
        base = os.path.expanduser(self.ed.text().strip())
        target = base if os.path.basename(base.rstrip("/")) == SUBFOLDER else os.path.join(base, SUBFOLDER)
        err = volumes.make_owned_folder(target)
        if err:
            self._show(f"Não foi possível criar a pasta: {err}", "error")
            return
        self.ck_sub.setChecked(False)
        self.ed.setText(target)

    def _accept(self):
        p = self.path()
        try:
            os.makedirs(p, exist_ok=True)
        except OSError as e:
            self._show(f"Não foi possível usar essa pasta: {e.strerror or e}", "error")
            return
        if not deps.writable(p):
            self._check()
            return
        self.chosen = p
        self.accept()


def choose(parent, settings, first_run=False):
    """Mostra a janela e grava a escolha. Devolve a pasta, ou None se cancelou."""
    d = FolderDialog(parent, settings["download_dir"] if settings.get("folder_chosen") else "", first_run)
    if d.exec():
        settings.update({"download_dir": d.chosen, "folder_chosen": True})
        return d.chosen
    return None
