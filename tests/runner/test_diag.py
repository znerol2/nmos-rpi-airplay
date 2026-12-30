"""The storm snapshots of scripts/aes67-run-diag.sh, which land in the root's RAM on the appliance:
after repeated storms only the newest five stay, and each log tail stays under its byte cap even
when the gateway's logs hold long lines."""

import os
import subprocess

from helpers import REPO

DIAG = os.path.join(REPO, "scripts", "aes67-run-diag.sh")
CAP = 256 * 1024
# A clock whose snapshot names follow a counter, and a sleep that returns at once.
SHIMS = {
    "date": """case $1 in
  +%Y*) n=$(($(cat "$COUNTER" 2>/dev/null || echo 0) + 1)); echo $n >"$COUNTER"
        printf '20261229-%06d\\n' $n ;;
  *) echo 2026-12-29T00:00:00+00:00 ;;
esac
""",
    "sleep": "",
}
STORMS = 'pw() { :; }\n. "$1"\nfor storm in 1 2 3 4 5 6 7; do diag; done\n'


def test_repeated_storms_keep_the_newest_five_snapshots_each_within_its_cap(tmp_path):
    shims, logs, work = tmp_path / "bin", tmp_path / "logs", tmp_path / "work"
    for folder in (shims, logs, work):
        folder.mkdir()
    for name, body in SHIMS.items():
        (shims / name).write_text("#!/bin/sh\n" + body)
        (shims / name).chmod(0o755)
    long_line = "x" * 2000 + "\n"
    for name in ("pw.log", "node.log", "adapter.log"):
        (work / name).write_text(long_line * 3000)
    env = dict(
        os.environ,
        PATH=f"{shims}:{os.environ['PATH']}",
        COUNTER=str(tmp_path / "counter"),
        LOGS=str(logs),
        W=str(work),
        ROOT="/nonexistent",
    )
    subprocess.run(["sh", "-c", STORMS, "sh", DIAG], env=env, check=True, capture_output=True)
    kept = sorted(os.listdir(logs / "diag"))
    assert kept == [f"20261229-{n:06d}" for n in range(3, 8)]
    files = [logs / "diag" / d / f for d in kept for f in os.listdir(logs / "diag" / d)]
    assert max(os.path.getsize(f) for f in files) <= CAP
