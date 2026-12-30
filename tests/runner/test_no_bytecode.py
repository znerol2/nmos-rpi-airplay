"""Every command that runs Python from the release stops Python writing bytecode into it."""

import os
import re

from helpers import REPO


# After "python3" or sys.executable: separators, then the option group if there is one.
def invocation(program):
    return re.compile(rf"{program}(?:[\s\",]|-(?=\s))*(-[A-Za-z]+)?")


PYTHON = invocation("python3")
SAME_PYTHON = invocation(r"sys\.executable")
# Ansible runs Python without -I, so it reads the variable; a plugin of a role is imported.
ANSIBLE = re.compile(r"(?:^|[\s\"';&|(]|/bin/)ansible(?:-playbook)?(?=\s)", re.MULTILINE)
NO_BYTECODE = "PYTHONDONTWRITEBYTECODE=1"
PLACES = ["scripts", "ansible/roles", "status", "setup", "nmos", "release/build.sh"]
# The image build runs the playbook in the image's root folder, from the release's ansible/.
ANSIBLE_PLACES = PLACES + ["image"]
SUFFIXES = (".sh", ".service", ".yml", ".py")
NOT_RELEASE_CODE = {"ansible/roles/base/tasks/main.yml"}
NOT_RELEASE_FOLDERS = ("nmos/build",)


def sources(places):
    for place in places:
        top = os.path.join(REPO, place)
        walk = os.walk(top) if os.path.isdir(top) else [(os.path.dirname(top), [], [place])]
        for folder, _, names in walk:
            for name in names:
                path = os.path.join(folder, os.path.basename(name))
                rel = os.path.relpath(path, REPO)
                if path.endswith(SUFFIXES) and not release_exception(rel):
                    yield path, rel


def release_exception(rel):
    return rel in NOT_RELEASE_CODE or rel.startswith(NOT_RELEASE_FOLDERS)


def code_lines(text):
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def test_each_python_command_has_the_no_bytecode_option():
    found = 0
    for path, rel in sources(PLACES):
        if path.endswith(".py"):
            text, pattern = open(path).read(), SAME_PYTHON
        else:
            text, pattern = code_lines(open(path).read()), PYTHON
        for match in pattern.finditer(text):
            found += 1
            options = match.group(1) or ""
            assert "B" in options, f"{rel}: {match.group(0).strip()!r}"
    assert found > 15


def has_no_bytecode_rule(path, text, start):
    if path.endswith(".service"):
        return re.search(rf"^Environment=.*\b{NO_BYTECODE}\b", text, re.MULTILINE) is not None
    line_start = text.rfind("\n", 0, start) + 1
    return NO_BYTECODE in text[line_start:start]


def test_each_ansible_command_turns_bytecode_off():
    found = 0
    for path, rel in sources(ANSIBLE_PLACES):
        text = code_lines(open(path).read())
        for match in ANSIBLE.finditer(text):
            found += 1
            assert has_no_bytecode_rule(path, text, match.start()), f"{rel}: {match.group(0)!r}"
    assert found >= 2
