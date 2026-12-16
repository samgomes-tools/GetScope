"""Discos do sistema (lsblk) e pasta em disco desmontado."""
from getscope.core import volumes

TREE = [
    {"name": "nvme0n1", "type": "disk", "rm": False, "hotplug": False, "model": "Samsung SSD 980", "size": 500e9,
     "children": [
         {"name": "nvme0n1p1", "path": "/dev/nvme0n1p1", "type": "part", "fstype": "vfat", "size": 512e6,
          "mountpoint": "/boot/efi"},
         {"name": "nvme0n1p2", "path": "/dev/nvme0n1p2", "type": "part", "fstype": "btrfs", "size": 499e9,
          "mountpoint": "/"},
     ]},
    {"name": "sda", "type": "disk", "rm": False, "hotplug": False, "model": "WDC WD10EZEX", "size": 1e12,
     "children": [
         {"name": "sda1", "path": "/dev/sda1", "type": "part", "fstype": "ntfs", "label": "Arquivos",
          "size": 1e12, "mountpoint": None, "uuid": "AB12"},
     ]},
    {"name": "sdb", "type": "disk", "rm": True, "hotplug": True, "model": "SanDisk", "size": 64e9,
     "children": [
         {"name": "sdb1", "path": "/dev/sdb1", "type": "part", "fstype": "exfat", "label": "PEN",
          "size": 64e9, "mountpoint": "/run/media/samuel/PEN"},
     ]},
    {"name": "sdc", "type": "disk", "rm": False, "hotplug": False, "size": 2e12, "model": "",
     "children": [{"name": "sdc1", "path": "/dev/sdc1", "type": "part", "fstype": "ext4", "size": 2e12,
                   "mountpoint": None, "label": ""}]},
    {"name": "zram0", "type": "disk", "fstype": "swap", "mountpoint": "[SWAP]", "size": 8e9},
]


def test_list_volumes_skips_system_and_names_disks():
    vols = volumes.list_volumes(TREE)
    names = [v["name"] for v in vols]
    assert "Arquivos" in names and "PEN" in names
    assert any(n.startswith("Disco de 2,0 TB") for n in names)
    assert all(v["mountpoint"] not in ("/", "/boot/efi") for v in vols)
    pen = next(v for v in vols if v["name"] == "PEN")
    assert pen["removable"] and pen["mountpoint"] == "/run/media/samuel/PEN"
    hd = next(v for v in vols if v["name"] == "Arquivos")
    assert hd["mountpoint"] is None and hd["device"] == "/dev/sda1" and not hd["removable"]


def test_missing_volume(monkeypatch, tmp_path):
    vols = volumes.list_volumes(TREE)
    # pasta num disco que não está montado: devolve o disco para oferecer "Montar"
    v = volumes.missing_volume("/run/media/samuel/Arquivos/Vídeos", vols)
    assert v["device"] == "/dev/sda1"
    # disco desconhecido: só o nome
    v = volumes.missing_volume("/media/OUTRO/x", vols)
    assert v["device"] is None and v["name"] == "OUTRO"
    # pasta pessoal: nunca é "disco desmontado"
    assert volumes.missing_volume(str(tmp_path / "nao-existe"), vols) is None


def test_human():
    assert volumes.human(1.5e12) == "1,5 TB" and volumes.human(500e6) == "500 MB"
