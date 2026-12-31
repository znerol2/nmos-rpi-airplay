"""The code follows the repository's formatter settings (see tests/format.py)."""

import ast
import importlib.util
import os
import subprocess
import sys

import pytest

from helpers import REPO


def load_format_script():
    path = os.path.join(REPO, "tests", "format.py")
    spec = importlib.util.spec_from_file_location("format_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "name, output, ok",
    [
        ("shfmt", "v3.8.0\n", True),
        ("shfmt", "13.8.1\n", False),
        ("black", "black, 25.1.0 (compiled: yes)\n", True),
        ("black", "black, 125.1.0\n", False),
        ("black", "black, 25.1.0rc1\n", False),
        ("clang-format", "Debian clang-format version 19.1.7 (3)\n", True),
        ("clang-format", "clang-format version 119.1.0\n", False),
        ("clang-format", "clang-format version 19.1.7.1\n", False),
    ],
)
def test_only_the_pinned_formatter_versions_count(name, output, ok):
    assert load_format_script().version_ok(name, output) == ok


def test_code_is_formatted():
    result = subprocess.run(
        [sys.executable, "tests/format.py", "--check"], cwd=REPO, capture_output=True, text=True
    )
    if result.returncode == 1:
        pytest.fail("run tests/format.sh to format these files:\n" + result.stdout)
    assert (
        result.returncode == 0
    ), f"the format check could not run (exit {result.returncode}):\n{result.stderr}"


def test_hidden_folders_hold_no_code_to_format(tmp_path):
    """Hidden folders hold tool state, such as editor or agent worktrees, not the project's code."""
    for path in ("main.py", ".tool/worktree/copy.py", "src/.cache/build.c"):
        os.makedirs(os.path.dirname(tmp_path / path), exist_ok=True)
        (tmp_path / path).write_text("x = 1\n")
    assert load_format_script().source_files(str(tmp_path)) == ["main.py"]


def python_files():
    # A walk, not git: the test container mounts a worktree without the repository's git folder.
    for folder, subfolders, names in os.walk(REPO):
        subfolders[:] = [s for s in subfolders if not s.startswith(".")]
        yield from (os.path.join(folder, n) for n in names if n.endswith(".py"))


DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def defined_twice(source):
    """The line and name of each function or class whose module, class or function already has one
    of that name."""
    for scope in ast.walk(ast.parse(source)):
        if not isinstance(scope, (ast.Module, *DEFINITIONS)):
            continue
        seen = set()
        for node in scope.body:
            if isinstance(node, DEFINITIONS):
                if node.name in seen:
                    yield f"{node.lineno} {node.name}"
                seen.add(node.name)


def test_the_duplicate_check_looks_into_classes_and_functions():
    module = "def a(): pass\ndef a(): pass\n"
    method = "class C:\n def m(self): pass\n def m(self): pass\n"
    inner = "def f():\n def g(): pass\n def g(): pass\n"
    assert list(defined_twice(module)) == ["2 a"]
    assert list(defined_twice(method)) == ["3 m"]
    assert list(defined_twice(inner)) == ["3 g"]
    assert list(defined_twice("class C:\n def a(self): pass\ndef a(): pass\n")) == []


def test_no_module_defines_a_function_or_class_twice():
    paths = list(python_files())
    assert len(paths) > 50
    found = []
    for path in paths:
        with open(path) as f:
            found += [f"{os.path.relpath(path, REPO)}:{name}" for name in defined_twice(f.read())]
    assert found == []
