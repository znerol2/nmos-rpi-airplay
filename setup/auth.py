"""Decides who may change the gateway, from the page password and the claim window."""

import hashlib
import hmac
import secrets
import threading
import time

# scrypt with 16 MiB of memory for each hash, so that guessing from a copy of the file is slow.
SCRYPT = {"n": 2**14, "r": 8, "p": 1}
# A gateway that nobody set up accepts setup only this long after it starts, so a stranger in
# range can't claim it later. Unplugging it and plugging it back in opens the window again.
CLAIM_WINDOW_S = 30 * 60
FAILED_LOGIN_DELAY_S = 1
# A failed login holds this lock for the delay. A login that finds it taken waits this long, so a
# guesser can't lock the owner out, and gives up after it, so waiting logins can't fill every
# thread. A guesser still gets one try a second.
LOGIN_LOCK_WAIT_S = 2
LOGIN_LOCK = threading.Lock()


def scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()


def hash_password(password):
    """The text for the password file: the salt and the hash, in hex."""
    salt = secrets.token_bytes(16)
    return f"{salt.hex()} {scrypt(password, salt)}\n"


def password_matches(password, stored):
    salt, expected = stored.split()
    return hmac.compare_digest(scrypt(password, bytes.fromhex(salt)), expected)


def in_claim_window(uptime_path):
    with open(uptime_path) as f:
        seconds_since_boot = float(f.read().split()[0])
    return seconds_since_boot < CLAIM_WINDOW_S


def may_log_in(password, stored):
    """Whether a login goes ahead: not with a wrong password, nor when the lock stays taken."""
    if not LOGIN_LOCK.acquire(timeout=LOGIN_LOCK_WAIT_S):
        return False
    try:
        if password_matches(password, stored):
            return True
        time.sleep(FAILED_LOGIN_DELAY_S)
        return False
    finally:
        LOGIN_LOCK.release()
