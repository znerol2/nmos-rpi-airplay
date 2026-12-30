"""Formats the C, C++, Python and shell files with the settings in .clang-format, pyproject.toml
and .editorconfig.

    python3 tests/format.py           rewrite the files that need it
    python3 tests/format.py --check   list the files that need it

Exit status: 0 when every file is formatted, 1 when --check finds files to format, 2 when a
formatter fails, is missing or has another version, a file or folder can't be read, or the
command line is wrong. Links are skipped.

Run it through tests/format.sh, which uses the test image. The files come from a walk of the
folder rather than from git, so new files count and the script also works in a git worktree.
Patches and docs/ keep their own style, and hidden folders hold tool state, not code.
"""

import os
import re
import subprocess
import sys

# Formatter output changes between versions, so everyone uses these. Any patch release counts.
VERSIONS = {
    "clang-format": (["clang-format", "--version"], r"\bversion 19\.1\.\d+(?![.\w])"),
    "black": (["black", "--version"], r"^black, 25\.1\.\d+(?![.\w])"),
    "shfmt": (["shfmt", "--version"], r"^v?3\.8\.\d+$"),
}
COMMANDS = {
    ".c": ["clang-format"],
    ".h": ["clang-format"],
    ".cpp": ["clang-format"],
    ".py": ["black", "--quiet", "--config", "pyproject.toml", "--stdin-filename"],
    ".sh": ["shfmt"],
}
SKIPPED_FOLDERS = {"docs", "scripts/patches", "tests/.build"}


class FormatterError(Exception):
    pass


def version_ok(name, output):
    """The --version output names the pinned version as a whole: not 13.8.1 for 3.8, and not
    19.1.7.1 or 19.1.7rc1 for 19.1."""
    return re.search(VERSIONS[name][1], output, re.MULTILINE) is not None


def check_versions():
    for name, (command, expected) in VERSIONS.items():
        try:
            result = subprocess.run(command, capture_output=True, text=True)
        except OSError as error:
            raise FormatterError(f"{name} could not run: {error}")
        if result.returncode != 0 or not version_ok(name, result.stdout):
            found = (result.stdout + result.stderr).strip()
            raise FormatterError(f"{name} must be {expected!r}, found: {found}")


def stop_walk(error):
    raise FormatterError(f"can't read {error.filename}: {error.strerror}")


def source_files(root):
    """Paths relative to root, sorted, of every file a formatter handles."""
    found = []
    for folder, subfolders, files in os.walk(root, onerror=stop_walk):
        relative = os.path.relpath(folder, root)
        subfolders[:] = [
            name
            for name in subfolders
            if not name.startswith(".")
            and name != "__pycache__"
            and os.path.normpath(os.path.join(relative, name)) not in SKIPPED_FOLDERS
        ]
        for name in files:
            path = os.path.normpath(os.path.join(relative, name))
            if os.path.splitext(name)[1] in COMMANDS and not os.path.islink(path):
                found.append(path)
    return sorted(found)


def formatted(path):
    """The formatted text of one file. The file itself doesn't change."""
    command = COMMANDS[os.path.splitext(path)[1]]
    argument = os.path.join(".", path)  # a name that starts with "-" must not read as an option
    if command[0] == "black":
        with open(path, "rb") as handle:
            result = subprocess.run([*command, argument, "-"], stdin=handle, capture_output=True)
    else:
        result = subprocess.run([*command, argument], capture_output=True)
    if result.returncode != 0:
        message = result.stderr.decode(errors="replace").strip()
        raise FormatterError(f"{path}: {command[0]} failed: {message}")
    return result.stdout


def main(argv):
    if argv not in ([], ["--check"]):
        print("usage: python3 tests/format.py [--check]", file=sys.stderr)
        return 2
    check = argv == ["--check"]
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    unformatted = []
    try:
        check_versions()
        for path in source_files("."):
            text = formatted(path)
            with open(path, "rb") as handle:
                if handle.read() == text:
                    continue
            unformatted.append(path)
            if not check:
                with open(path, "wb") as handle:
                    handle.write(text)
    except (FormatterError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    for path in unformatted:
        print(path)
    return 1 if check and unformatted else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
