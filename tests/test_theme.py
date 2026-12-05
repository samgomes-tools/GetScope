"""Tema no padrão KDE: leitura do esquema de cores do Plasma e ícones Breeze embutidos."""
from scopekit import theme

KDEGLOBALS = """[General]
AccentColor=233,100,58
font=Inter,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1

[Colors:Window]
BackgroundNormal=239,240,241
BackgroundAlternate=227,229,231
ForegroundNormal=35,38,41
ForegroundInactive=112,125,138

[Colors:View]
BackgroundNormal=255,255,255
ForegroundNegative=218,68,83
"""


def test_kde_scheme_is_read(tmp_path):
    f = tmp_path / "kdeglobals"
    f.write_text(KDEGLOBALS)
    p = theme.kde_scheme(str(f))
    assert p["window"] == "#eff0f1" and p["view"] == "#ffffff" and p["text"] == "#232629"
    assert p["accent"] == "#e9643a"  # cor de destaque escolhida pelo usuário
    assert p["_font"] == "Inter" and p["_font_size"] == 11.0
    assert p["positive"] == theme.BREEZE_LIGHT["positive"]  # o que falta vem do Breeze Claro


def test_use_modes(tmp_path):
    f = tmp_path / "kdeglobals"
    f.write_text(KDEGLOBALS)
    try:
        theme.use("auto", str(f))
        assert not theme.DARK and theme.ACCENT == "#e9643a"
        theme.use("dark", str(f))  # escolha manual ignora o sistema
        assert theme.DARK and theme.BG == theme.BREEZE_DARK["window"]
        theme.use("auto", str(tmp_path / "nao-existe"))
        assert theme.BG in (theme.BREEZE_DARK["window"], theme.BREEZE_LIGHT["window"])
    finally:
        theme.use("dark")


def test_broken_kdeglobals(tmp_path):
    f = tmp_path / "kdeglobals"
    f.write_text("[Colors:Window]\nBackgroundNormal=lixo\n")
    assert theme.kde_scheme(str(f)) is None


def test_icons_and_qss(qapp):
    for name in ("download", "view-history", "configure", "help-about", "dialog-warning", "data-success"):
        assert not theme.icon(name).isNull(), name
        assert not theme.pixmap(name, 22).isNull(), name
    qss = theme.build_qss()
    assert theme.ACCENT in qss and "QPushButton" in qss
