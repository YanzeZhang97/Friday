"""Environment bootstrap. Import and call setup() before any robosuite/LIBERO import."""
from __future__ import annotations
import logging
import os
import sys

ASPIRE_ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE"
VENV_PYTHON = f"{ASPIRE_ROOT}/aspire/sim/.venv-libero/bin/python"
_LOG_REDIRECT = os.path.expanduser("~/.cache/robosuite_yz.log")


def _patch_filehandler() -> None:
    orig = logging.FileHandler.__init__
    if getattr(orig, "_cap_pilot_patched", False):
        return

    def patched(self, filename, *a, **k):
        if str(filename) == "/tmp/robosuite.log":
            os.makedirs(os.path.dirname(_LOG_REDIRECT), exist_ok=True)
            filename = _LOG_REDIRECT
        orig(self, filename, *a, **k)

    patched._cap_pilot_patched = True
    logging.FileHandler.__init__ = patched


def setup(gpu: str | None = "1") -> None:
    """Idempotent: sets rendering env vars, GPU selection, ASPIRE import path, robosuite log redirect."""
    os.environ.setdefault("MUJOCO_GL", "egl")
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    if gpu is not None:
        os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)
        os.environ["MUJOCO_EGL_DEVICE_ID"] = str(gpu)
    if ASPIRE_ROOT not in sys.path:
        sys.path.insert(0, ASPIRE_ROOT)
    _patch_filehandler()
