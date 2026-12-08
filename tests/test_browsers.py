"""Cookies de navegador instalado por Flatpak (perfil fora de ~/.config)."""
import hashlib
import importlib
import os
import sqlite3


def _chrome_db(path, cookies):
    from yt_dlp.aes import aes_cbc_encrypt_bytes
    key = hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1, 16)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE meta (key TEXT, value TEXT)")
    con.execute("INSERT INTO meta VALUES ('version', '24')")
    con.execute("CREATE TABLE cookies (host_key TEXT, name TEXT, value TEXT, encrypted_value BLOB, path TEXT, "
                "expires_utc INTEGER, is_secure INTEGER)")
    for host, name, val in cookies:
        plain = hashlib.sha256(host.encode()).digest() + val.encode()
        enc = b"v10" + aes_cbc_encrypt_bytes(plain, key, b" " * 16)
        con.execute("INSERT INTO cookies VALUES (?, ?, '', ?, '/', 0, 1)", (host, name, enc))
    con.commit()
    con.close()


def _load(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    from getscope.core import browsers
    return importlib.reload(browsers)


def test_chrome_flatpak(monkeypatch, tmp_path):
    root = tmp_path / ".var/app/com.google.Chrome/config/google-chrome"
    _chrome_db(str(root / "Default/Cookies"), [(".youtube.com", "SAPISID", "abc"), (".google.com", "NID", "x")])
    b = _load(monkeypatch, tmp_path)
    kind, found, _ = b.find("chrome")
    assert kind == "Flatpak" and found == str(root)
    r = b.probe("chrome", fresh=True)
    assert r["error"] == "" and r["count"] == 2 and r["failed"] == 0 and r["youtube_login"]
    spec = b.ytdlp_spec("chrome")
    assert spec[0] == "chrome" and spec[1] == str(root)
    text, kind = b.describe(r)
    assert "Flatpak" in text and kind == "ok"


def test_native_preferred_when_newer(monkeypatch, tmp_path):
    flat = tmp_path / ".var/app/com.google.Chrome/config/google-chrome/Default/Network/Cookies"
    native = tmp_path / ".config/google-chrome/Default/Cookies"
    _chrome_db(str(flat), [(".a.com", "x", "1")])
    _chrome_db(str(native), [(".a.com", "x", "1")])
    os.utime(flat, (1, 1))
    b = _load(monkeypatch, tmp_path)
    assert b.find("chrome")[0] == ""
    assert b.ytdlp_spec("chrome")[1] is None  # pasta padrão: o yt-dlp acha sozinho


def test_not_found(monkeypatch, tmp_path):
    b = _load(monkeypatch, tmp_path)
    r = b.probe("brave", fresh=True)
    assert r["error"] == "not_found"
    assert "Flatpak" in b.describe(r)[0]
    assert b.ytdlp_spec("brave") == ("brave",)
