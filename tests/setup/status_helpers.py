"""Shared by the status view tests: a logged-in gateway with a status file, and ways to read
its pages."""

import json

import pytest

REGISTRY_URL = "http://192.0.2.5:8010"


@pytest.fixture
def gateway(gateway):
    gateway.set_up(registry_url=REGISTRY_URL)
    gateway.cookie = gateway.log_in()
    gateway.write_status()
    return gateway


def view(gateway, logged_in=True, path="/"):
    return gateway.get(path, cookie=gateway.cookie if logged_in else None).text


def store_setting(gateway, key, value):
    path = f"{gateway.folder}/settings.json"
    with open(path) as f:
        settings = json.load(f)
    if value is None:
        settings.pop(key, None)
    else:
        settings[key] = value
    with open(path, "w") as f:
        json.dump(settings, f)


def in_order(page, *parts):
    places = [page.index(part) for part in parts]
    return places == sorted(places)
