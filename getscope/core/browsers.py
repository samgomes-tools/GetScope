"""Cookies do navegador: acha o perfil também quando o navegador foi instalado por Flatpak ou Snap
e descobre qual chaveiro (KWallet, GNOME Keyring...) o navegador usou para criptografar os cookies.

O yt-dlp sozinho só procura na pasta da instalação normal (~/.config/google-chrome etc.)."""
import glob
import os
import re
import threading

from . import engine

_HOME = os.path.expanduser("~")
_CONFIG = os.environ.get("XDG_CONFIG_HOME") or os.path.join(_HOME, ".config")


def _flatpak(app_id, sub):
    return os.path.join(_HOME, ".var", "app", app_id, "config", sub)


# (tipo de instalação, pasta de dados) de cada navegador baseado no Chromium
CHROMIUM_DIRS = {
    "chrome": [("", os.path.join(_CONFIG, "google-chrome")),
               ("Flatpak", _flatpak("com.google.Chrome", "google-chrome")),
               ("Flatpak", _flatpak("com.google.ChromeDev", "google-chrome-unstable")),
               ("", os.path.join(_CONFIG, "google-chrome-beta")),
               ("", os.path.join(_CONFIG, "google-chrome-unstable"))],
    "chromium": [("", os.path.join(_CONFIG, "chromium")),
                 ("Flatpak", _flatpak("org.chromium.Chromium", "chromium")),
                 ("Flatpak", _flatpak("io.github.ungoogled_software.ungoogled_chromium", "chromium")),
                 ("Snap", os.path.join(_HOME, "snap", "chromium", "common", "chromium"))],
    "brave": [("", os.path.join(_CONFIG, "BraveSoftware", "Brave-Browser")),
              ("Flatpak", _flatpak("com.brave.Browser", os.path.join("BraveSoftware", "Brave-Browser"))),
              ("Snap", os.path.join(_HOME, "snap", "brave", "current", ".config", "BraveSoftware",
                                    "Brave-Browser"))],
    "edge": [("", os.path.join(_CONFIG, "microsoft-edge")),
             ("Flatpak", _flatpak("com.microsoft.Edge", "microsoft-edge"))],
    "opera": [("", os.path.join(_CONFIG, "opera")),
              ("Flatpak", _flatpak("com.opera.Opera", "opera")),
              ("Snap", os.path.join(_HOME, "snap", "opera", "current", ".config", "opera"))],
    "vivaldi": [("", os.path.join(_CONFIG, "vivaldi")),
                ("Flatpak", _flatpak("com.vivaldi.Vivaldi", "vivaldi"))],
}

