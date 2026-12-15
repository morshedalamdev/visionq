"""Nano-only runtime checks. Base checks run before notebook installation."""
import importlib.metadata
import json
import platform
from pathlib import Path
import shutil
import sys

BASE = {"torch": "2.11.0+cu130", "torchvision": "0.26.0+cu130"}
TRAIN = {**BASE, "rfdetr": "1.13.0", "transformers": "5.26.0", "peft": "0.20.0"}

def check_base():
    target = ("CPython", (3, 13, 16), "Linux", "x86_64", ("glibc", "2.39"))
    actual = (platform.python_implementation(), sys.version_info[:3], platform.system(),
              platform.machine(), platform.libc_ver())
    if actual != target:
        raise RuntimeError(f"Nano host mismatch: expected {target}, found {actual}")
    check_packages(BASE)

def check_packages(expected):
    versions = {}
    for name, pin in expected.items():
        try:
            value = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            value = "missing"
        if value != pin:
            raise RuntimeError(f"Nano requires {name}=={pin}, found {value}")
        versions[name] = value
    return versions

def check_runtime(mode):
    if mode != "nano":
        raise ValueError("Expected nano")
    check_base()
    versions = check_packages(TRAIN)
    import torch
    import torchvision
    if torch.version.cuda != "13.0" or torch.cuda.device_count() != 1:
        raise RuntimeError(f"Expected CUDA 13.0 and one GPU, found {torch.version.cuda}, {torch.cuda.device_count()}")
    if torch.cuda.get_device_name(0) != "Tesla T4":
        raise RuntimeError(f"Expected Tesla T4, found {torch.cuda.get_device_name(0)}")
    gpu = torch.cuda.get_device_properties(0)
    raw = Path("/sys/fs/cgroup/memory.max")
    limit = raw.read_text().strip() if raw.exists() else "max"
    meminfo = Path("/proc/meminfo").read_text().splitlines()
    ram = int(next(r.split()[1] for r in meminfo if r.startswith("MemTotal:"))) * 1024
    if limit != "max":
        ram = min(ram, int(limit))
    scratch = Path("/kaggle/working")
    available = shutil.disk_usage(scratch).free
    required = 6_000_000_000
    print(json.dumps(dict(gpu=gpu.name, vram=gpu.total_memory, ram=ram,
                          working_free=available, required=required, packages=versions)))
    if gpu.total_memory < 15_500_000_000 or ram < 32_000_000_000 or available < required:
        raise RuntimeError("Assigned notebook falls below the pilot budget")
    box = torch.tensor([[0., 0., 2., 2.]], device="cuda")
    if torchvision.ops.nms(box, torch.tensor([.9], device="cuda"), .5).tolist() != [0]:
        raise RuntimeError("CUDA torchvision check failed")
    from rfdetr import RFDETRNano
    if not RFDETRNano:
        raise RuntimeError("RF-DETR import failed")

if __name__ == "__main__":
    if sys.argv[1:] == ["base"]:
        check_base()
    else:
        check_runtime(sys.argv[1])
