"""scripts/aes67-sink-driver.sh, the modprobe hook of the analog driver, with a fake model, table
and release, and fake module tools that log their calls: a Pi 4 loads the release's patched build
after its dependencies, and a Pi 3, a release without the build or a build that fails to load gets
the stock driver. The hook names the driver that loaded."""

import os
import subprocess

import pytest

from helpers import REPO

HOOK = os.path.join(REPO, "scripts", "aes67-sink-driver.sh")
KERNEL = "6.12.0-test-v8"
TABLE = "Raspberry Pi 3 Model B=stock\nRaspberry Pi 4 Model B=patched\n"
TOOLS = {
    "modprobe": 'echo "modprobe $*" >>"$CALLS"\n',
    "insmod": 'echo "insmod $*" >>"$CALLS"\n[ ! -e "$CALLS.insmod-fails" ]\n',
    "modinfo": "echo snd-pcm,snd\n",
    "uname": f"echo {KERNEL}\n",
}


@pytest.fixture
def hook(tmp_path):
    for name, body in TOOLS.items():
        tool = tmp_path / "bin" / name
        tool.parent.mkdir(exist_ok=True)
        tool.write_text("#!/bin/sh\n" + body)
        tool.chmod(0o755)
    (tmp_path / "sink-driver").write_text(TABLE)
    module = tmp_path / "modules" / KERNEL / "snd-bcm2835.ko"
    module.parent.mkdir(parents=True)
    module.write_bytes(b"")

    def run(model, *options):
        (tmp_path / "model").write_bytes(model.encode() + b"\0")
        env = dict(
            os.environ,
            PATH=f"{tmp_path / 'bin'}:{os.environ['PATH']}",
            CALLS=str(tmp_path / "calls"),
            AES67_SINK_TABLE=str(tmp_path / "sink-driver"),
            AES67_MODEL=str(tmp_path / "model"),
            AES67_MODULES=str(tmp_path / "modules"),
            AES67_SINK_LOADED=str(tmp_path / "loaded"),
        )
        subprocess.run(["sh", HOOK, *options], env=env, check=True)
        return (tmp_path / "calls").read_text().splitlines()

    run.module = module
    run.loaded = lambda: (tmp_path / "loaded").read_text()
    run.fail_insmod = lambda: (tmp_path / "calls.insmod-fails").write_text("")
    return run


def test_a_pi4_loads_the_patched_build_after_its_dependencies(hook):
    calls = hook("Raspberry Pi 4 Model B Rev 1.5", "enable_hdmi=0")
    assert calls == ["modprobe -a snd-pcm snd", f"insmod {hook.module} enable_hdmi=0"]
    assert hook.loaded() == "patched\n"


def test_a_pi3_loads_the_stock_driver(hook):
    assert hook("Raspberry Pi 3 Model B Rev 1.2") == ["modprobe --ignore-install snd_bcm2835"]
    assert hook.loaded() == "stock\n"


def test_a_release_without_the_patched_build_falls_back_to_the_stock_driver(hook):
    os.unlink(hook.module)
    assert hook("Raspberry Pi 4 Model B Rev 1.5") == ["modprobe --ignore-install snd_bcm2835"]


def test_a_patched_build_that_fails_to_load_falls_back_to_the_stock_driver(hook):
    hook.fail_insmod()
    calls = hook("Raspberry Pi 4 Model B Rev 1.5")
    assert calls[-1] == "modprobe --ignore-install snd_bcm2835"
    assert hook.loaded() == "stock\n"
