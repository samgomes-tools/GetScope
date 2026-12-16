"""Discos do sistema: HDs/SSDs internos, partições e pendrives, montados ou não.

Lê o `lsblk` e monta pelo `udisksctl` (o mesmo que o Dolphin usa; o Plasma pede a senha se precisar)."""
import json
import os
import shutil
import subprocess

from . import paths

# pontos de montagem do sistema, que não fazem sentido como destino
_SYSTEM = ("/", "/boot", "/boot/efi", "/efi", "/home", "/var", "/usr", "/opt", "/srv", "/tmp", "/recovery")
_SKIP_FS = {"", "swap", "crypto_LUKS", "LVM2_member", "linux_raid_member", "squashfs", "iso9660", "udf",
            "zfs_member", "bcache"}
# pastas onde ficam discos montados pelo usuário
MEDIA_ROOTS = ("/run/media/", "/media/", "/mnt/")


def _run(cmd, timeout=10):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=paths.clean_env())


def _lsblk():
    try:
        out = _run(["lsblk", "-J", "-b", "-o", "NAME,PATH,LABEL,SIZE,FSTYPE,MOUNTPOINT,RM,HOTPLUG,TYPE,MODEL,UUID"])
        return json.loads(out.stdout).get("blockdevices", []) if out.returncode == 0 else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def _flatten(devs, disk=None):
    for d in devs:
        top = disk or d
        yield d, top
        yield from _flatten(d.get("children") or [], top)


def _is_system_mount(mp):
    if not mp or mp == "[SWAP]":
        return True
    if mp in _SYSTEM:
        return True
    return mp.startswith(("/snap/", "/var/", "/usr/", "/boot/", "/sys", "/proc", "/dev"))


def human(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB", "MB") else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1000


def list_volumes(tree=None):
    """Partições que podem receber downloads. Cada uma: dict com
    name (nome para mostrar), device, mountpoint (ou None), size, free, removable, fstype, uuid, label."""
    tree = _lsblk() if tree is None else tree
    vols = []
    for d, disk in _flatten(tree):
        if d.get("type") not in ("part", "crypt", "lvm", "disk", "md"):
            continue
        if d.get("children"):  # disco com partições: as partições é que contam
            continue
        fs = d.get("fstype") or ""
        mp = d.get("mountpoint")
        if fs in _SKIP_FS or (mp and _is_system_mount(mp)) or mp == "[SWAP]":
            continue
        if not mp and fs == "vfat" and int(d.get("size") or 0) < 2 ** 30 and not (d.get("rm") or d.get("hotplug")):
            continue  # partição EFI/boot
        removable = bool(disk.get("rm") or disk.get("hotplug") or d.get("rm") or d.get("hotplug"))
        free = None
        if mp:
            try:
                free = shutil.disk_usage(mp).free
            except OSError:
                pass
        size = int(d.get("size") or 0)
        label = d.get("label") or ""
        model = (disk.get("model") or "").strip()
        name = label or (f"{model} ({human(size)})" if model else f"Disco de {human(size)}")
        vols.append({"name": name, "label": label, "device": d.get("path") or f"/dev/{d.get('name')}",
                     "mountpoint": mp, "size": size, "free": free, "removable": removable, "fstype": fs,
                     "uuid": d.get("uuid") or "", "model": model})
    vols.sort(key=lambda v: (v["mountpoint"] is None, v["removable"], v["name"].lower()))
    return vols


def mount(device):
    """Monta com o udisksctl. Devolve (ponto de montagem, erro)."""
    if not shutil.which("udisksctl"):
        return None, "O udisksctl não está instalado (pacote udisks2)."
    try:
        out = _run(["udisksctl", "mount", "-b", device], timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)
    if out.returncode != 0:
        err = (out.stderr or out.stdout).strip()
        if "AlreadyMounted" in err:
            for v in list_volumes():
                if v["device"] == device and v["mountpoint"]:
                    return v["mountpoint"], None
        return None, err or "Não foi possível montar o disco."
    # "Mounted /dev/sdb1 at /run/media/samuel/HD."
    txt = out.stdout.strip().rstrip(".")
    if " at " in txt:
        return txt.split(" at ", 1)[1], None
    for v in list_volumes():
        if v["device"] == device and v["mountpoint"]:
            return v["mountpoint"], None
    return None, "O disco foi montado, mas não achei onde."


def on_media(path):
    return os.path.abspath(path or "").startswith(MEDIA_ROOTS)


def missing_volume(path, vols=None):
    """Se a pasta fica num disco que não está montado agora, devolve esse disco (dict) — ou um dict só com
    'name' quando não dá para saber qual é. None quando a pasta está acessível."""
    path = os.path.abspath(os.path.expanduser(path or ""))
    if not path or os.path.isdir(path) or not on_media(path):
        return None
    # o disco ainda está montado e só a pasta sumiu: deixa criar
    p = path
    while p not in ("/", "") and not os.path.ismount(p):
        p = os.path.dirname(p)
    if p not in ("/", "") and os.path.ismount(p) and p != "/mnt":
        return None
    parts = path.split("/")
    # /run/media/USUÁRIO/RÓTULO/...  ou  /media/USUÁRIO/RÓTULO/...  ou  /media/RÓTULO  ou  /mnt/RÓTULO
    if path.startswith("/run/media/"):
        label = parts[4] if len(parts) > 4 else ""
    elif path.startswith("/media/"):
        label = parts[3] if len(parts) > 3 and parts[2] == os.environ.get("USER", "") else parts[2]
    else:
        label = parts[2] if len(parts) > 2 else ""
    for v in (list_volumes() if vols is None else vols):
        if not v["mountpoint"] and label and label in (v["label"], v["uuid"]):
            return v
    return {"name": label or path, "device": None}


def needs_permission(path):
    """Pasta existente (ou a mais próxima que existe) sem permissão de escrita."""
    p = os.path.abspath(os.path.expanduser(path or ""))
    while p and not os.path.exists(p):
        p = os.path.dirname(p)
    return bool(p) and not os.access(p, os.W_OK)


def make_owned_folder(path):
    """Cria a pasta com o usuário como dono, pedindo a senha (pkexec). Para discos ext4/btrfs, cuja raiz é
    do root. Devolve o erro, ou None."""
    if not shutil.which("pkexec"):
        return "O pkexec não está instalado."
    try:
        out = _run(["pkexec", "install", "-d", "-o", str(os.getuid()), "-g", str(os.getgid()), path], timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    if out.returncode != 0:
        return (out.stderr or "").strip() or "A senha não foi confirmada."
    return None
