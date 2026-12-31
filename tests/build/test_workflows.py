"""The workflows pin every action by its commit, run only on GitHub's arm64 runners and give each
job only the permissions the release rules list for it."""

import glob
import os
import re
import subprocess

import pytest
import yaml

from buildfix import REPO

WORKFLOWS = os.path.join(REPO, ".github", "workflows")
# The permissions each job may have, by workflow file and job.
ALLOWED = {
    "release.yml": {
        "build": {"contents": "read", "packages": "read"},
        "attest": {"id-token": "write", "attestations": "write"},
        "publish": {"contents": "write"},
    },
    "build-image.yml": {
        "image": {"contents": "read", "packages": "write"},
    },
}
RUNNERS = {"ubuntu-24.04-arm"}
PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")


def load(path):
    with open(path) as f:
        return yaml.safe_load(f)


def problems(name, workflow):
    top = workflow.get("permissions")
    if top != {}:
        yield f"{name}: top-level permissions must be {{}}, not {top}"
    for job_name, job in workflow["jobs"].items():
        allowed = ALLOWED.get(name, {}).get(job_name, {})
        for scope, level in job.get("permissions", {}).items():
            if level != "none" and allowed.get(scope) not in (level, "write"):
                yield f"{name}: job {job_name} has {scope}: {level}"
        if job.get("runs-on") not in RUNNERS:
            yield f"{name}: job {job_name} runs on {job.get('runs-on')}"
        for step in job.get("steps", []):
            if "uses" in step and not PINNED.fullmatch(step["uses"]):
                yield f"{name}: job {job_name} uses {step['uses']}, not a full commit hash"


def test_workflows_follow_the_release_rules():
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(WORKFLOWS, "*.yml")))
    assert names == sorted(ALLOWED)
    found = [p for name in names for p in problems(name, load(os.path.join(WORKFLOWS, name)))]
    assert found == []


@pytest.mark.parametrize(
    "change, expected",
    [
        ({"permissions": {"contents": "write"}}, "top-level permissions"),
        ({"jobs": {"build": {"runs-on": "self-hosted"}}}, "runs on self-hosted"),
        ({"jobs": {"build": {"permissions": {"id-token": "write"}}}}, "has id-token: write"),
        ({"jobs": {"build": {"steps": [{"uses": "actions/checkout@v7"}]}}}, "full commit hash"),
    ],
    ids=["top-level-write", "self-hosted", "extra-permission", "tag-not-hash"],
)
def test_the_rules_catch_each_kind_of_problem(change, expected):
    workflow = load(os.path.join(WORKFLOWS, "release.yml"))
    workflow.update({k: v for k, v in change.items() if k != "jobs"})
    for job_name, job_change in change.get("jobs", {}).items():
        workflow["jobs"][job_name].update(job_change)
    assert any(expected in p for p in problems("release.yml", workflow))


def test_the_release_stops_early_and_clearly_without_a_build_image_file(tmp_path):
    workflow = load(os.path.join(WORKFLOWS, "release.yml"))
    steps = workflow["jobs"]["build"]["steps"]
    step = next(s for s in steps if s.get("name", "").startswith("Build the tarball"))
    result = subprocess.run(
        ["sh", "-c", step["run"]], cwd=tmp_path, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 1
    assert "release/build-image is missing: run the build-image workflow on main" in result.stdout
    assert "then tag." in result.stdout


def pull_problems(job):
    """What keeps the job from pulling its private build image: each step that runs the image needs
    a login with the job's token before it."""
    if job.get("permissions", {}).get("packages") != "read":
        yield "no packages: read"
    logged_in = False
    for step in job["steps"]:
        run = step.get("run", "")
        if run.startswith('echo "$GH_TOKEN" | docker login ghcr.io ') and "--password-stdin" in run:
            logged_in = step.get("env", {}).get("GH_TOKEN") == "${{ github.token }}"
        if "docker run" in run and not logged_in:
            yield f"{step['name']}: no login before it"


def test_the_release_build_logs_in_before_it_pulls_its_build_image():
    # A package that the build-image workflow publishes starts private.
    job = load(os.path.join(WORKFLOWS, "release.yml"))["jobs"]["build"]
    assert list(pull_problems(job)) == []


@pytest.mark.parametrize("fault", ["no token", "other input", "login last", "no permission"])
def test_a_build_that_cant_pull_its_image_is_found(fault):
    job = load(os.path.join(WORKFLOWS, "release.yml"))["jobs"]["build"]
    login = next(s for s in job["steps"] if "docker login" in s.get("run", ""))
    if fault == "no token":
        del login["env"]
    elif fault == "other input":
        login["run"] = login["run"].replace("$GH_TOKEN", "")
    elif fault == "login last":
        job["steps"].remove(login)
        job["steps"].append(login)
    else:
        del job["permissions"]["packages"]
    assert list(pull_problems(job)) != []
