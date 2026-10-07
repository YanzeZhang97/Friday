import os, sys

def test_setup_sets_env_and_path(monkeypatch):
    monkeypatch.delenv("MUJOCO_GL", raising=False)
    from cap_pilot import bootstrap
    bootstrap.setup(gpu="1")
    assert os.environ["MUJOCO_GL"] == "egl"
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "1" and os.environ["MUJOCO_EGL_DEVICE_ID"] == "1"
    assert bootstrap.ASPIRE_ROOT in sys.path
    import logging
    h = logging.FileHandler("/tmp/robosuite.log")
    assert h.baseFilename.endswith("robosuite_yz.log")
    h.close()
