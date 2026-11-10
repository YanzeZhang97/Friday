"""cap-harness with extra Kit command-line settings (for hosts where a Kit default must be overridden).

Why this exists. OmniGibson empties sys.argv before it starts Isaac Sim (omnigibson/simulator.py,
_launch_app) and its launch configuration has no entry for extra arguments, so a Kit setting cannot
be given on the cap-harness command line. Isaac Sim's SimulationApp documents the launch-config key
"extra_args" ("List of extra command line arguments to pass down to the kit process") and takes its
default from SimulationApp.DEFAULT_LAUNCHER_CONFIG. This launcher adds the space-separated arguments
of the environment variable CAP_KIT_EXTRA_ARGS to that default at the moment OmniGibson itself imports
isaacsim, then runs cap-harness unchanged. Nothing else differs from `cap-harness ...`: same imports,
same order, same environment; the Omniverse licence variable is still set by OmniGibson's own code.

Usage: CAP_KIT_EXTRA_ARGS="--/rtx/verifyDriverVersion/enabled=false" python -P cap_harness_kit_args.py doctor ...
"""

from __future__ import annotations

import importlib.abc
import importlib.util
import os
import sys
from typing import Callable


class _AfterImport(importlib.abc.MetaPathFinder):
    """Runs `action(module)` once, right after the named top-level module has been executed."""

    def __init__(self, name: str, action: Callable[[object], None]) -> None:
        self._name = name
        self._action = action

    def find_spec(self, fullname, path=None, target=None):
        if fullname != self._name:
            return None
        sys.meta_path.remove(self)  # one shot; the lookup below must not come back here
        spec = importlib.util.find_spec(fullname)
        if spec is None or spec.loader is None:
            return spec
        original_exec = spec.loader.exec_module
        action = self._action

        def exec_module(module):
            original_exec(module)
            action(module)

        spec.loader.exec_module = exec_module
        return spec


def add_kit_arguments(extra: list[str]) -> None:
    def action(isaacsim_module) -> None:
        config = isaacsim_module.SimulationApp.DEFAULT_LAUNCHER_CONFIG
        config["extra_args"] = list(config.get("extra_args", [])) + list(extra)
        print(f"[kit-args launcher] extra Kit arguments: {config['extra_args']}", flush=True)

    sys.meta_path.insert(0, _AfterImport("isaacsim", action))


def main() -> int:
    extra = os.environ.get("CAP_KIT_EXTRA_ARGS", "").split()
    if extra:
        add_kit_arguments(extra)
    from cap_harness.cli import main as cap_harness_main

    return cap_harness_main()


if __name__ == "__main__":
    sys.exit(main())