# o Firefox Flatpak/Snap o próprio yt-dlp já encontra; aqui só para mostrar onde está
FIREFOX_DIRS = [("", os.path.join(_HOME, ".mozilla", "firefox")),
                ("", os.path.join(_CONFIG, "mozilla", "firefox")),
                ("Flatpak", os.path.join(_HOME, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox")),
                ("Flatpak", os.path.join(_HOME, ".var", "app", "org.mozilla.firefox", "config", "mozilla",
                                         "firefox")),
                ("Snap", os.path.join(_HOME, "snap", "firefox", "common", ".mozilla", "firefox"))]

KEYRINGS = (None, "KWALLET6", "KWALLET5", "GNOMEKEYRING", "BASICTEXT")


def _newest_cookie_db(root, name):
    pats = (name, os.path.join("*", name), os.path.join("*", "Network", name), os.path.join("Network", name))
    files = [f for p in pats for f in glob.glob(os.path.join(glob.escape(root), p))]
    files = [f for f in files if os.path.isfile(f)]
    return max(files, key=os.path.getmtime) if files else None


def find(browser):
    """Instalação usada mais recentemente: (tipo, pasta, arquivo de cookies) ou None."""
    if browser == "firefox":
        dirs, name = FIREFOX_DIRS, "cookies.sqlite"
    else:
        dirs, name = CHROMIUM_DIRS.get(browser, []), "Cookies"
    found = []
    for kind, root in dirs:
        if os.path.isdir(root):
            db = _newest_cookie_db(root, name)
            if db:
                found.append((os.path.getmtime(db), kind, root, db))
    if not found:
        return None
    _, kind, root, db = max(found)
    return kind, root, db


class _Log:
    def __init__(self):
        self.lines = []

    def _add(self, msg, *a, **k):
        self.lines.append(str(msg))

    debug = info = warning = error = _add


def _extract(browser, profile, keyring):
    engine.ytdlp()
    from yt_dlp import cookies as ytc
    log = _Log()
    try:
        jar = ytc.extract_cookies_from_browser(browser, profile, log, keyring=keyring)
    except Exception as e:  # noqa: BLE001 — banco não encontrado, chaveiro indisponível etc.
        return None, 0, str(e)
    failed = 0
    for line in log.lines:
        m = re.search(r"\((\d+) could not be decrypted\)", line)
        if m:
            failed = int(m.group(1))
    return jar, failed, ""


_cache = {}
_lock = threading.Lock()


def probe(browser, fresh=False):
    """Lê os cookies uma vez, testando os chaveiros até achar o que funciona.
    Devolve dict: browser, kind, root, keyring, count, failed, youtube_login, error."""
    with _lock:
        if not fresh and browser in _cache:
            return _cache[browser]
        loc = find(browser)
        res = {"browser": browser, "kind": "", "root": "", "keyring": None, "count": 0, "failed": 0,
               "youtube_login": False, "error": ""}
        if loc is None:
            res["error"] = "not_found"
            _cache[browser] = res
            return res
        res["kind"], res["root"], _ = loc
        # perfil por caminho só é preciso fora da pasta padrão (Flatpak, Snap, beta...)
        profile = None if (browser == "firefox" and not res["kind"]) else res["root"]
        if browser != "firefox" and res["root"] == CHROMIUM_DIRS[browser][0][1]:
            profile = None
        res["profile"] = profile
        best = None
        for kr in (KEYRINGS if browser != "firefox" else (None,)):
            jar, failed, err = _extract(browser, profile, kr)
            if jar is None:
                res["error"] = res["error"] or err
                continue
            if best is None or failed < best[1]:
                best = (jar, failed, kr)
            if failed == 0:
                break
        if best:
            jar, failed, kr = best
            res.update(keyring=kr, count=len(jar), failed=failed, error="")
            res["youtube_login"] = any(c.domain.endswith("youtube.com") and c.name in ("SAPISID", "LOGIN_INFO",
                                                                                         "__Secure-3PAPISID")
                                       for c in jar)
        _cache[browser] = res
        return res


def forget():
    with _lock:
        _cache.clear()


def ytdlp_spec(browser):
    """Valor para a opção cookiesfrombrowser do yt-dlp (navegador, perfil, chaveiro, container)."""
    if not browser:
        return None
    r = probe(browser)
    if r["error"] == "not_found":
        return (browser,)  # deixa o yt-dlp dar o erro dele, que vira a mensagem amigável
    return (browser, r.get("profile"), r["keyring"], None)


def describe(r):
    """Texto curto para a tela de Configurações."""
    from .settings import COOKIE_BROWSERS
    name = dict(COOKIE_BROWSERS).get(r["browser"], r["browser"])
    if r["error"] == "not_found":
        return f"{name} não foi encontrado (procurei na instalação normal, Flatpak e Snap).", "error"
    where = f"{name} ({r['kind']})" if r["kind"] else name
    if r["error"]:
        return f"Encontrei o {where}, mas não consegui ler os cookies: {r['error']}", "error"
    txt = f"{where}: {r['count']} cookies lidos"
    if r["failed"]:
        txt += f", {r['failed']} não puderam ser descriptografados"
    txt += ". " + ("Você está logado no YouTube." if r["youtube_login"]
                   else "Não achei login do YouTube nesse navegador.")
    kind = "ok" if r["youtube_login"] and not r["failed"] else "warn"
    return txt, kind
