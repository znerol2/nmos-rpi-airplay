"""Builds the pieces of the setup and settings forms: the field groups, the form tag and the
error summary. Every value from a form or a file goes through html.escape."""

from html import escape

from fields import attributes

CHECK_FIELDS = "Check the highlighted fields."
PACKET_TIMES = [("1000", "1 ms"), ("125", "125 µs")]
CLOCK_MODES = [("strict", "Strict"), ("fallback", "Fallback")]
ADDRESS_MODES = [("dhcp", "DHCP"), ("static", "Fixed address")]
# A radio group's error links to its first radio.
FIRST_INPUT = {"address": "f-address-dhcp"}

PLAIN = {"autocomplete": "off", "spellcheck": "false"}
ADDRESS_BOX = {"inputmode": "decimal", "maxlength": 15, **PLAIN}
WIFI_PASSWORD = {"type": "password", "autocomplete": "off", "minlength": 8, "maxlength": 63}
PTP_DOMAIN = {"inputmode": "numeric", "pattern": "[0-9]*", "maxlength": 3, "autocomplete": "off"}
NEW_PASSWORD = {"type": "password", "autocomplete": "new-password", "minlength": 8}


def error_summary(f, summary):
    """First in the view after a failed post. With its own text, such as a busy gateway's,
    it has no links; else it asks to check the fields and links to each, in form order. Call it
    after the form's fields are drawn."""
    if not (summary or f.failed):
        return ""
    mark = '<span class="mark" aria-hidden="true"></span>'
    html = f'<p class="fail">{mark}{escape(summary or CHECK_FIELDS)}</p>'
    if not summary:
        links = "".join(
            f'<li><a href="#{FIRST_INPUT.get(key, "f-" + key)}">{escape(f.labels[key])}</a></li>'
            for key in f.failed
        )
        html += f"<ul>{links}</ul>"
    return f'<div class="error-summary" role="alert">{html}</div>'


def group(title, fields, is_open=True):
    """A group of fields. A group that holds an error stays open, so the error is seen."""
    is_open = is_open or 'class="error"' in fields
    return f"<details{' open' * is_open}><summary>{escape(title)}</summary>{fields}</details>"


def form(action, fields, button, failed=False, style="primary"):
    attrs = attributes({"method": "post", "action": action, "novalidate": failed})
    return f'<form{attrs}>{fields}<button class="{style}">{escape(button)}</button></form>'


def country(f):
    return f.text(
        "country",
        "Two letters, such as GB. The Wi-Fi radio follows that country's rules.",
        autocomplete="country",
        maxlength=2,
        autocapitalize="characters",
        spellcheck="false",
        required=True,
    )


def ethernet_address(f):
    """The sheet hides the fixed address's fields while DHCP is chosen; without the sheet, they
    show."""
    ip = f.text("ip", "Such as 192.0.2.10.", **ADDRESS_BOX)
    router = f.text("router", "Its first three numbers match the address.", **ADDRESS_BOX)
    return f.radios("address", ADDRESS_MODES, f'<div class="fixed">{ip}{router}</div>')


def airplay_on_ethernet(f):
    hint = "Phones on the Ethernet network can play to the gateway too."
    return f.checkbox("airplay_on_ethernet", hint, "AirPlay on Ethernet too")


def names(f, gateway_name):
    hint = f"Empty: the gateway's name, {gateway_name}."
    return (
        f.text("ssid", hint, maxlength=32, **PLAIN)
        + f.text("airplay_name", hint, maxlength=63, **PLAIN)
        + f.text("nmos_label", hint, maxlength=63, **PLAIN)
    )


def media_network(f):
    clock_hint = (
        "Strict sends only on PTP time. Fallback keeps sending on the gateway's internal clock"
        " while PTP is lost."
    )
    return (
        f.text(
            "registry_url",
            "Empty: the gateway finds it with DNS-SD. Otherwise http://host:port.",
            inputmode="url",
            **PLAIN,
        )
        + f.text("ptp_domain", "0 to 127. Empty: 127.", **PTP_DOMAIN)
        + f.select("ptime_us", PACKET_TIMES)
        + f.select("clock_mode", CLOCK_MODES, clock_hint)
    )


def ssh_key(f):
    hint = "For the maintenance user gateway. One line, such as ssh-ed25519 AAAA… name."
    return f.text("ssh_key", hint, autocapitalize="none", **PLAIN)
