"""Atualização do próprio GetScope pelas Releases do GitHub.

Consulta a release mais recente, baixa o AppImage, confere o SHA-256 (o GitHub informa o "digest" de cada
arquivo da release) e troca o AppImage em uso pelo novo, no mesmo caminho: atalhos e integrações continuam
funcionando. O processo em execução segue com a versão antiga até reiniciar.
"""
import hashlib
import json
import os
import platform
import tempfile

from ..app import VERSION
from . import net

REPO = "samgomes-tools/GetScope"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"


def parse_version(v):
    out = []
    for part in (v or "").strip().lstrip("vV").split("-")[0].split("."):
        if not part.isdigit():
            break
        out.append(int(part))
    return tuple(out)


def is_newer(tag, current=VERSION):
    new, cur = parse_version(tag), parse_version(current)
    return bool(new) and new > cur


def _arch():
    m = platform.machine().lower()
    return {"amd64": "x86_64", "arm64": "aarch64"}.get(m, m)


def pick_asset(assets, arch=None):
    """Escolhe o AppImage da arquitetura certa entre os arquivos da release."""
    arch = arch or _arch()
    imgs = [a for a in assets or [] if a.get("name", "").lower().endswith(".appimage")]
    for a in imgs:
        if arch in a["name"].lower():
            return a
    return imgs[0] if len(imgs) == 1 else None


def _sha_from(assets, asset):
    digest = asset.get("digest") or ""
    if digest.lower().startswith("sha256:"):
        return digest.split(":", 1)[1].lower()
    # alternativa: arquivo NOME.sha256 ou SHA256SUMS publicado junto
    names = {a.get("name", ""): a for a in assets}
    for cand in (asset["name"] + ".sha256", "SHA256SUMS", "SHA256SUMS.txt"):
        a = names.get(cand)
        if not a:
            continue
        with net.urlopen(a["browser_download_url"], timeout=20) as r:
            text = r.read(200000).decode("utf-8", "replace")
        for line in text.splitlines():
            parts = line.split()
            if parts and len(parts[0]) == 64 and (len(parts) == 1 or parts[-1].lstrip("*") == asset["name"]):
                return parts[0].lower()
    return None


def parse_release(data, arch=None):
    """Converte a resposta da API do GitHub no que o app precisa."""
    tag = data.get("tag_name") or ""
    assets = data.get("assets") or []
    asset = pick_asset(assets, arch)
    return {
        "version": tag.lstrip("vV"), "tag": tag, "name": data.get("name") or tag,
        "notes": (data.get("body") or "").strip(), "page": data.get("html_url") or PAGE,
        "asset": asset, "assets": assets,
        "newer": is_newer(tag),
    }


def latest_release():
    with net.urlopen(API, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    if data.get("draft") or data.get("prerelease"):
        return None
    return parse_release(data)


def appimage_path():
    """Caminho do AppImage em uso (variável APPIMAGE definida pelo runtime), ou None."""
    p = os.environ.get("APPIMAGE")
    return p if p and os.path.isfile(p) else None


def can_self_update():
    p = appimage_path()
    return bool(p) and os.access(p, os.W_OK) and os.access(os.path.dirname(p), os.W_OK)


def _looks_like_appimage(path):
    with open(path, "rb") as f:
        head = f.read(16)
    return head[:4] == b"\x7fELF" and head[8:11] == b"AI\x02"


def install(release, progress=None, target=None):
    """Baixa o AppImage da release, confere e troca o arquivo em uso. Devolve a versão instalada."""
    target = target or appimage_path()
    asset = release.get("asset")
    if not target:
        raise RuntimeError("O GetScope não está rodando como AppImage; baixe a versão nova pelo GitHub.")
    if not asset:
        raise RuntimeError("A release não tem um AppImage para este computador.")
    expected = _sha_from(release.get("assets") or [], asset)
    folder = os.path.dirname(os.path.abspath(target))
    fd, tmp = tempfile.mkstemp(prefix=".GetScope-update-", dir=folder)
    h = hashlib.sha256()
    try:
        with os.fdopen(fd, "wb") as out, net.urlopen(asset["browser_download_url"], timeout=60) as r:
            total = int(r.headers.get("Content-Length") or asset.get("size") or 0)
            done = 0
            while True:
                chunk = r.read(262144)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done, total)
        if expected and h.hexdigest() != expected:
            raise RuntimeError("O arquivo baixado não confere com o SHA-256 da release. Nada foi alterado.")
        if not _looks_like_appimage(tmp):
            raise RuntimeError("O arquivo baixado não é um AppImage válido. Nada foi alterado.")
        mode = os.stat(target).st_mode & 0o777 if os.path.exists(target) else 0o755
        os.chmod(tmp, mode | 0o755)
        os.replace(tmp, target)
        return release["version"]
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
