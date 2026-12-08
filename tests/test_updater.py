"""Atualização do GetScope pelas Releases do GitHub (sem rede: respostas simuladas)."""
import hashlib
import io
import os

import pytest

from getscope.core import updater

FAKE = b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\x00" * 64 + b"novo"


def release(data=FAKE, digest=True, tag="v9.0.0"):
    asset = {"name": "GetScope-9.0.0-x86_64.AppImage", "browser_download_url": "https://x/app", "size": len(data)}
    if digest:
        asset["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
    return updater.parse_release({"tag_name": tag, "html_url": "https://github.com/x", "body": "notas",
                                  "assets": [{"name": "outro.zip"}, asset]}, arch="x86_64")


class _Resp(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_versions():
    assert updater.parse_version("v1.10.2") == (1, 10, 2)
    assert updater.is_newer("1.2.0", "1.1.0") and not updater.is_newer("1.1.0", "1.1.0")
    assert not updater.is_newer("", "1.0.0") and not updater.is_newer("v1.0.9", "1.1.0")


def test_pick_asset():
    assets = [{"name": "GetScope-1.0.0-aarch64.AppImage"}, {"name": "GetScope-1.0.0-x86_64.appimage"}]
    assert updater.pick_asset(assets, "x86_64")["name"].endswith("x86_64.appimage")
    assert updater.pick_asset([{"name": "a.zip"}], "x86_64") is None
    r = release()
    assert r["version"] == "9.0.0" and r["newer"] and r["asset"]["name"].endswith(".AppImage")


def test_install_replaces_appimage(tmp_path, monkeypatch):
    target = tmp_path / "GetScope.AppImage"
    target.write_bytes(b"velho")
    os.chmod(target, 0o755)
    monkeypatch.setattr(updater.net, "urlopen", lambda *a, **k: _Resp(FAKE))
    seen = []
    assert updater.install(release(), progress=lambda a, b: seen.append(a), target=str(target)) == "9.0.0"
    assert target.read_bytes() == FAKE and os.access(target, os.X_OK) and seen
    assert [p.name for p in tmp_path.iterdir()] == ["GetScope.AppImage"]  # sem temporários


def test_install_rejects_bad_hash(tmp_path, monkeypatch):
    target = tmp_path / "GetScope.AppImage"
    target.write_bytes(b"velho")
    monkeypatch.setattr(updater.net, "urlopen", lambda *a, **k: _Resp(FAKE + b"adulterado"))
    with pytest.raises(RuntimeError, match="SHA-256"):
        updater.install(release(), target=str(target))
    assert target.read_bytes() == b"velho"


def test_install_rejects_non_appimage(tmp_path, monkeypatch):
    target = tmp_path / "GetScope.AppImage"
    target.write_bytes(b"velho")
    monkeypatch.setattr(updater.net, "urlopen", lambda *a, **k: _Resp(b"<html>erro</html>"))
    with pytest.raises(RuntimeError, match="AppImage"):
        updater.install(release(b"<html>erro</html>"), target=str(target))
    assert target.read_bytes() == b"velho"


def test_not_appimage(monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert updater.appimage_path() is None and not updater.can_self_update()
    with pytest.raises(RuntimeError, match="AppImage"):
        updater.install(release())
