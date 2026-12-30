"""What the acceptance tools share: the verdict, the arguments and the saved results.

Each tool ends with one line: RESULT PASS, RESULT FAIL or RESULT INVALID, with the reasons.
  PASS     the evidence is complete and every limit is met. The tool exits 0.
  FAIL     the evidence is complete and a limit is missed. The tool exits 1.
  INVALID  the evidence is missing, partial or stale, so the run proves nothing. The tool exits 2.
A wrong argument or a missing setting also gives INVALID, before the tool touches a board.
The expected receiver stream comes from EXPECT_GROUP, EXPECT_PORT and (optional) EXPECT_SOURCE.
Raw timestamps and logs go to the folder AES67_OUT (default ~/aes67-results, outside the
repository), in files named after the tool, the step and the time the run started.
"""

import contextlib
import json
import math
import os
import sys
import time

from acceptance_limits import LIMITS
from board import EvidenceError, parse_int

EXIT_CODE = {"PASS": 0, "FAIL": 1, "INVALID": 2}
RUN_STAMP = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"


def load_limits():
    limits = dict(LIMITS)
    try:
        changes = json.loads(os.environ.get("AES67_LIMITS") or "{}")
    except ValueError as error:
        stop(f"AES67_LIMITS is not JSON: {error}")
    if not isinstance(changes, dict):
        stop("AES67_LIMITS must be a JSON object of limit names and numbers")
    for name, value in changes.items():
        if name not in limits:
            stop(f"AES67_LIMITS: unknown limit {name}")
        number = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not number or not math.isfinite(value) or value < 0:
            stop(f"AES67_LIMITS: {name} must be a finite number of 0 or more, not {value!r}")
        limits[name] = value
    return limits


class Verdict:
    def __init__(self, limits=None):
        self.limits = load_limits() if limits is None else limits
        self.used = {}
        self.invalid = []
        self.failed = []
        self.checks = 0

    def lim(self, name):
        self.used[name] = self.limits[name]
        return self.limits[name]

    def need(self, ok, why):
        """Evidence the verdict depends on. When it is missing, the run is INVALID."""
        self.checks += 1
        if not ok:
            self.invalid.append(why)
        return bool(ok)

    def meet(self, ok, why):
        """A limit. When the evidence is complete and the limit is missed, the run is FAIL."""
        self.checks += 1
        if not ok:
            self.failed.append(why)
        return bool(ok)

    def ran(self, run, what):
        return self.need(run.rc == 0, f"{what} failed (exit {run.rc}): {run.err.strip()[:100]}")

    def all_ran(self, runs, prefix=""):
        for name, run in runs.items():
            self.ran(run, f"{prefix}{name}")

    def window(self, got, expected, what):
        """The run covered its window: the count is within the tolerance of the expected count."""
        slack = max(self.lim("window_tolerance") * expected, self.lim("window_slack_samples"))
        ok = expected > 0 and abs(got - expected) <= slack
        return self.need(ok, f"{what}: {got} samples, expected {expected:g} within {slack:g}")

    def covered(self, times, start, end, what):
        """The timestamps reach from start to end with no gap longer than max_gap_seconds."""
        edges = [start, *sorted(times), end]
        gap = max(b - a for a, b in zip(edges, edges[1:]))
        limit = self.lim("max_gap_seconds")
        return self.need(
            times and gap <= limit, f"{what}: a gap of {gap:g} s between {start:g} and {end:g} s"
        )

    def merge(self, other, prefix):
        self.checks += other.checks
        self.used.update(other.used)
        self.invalid += [f"{prefix}: {why}" for why in other.invalid]
        self.failed += [f"{prefix}: {why}" for why in other.failed]

    @property
    def status(self):
        return "INVALID" if self.invalid else "FAIL" if self.failed else "PASS"

    def result_line(self):
        reasons = self.invalid + self.failed
        return f"RESULT {self.status}: " + ("; ".join(reasons) or f"{self.checks} checks passed")

    def finish(self):
        if self.used:
            print("limits used:", json.dumps(self.used, sort_keys=True))
        print(self.result_line())
        sys.exit(EXIT_CODE[self.status])

    @contextlib.contextmanager
    def guard(self):
        """Stops the work in the block when a command or read it needs fails, and records INVALID.
        The tool still calls finish(), after any clean-up."""
        try:
            yield
        except EvidenceError as error:
            self.need(False, str(error))


def stop(why):
    """Ends a tool with INVALID before it starts: a wrong argument or a missing setting."""
    print(f"RESULT INVALID: {why}")
    sys.exit(EXIT_CODE["INVALID"])


def count_arg(index, name, default=None, most=None):
    """A whole number of 1 or more from the command line (and `most` or less), or INVALID."""
    text = sys.argv[index] if len(sys.argv) > index else default
    number = parse_int(str(text))
    if number is None or number < 1 or (most is not None and number > most):
        upper = f" and at most {most}" if most is not None else ""
        stop(f"{name} must be a whole number of 1 or more{upper}, not {text}")
    return number


def setting(name, what):
    return os.environ.get(name) or stop(f"set {name} to {what}")


def expected_stream():
    """The stream the receiver must have joined. Read it before the run touches a board."""
    return dict(
        group=setting("EXPECT_GROUP", "the multicast group the receiver must join"),
        port=setting("EXPECT_PORT", "the port the receiver must use"),
        source=os.environ.get("EXPECT_SOURCE"),
    )


def out_folder():
    folder = os.environ.get("AES67_OUT") or os.path.expanduser("~/aes67-results")
    os.makedirs(folder, exist_ok=True)
    return folder


def save_raw(name, data):
    path = os.path.join(out_folder(), f"{name}-{RUN_STAMP}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=1, default=str)
    return path
