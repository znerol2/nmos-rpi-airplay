"""The SSH public key check: a whole key of each type passes, and a damaged one doesn't."""

import base64

import pytest

import forms

POINT = b"\x04" + bytes(64)
KEYS = {
    "ssh-ed25519": [bytes(32)],
    "ssh-rsa": [b"\x01\x00\x01", b"\x00" + b"\xaa" * 384],
    "ecdsa-sha2-nistp256": [b"nistp256", POINT],
    "ecdsa-sha2-nistp384": [b"nistp384", POINT],
    "ecdsa-sha2-nistp521": [b"nistp521", POINT],
    "sk-ssh-ed25519@openssh.com": [bytes(32), b"ssh:"],
    "sk-ecdsa-sha2-nistp256@openssh.com": [b"nistp256", POINT, b"ssh:"],
}


def blob_of(*fields):
    return b"".join(len(field).to_bytes(4, "big") + field for field in fields)


def line(key_type, blob):
    return f"{key_type} {base64.b64encode(blob).decode()} owner@laptop"


def refused(key_type, blob):
    with pytest.raises(forms.Invalid) as error:
        forms.check_ssh_key(line(key_type, blob))
    return str(error.value)


def test_every_accepted_type_has_a_key_here():
    assert set(KEYS) == set(forms.SSH_KEY_TYPES)


@pytest.mark.parametrize("key_type", KEYS)
def test_a_whole_key_passes_and_a_damaged_one_doesnt(key_type):
    name, fields = key_type.encode(), KEYS[key_type]
    whole = blob_of(name, *fields)
    forms.check_ssh_key(line(key_type, whole))
    after_name = 4 + len(name)
    for size in range(after_name):
        assert refused(key_type, whole[:size]) == f"holds a key that isn't {key_type}."
    damaged = [whole[:size] for size in range(after_name, len(whole))]
    damaged += [whole + b"x", whole + blob_of(b"more"), blob_of(name, *fields[:-1], b"")]
    for blob in damaged:
        assert refused(key_type, blob) == "holds a key that isn't complete."


@pytest.mark.parametrize("key_type", ["ssh-ed25519", "sk-ssh-ed25519@openssh.com"])
def test_an_ed25519_key_is_32_bytes_long(key_type):
    fields = [bytes(31), *KEYS[key_type][1:]]
    assert "isn't complete" in refused(key_type, blob_of(key_type.encode(), *fields))
