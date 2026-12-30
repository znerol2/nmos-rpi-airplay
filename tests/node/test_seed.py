"""The seed of the node's IDs: the explicit seed_id first, then the whole CPU serial in
aes67_serial, and the machine ID, with a log line, when the settings hold neither. aes67_id, the
serial's last six hex digits, names the instance."""

import os
import shutil
import uuid

import pytest

from gateway import http

SERIAL_NAMESPACE = uuid.UUID("d50895dc-ebc0-4e07-8c04-50ac18b4ee72")
SEED = "3f1d2c1a-8e0b-4a27-9f64-2f0b1c9a7e11"
MACHINE_ID = "0123456789abcdef0123456789abcdef"


def node_id(seed):
    return str(uuid.uuid5(uuid.UUID(str(seed)), "/x-nmos/node/self"))


def serial_node_id(serial):
    return node_id(uuid.uuid5(SERIAL_NAMESPACE, f"rpi-airplay-aes67/{serial}"))


def published(gateway):
    return http("GET", gateway.node_port, "/x-nmos/node/v1.3/self")[1]


@pytest.fixture
def machine_id(tmp_path):
    """A known /etc/machine-id for one test, and the container's own file back afterwards."""
    path = "/etc/machine-id"
    saved = tmp_path / "machine-id.saved"
    if os.path.exists(path):
        shutil.copy(path, saved)
    with open(path, "w") as f:
        f.write(MACHINE_ID + "\n")
    yield
    if saved.exists():
        shutil.copy(saved, path)
    else:
        os.unlink(path)


@pytest.mark.parametrize("serial", ["10000000a1b2c3d4", "20000000ffb2c3d4"])
def test_without_a_seed_the_ids_follow_the_whole_serial(launch, serial):
    gateway = launch(settings={"seed_id": None, "aes67_serial": serial, "aes67_id": serial[-6:]})
    node = published(gateway)
    assert node["id"] == serial_node_id(serial)
    instance = node["tags"]["urn:x-nmos:tag:asset:instance-id/v1.0"]
    assert instance == ["aes67-gw-b2c3d4"]


def test_an_explicit_seed_comes_before_the_serial(launch):
    gateway = launch(settings={"aes67_serial": "10000000a1b2c3d4", "aes67_id": "b2c3d4"})
    assert published(gateway)["id"] == node_id(SEED)


def test_without_a_seed_or_a_serial_the_ids_follow_the_machine_id(launch, machine_id):
    gateway = launch(settings={"seed_id": None, "aes67_id": "b2c3d4"})
    seed = uuid.uuid5(uuid.UUID(MACHINE_ID), "rpi-airplay-aes67")
    assert published(gateway)["id"] == node_id(seed)
    assert gateway.logged("event=seed source=machine-id", 10)
