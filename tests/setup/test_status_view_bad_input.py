"""What the status view shows when the status file is missing, old, broken or has bad values,
and when the settings file is corrupt."""

import os

import pytest

from markup import area_lines, list_lines, ready
from status_helpers import gateway, store_setting, view  # noqa: F401

NO_STATUS = "The gateway reports no status. It may be starting or stopped."
OUT_OF_DATE = "The gateway&#x27;s status is out of date."


@pytest.mark.parametrize(
    "write, notice",
    [
        (lambda gateway: gateway.write_status(age=20), OUT_OF_DATE),
        (lambda gateway: gateway.write_status(age=-5), OUT_OF_DATE),
        (lambda gateway: gateway.write_status(schema=2), NO_STATUS),
        (lambda gateway: gateway.write_status_text("{"), NO_STATUS),
        (lambda gateway: gateway.write_status_text("[1]"), NO_STATUS),
        (lambda gateway: gateway.write_status(written_boottime_s="soon"), NO_STATUS),
        (lambda gateway: gateway.write_status_text('{"schema": 1, "written_boottime_s": NaN}'),
         NO_STATUS),
        (lambda gateway: os.unlink(gateway.status), NO_STATUS),
    ],
    ids=["stale", "from the future", "schema 2", "not json", "not an object", "text time",
         "not finite", "missing"],
)  # fmt: skip
def test_a_bad_status_file_gives_no_status_and_every_area_unknown(gateway, write, notice):
    write(gateway)
    for logged_in in (False, True):
        page = view(gateway, logged_in)
        assert ready(page)[:2] == ("No status", "off")
        assert notice in page
        for area in area_lines(page).values():
            assert (area.state, area.value, area.action) == ("", "Unknown", "")
        assert list_lines(page)["Network name (Wi-Fi)"] != ("", "Unknown")


def test_a_null_or_wrong_type_is_unknown_on_its_own_lines_only(gateway):
    gateway.write_status(ptp={"state": None}, sender={"ptime_us": "fast"})
    page = view(gateway)
    assert area_lines(page)["PTP clock"].value == "Unknown"
    assert list_lines(page)["Format"] == ("", "Unknown")
    assert area_lines(page)["AES67 sender"].value == "Sending"


def test_values_from_the_files_come_out_escaped(gateway):
    hostile = '<b>&"'
    gateway.write_status(airplay={"client": hostile}, nmos={"registry": hostile})
    page = view(gateway)
    assert hostile not in page
    assert "&lt;b&gt;&amp;&quot;" in page
    store_setting(gateway, "registry_url", hostile)
    gateway.write_status(nmos={"registry": ""})
    page = view(gateway)
    assert hostile not in page
    assert "Check that the registry at &lt;b&gt;&amp;&quot; runs" in page


def test_a_corrupt_settings_file_gives_the_error_page(gateway):
    with open(f"{gateway.folder}/settings.json", "w") as f:
        f.write("{")
    response = gateway.get()
    assert response.status == 500
    assert "Can&#x27;t read the settings" in response.text
