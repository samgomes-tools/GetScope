"""Abre a janela e os diálogos com dados simulados (sem rede)."""
from PySide6.QtCore import Qt

from getscope.core import formats
from getscope.core.settings import Settings

INFO = {
    "title": "Vídeo de teste", "uploader": "Canal", "duration": 754, "extractor_key": "Youtube",
    "view_count": 12345, "upload_date": "20261101", "webpage_url": "https://www.youtube.com/watch?v=x",
    "formats": [{"vcodec": "none", "acodec": "opus", "filesize": 3_000_000},
                {"height": 2160, "vcodec": "vp9", "acodec": "none", "filesize": 400_000_000},
                {"height": 1080, "vcodec": "avc1", "acodec": "none", "filesize": 90_000_000},
                {"height": 720, "vcodec": "avc1", "acodec": "none", "filesize": 40_000_000}],
}
PLAYLIST = {"_type": "playlist", "title": "Minha playlist", "uploader": "Canal", "extractor_key": "YoutubeTab",
            "entries": [{"url": f"https://www.youtube.com/watch?v=id{i}", "title": f"Item {i}", "duration": 60 * i,
                         "ie_key": "Youtube"} for i in range(1, 6)]}


def test_window_pages(home_env, qapp):
    from getscope.ui.window import MainWindow
    w = MainWindow(startup_checks=False)
    for k in ("downloads", "history", "diag", "settings"):
        w.go(k)
        assert w.stack.currentWidget() is w.pages[k]
    w.m.add("https://example.com/a", formats.choice_from_settings(w.settings), "A", start=False)
    assert w.p_down.list.count() == 1
    w.p_down.list.setCurrentRow(0)
    assert w.p_down.s_main.text() == "Retomar"
    row = w.p_down.rows[w.m.jobs[0].id]
    assert row.selected and row.b_main.toolTip() == "Retomar"
    w.m.remove(w.m.jobs[0].id)
    assert w.p_down.list.count() == 0
    w.m.save_queue()
    w.close()


def test_video_dialog(home_env, qapp):
    from getscope.core.jobs import Env
    from getscope.ui.dialogs import VideoDialog
    s = Settings()
    s.update({"quality": 1080})
    d = VideoDialog(None, INFO, s, Env())
    labels = [d.opts.cb_quality.itemText(i) for i in range(d.opts.cb_quality.count())]
    assert labels[0].startswith("Melhor disponível (2160p 4K)")
    assert any(x.startswith("1080p") for x in labels)
    c, folder = d.result_data()
    assert c["quality"] == 1080 and folder == s["download_dir"]
    d.opts.rb_audio.setChecked(True)
    assert d.result_data()[0]["mode"] == "audio"


def test_playlist_dialog(home_env, qapp):
    from getscope.core.jobs import Env
    from getscope.ui.dialogs import PlaylistDialog
    d = PlaylistDialog(None, PLAYLIST, Settings(), Env())
    assert len(d.entries) == 5 and "5 itens" in d.ok.text()
    d.tree.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    assert len(d.selected()) == 4 and "4 itens" in d.ok.text()
    d._mark(False)
    assert not d.ok.isEnabled()


def test_about(home_env, qapp):
    from getscope.core.jobs import Env
    from getscope.ui.dialogs import AboutDialog
    d = AboutDialog(None, Env())
    from PySide6.QtWidgets import QLabel
    texts = " ".join(lb.text() for lb in d.findChildren(QLabel))
    assert "Samuel Gomes" in texts and "steam" not in texts.lower()


def test_header_actions_follow_page(home_env, qapp):
    from getscope.ui.window import MainWindow
    w = MainWindow(startup_checks=False)
    for k, p in w.pages.items():
        w.go(k)
        assert w.hstack.currentWidget() is p._header_widget
    w.close()


def test_animations_respect_kde_factor(tmp_path, qapp):
    from scopekit import anim
    f = tmp_path / "kdeglobals"
    f.write_text("[KDE]\nAnimationDurationFactor=0\n")
    try:
        anim.set_enabled(True, str(f))
        assert not anim.enabled() and anim.ms(anim.LONG) == 0
        f.write_text("[KDE]\nAnimationDurationFactor=0.5\n")
        anim.set_enabled(True, str(f))
        assert anim.ms(anim.LONG) == 100
        anim.set_enabled(False, str(f))
        assert not anim.enabled()
    finally:
        anim.set_enabled(True, str(tmp_path / "nada"))
    assert anim.ms(anim.LONG) == 200


def test_first_run_asks_folder(home_env, qapp, monkeypatch, tmp_path):
    """Sem pasta escolhida, analisar um link pergunta onde salvar; cancelar não analisa."""
    from getscope.ui import folder_dialog
    from getscope.ui.window import MainWindow
    w = MainWindow(startup_checks=False)
    assert w.settings["folder_chosen"] is False
    asked = []
    monkeypatch.setattr(folder_dialog, "choose", lambda *a, **k: asked.append(k) or None)
    w.analyze("https://example.com/v")
    assert len(asked) == 1
    assert not w._analyzing
    target = str(tmp_path / "HD" / "Videos")

    def pick(parent, settings, first_run=False):
        settings.update({"download_dir": target, "folder_chosen": True})
        return target
    monkeypatch.setattr(folder_dialog, "choose", pick)
    w.choose_folder()
    assert w.settings["folder_chosen"] and w.p_set.ed_dir.text() == target
    assert w.ensure_folder() is True
    w.close()


def test_folder_dialog(home_env, qapp, monkeypatch, tmp_path):
    from getscope.core import volumes
    from getscope.ui.folder_dialog import FolderDialog
    monkeypatch.setattr(volumes, "list_volumes", lambda tree=None: [])
    d = FolderDialog(None, "")
    assert d.ok.isEnabled() and d.ed.text()
    d.ed.setText(str(tmp_path / "x"))
    d.ck_sub.setChecked(True)
    assert d.path().endswith("/x/GetScope")
    d._accept()
    assert d.chosen == str(tmp_path / "x" / "GetScope") and (tmp_path / "x" / "GetScope").is_dir()
    d.ed.setText("/run/media/ninguem/HD")  # disco que não está montado
    assert not d.ok.isEnabled()
