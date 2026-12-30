"""Copies the setup page's settings file to a file that only root can change:

    python3 -I copy-page-settings.py SOURCE DESTINATION

The page's user owns the source's folder and may swap the file at any moment. The source is opened
once, without following a link and without waiting on a pipe, and every check reads that open
file. Prints "copied", or "absent" when there is no file. Exits 1 with the reason otherwise. With
the DESTINATION "-", it prints the file's bytes instead, for the apply's stamp to hash.
"""

import os
import stat
import sys

LIMIT = 64 * 1024


def refusal(source):
    return f"{source} isn't a regular file under 64 KiB, owned by the page's user or root"


def read_source(source):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    try:
        fd = os.open(source, flags)
    except FileNotFoundError:
        return None
    except OSError:
        raise SystemExit(refusal(source))
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        owner = os.stat(os.path.dirname(source)).st_uid
        if not stat.S_ISREG(info.st_mode) or info.st_size >= LIMIT:
            raise SystemExit(refusal(source))
        if info.st_uid not in (0, owner):
            raise SystemExit(refusal(source))
        data = f.read(LIMIT)
    if len(data) >= LIMIT:
        raise SystemExit(refusal(source))
    return data


def write_atomically(destination, data):
    temporary = f"{destination}.new"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        os.fchown(fd, 0, 0)
        f.write(data)
        f.flush()
        os.fsync(fd)
    os.rename(temporary, destination)


def main(source, destination):
    data = read_source(source)
    if destination == "-":
        sys.stdout.buffer.write(data or b"")
        return 0
    if data is None:
        if os.path.lexists(destination):
            os.unlink(destination)
        print("absent")
        return 0
    write_atomically(destination, data)
    print("copied")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
