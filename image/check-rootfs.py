"""Checks a mounted image's root folder for data that belongs to one machine:

    python3 -I check-rootfs.py ROOT_FOLDER

Every board that boots the image must make its own machine id and SSH host keys, and nobody may
log in with a password, an authorized key or a Wi-Fi client profile that came with the image.
Prints each problem with the file's path in the image and exits 1 when there is one; prints
"rootfs clean" and exits 0 otherwise.
"""

import configparser
import glob
import os
import re
import sys

# The build binds these from its container, so they hold the container's files, not the image's.
VIRTUAL_FOLDERS = ("proc", "sys", "dev")
CONNECTIONS = "etc/NetworkManager/system-connections"
# A field of /etc/shadow that no password can match: only locks and stars.
LOCKED = re.compile(r"[!*]+")


def machine_id_problems(root):
    # The base image's value. With it, systemd runs the first-boot units that make the host keys.
    path = os.path.join(root, "etc/machine-id")
    text = None
    if os.path.isfile(path):
        with open(path) as f:
            text = f.read()
    if text != "uninitialized\n":
        yield '/etc/machine-id: must say "uninitialized", each board makes its own at first boot'


def host_key_problems(root):
    for path in sorted(glob.glob(os.path.join(root, "etc/ssh/ssh_host_*"))):
        yield f"/{os.path.relpath(path, root)}: an SSH host key, each board makes its own"


def password_problems(root):
    path = os.path.join(root, "etc/shadow")
    with open(path) as f:
        for line in f:
            user, password = line.split(":")[:2]
            if not LOCKED.fullmatch(password):
                yield f"/etc/shadow: {user} has a password or no lock"


def authorized_key_problems(root):
    for folder, folders, files in os.walk(root):
        if folder == root:
            folders[:] = [name for name in folders if name not in VIRTUAL_FOLDERS]
        if "authorized_keys" in files:
            yield f"/{os.path.relpath(folder, root)}/authorized_keys: a login key"


def wifi_client_problems(root):
    for path in sorted(glob.glob(os.path.join(root, CONNECTIONS, "*"))):
        profile = configparser.ConfigParser(interpolation=None)
        profile.read(path)
        is_wifi = profile.get("connection", "type", fallback="") in ("wifi", "802-11-wireless")
        if is_wifi and profile.get("wifi", "mode", fallback="infrastructure") != "ap":
            yield f"/{os.path.relpath(path, root)}: a Wi-Fi network the board would join"


def main(root):
    checks = (
        machine_id_problems,
        host_key_problems,
        password_problems,
        authorized_key_problems,
        wifi_client_problems,
    )
    problems = [problem for check in checks for problem in check(root)]
    for problem in problems:
        print(problem)
    if not problems:
        print("rootfs clean")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
