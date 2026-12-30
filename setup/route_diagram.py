"""Draws the routing diagram: the inputs and outputs with their states, and the
paths between them. Two SVGs, a wide one and a stacked one for narrow screens, share one visible
text equivalent. A solid path means the path is set, not that audio flows."""

from collections import namedtuple
from html import escape

from status_file import NUMBER, Unknown, look, need
from board_rules import receiver_source

TEXT_ID = "route-text"
SOLID = '<g fill="none" stroke="currentColor" stroke-width="2">'
DASHED = (
    '<g class="off" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4">'
)
NO_STATUS = "The routes are unknown, because the gateway's status is missing or out of date."
# An end of the diagram: its state class, or "", its name and its detail lines.
End = namedtuple("End", "state name details")
# A drawing's size, its headings' places, its ends' places in the order AirPlay, AES67 receiver,
# AES67 sender, Analog output, and its paths: AirPlay to the sender, AirPlay to the analog
# output, and the receiver to the analog output.
Layout = namedtuple("Layout", "css width height headings places paths")
WIDE = Layout(
    "h", 328, 156, ((0, 14), (188, 14)), ((0, 40), (0, 110), (188, 40), (188, 110)),
    ("M132 35H180", "M132 37C156 37 156 105 180 105", "M132 105H180"),
)  # fmt: skip
STACKED = Layout(
    "v", 166, 242, ((52, 14), (52, 146)), ((34, 36), (34, 80), (34, 166), (34, 210)),
    ("M30 31H22V161H30", "M30 33H6V201H30", "M30 75H14V209H30"),
)  # fmt: skip


def cut(detail):
    """A detail that fits beside its mark. The text equivalent keeps it whole."""
    return detail if len(detail) <= 17 else detail[:16] + "…"


def mark(state, x, y):
    """The state's mark, centred on x, y: the five shapes of the area lines."""
    shape = {
        "ok": f'<circle cx="{x}" cy="{y}" r="6"/>',
        "sync": (
            f'<circle cx="{x}" cy="{y}" r="5" fill="none" stroke="currentColor" stroke-width="2"/>'
        ),
        "off": f'<rect x="{x - 6}" y="{y - 1.5}" width="12" height="3"/>',
        "warn": f'<path d="M{x - 6} {y + 5}h12l-6-11z"/>',
        "fail": f'<rect x="{x - 5.5}" y="{y - 5.5}" width="11" height="11"/>',
    }.get(state)
    return f'<g class="{state}">{shape}</g>' if shape else ""


def end(item, x, y):
    """The mark, the name in weight 600, and up to two muted detail lines under it."""
    html = mark(item.state, x + 6, y - 5)
    html += f'<text x="{x + 18}" y="{y}" font-weight="600">{item.name}</text>'
    lines = "".join(
        f'<text x="{x + 18}" y="{y + 18 * number}">{escape(cut(detail))}</text>'
        for number, detail in enumerate(item.details, 1)
    )
    return html + (f'<g class="off">{lines}</g>' if lines else "")


def heading(text, place):
    return f'<g class="off"><text x="{place[0]}" y="{place[1]}">{text}</text></g>'


def drawing(layout, ends, set_paths):
    """One SVG. The paths that aren't set go first, so the set ones draw on top."""
    dashed = "".join(f'<path d="{d}"/>' for d, on in zip(layout.paths, set_paths) if not on)
    solid = "".join(f'<path d="{d}"/>' for d, on in zip(layout.paths, set_paths) if on)
    body = heading("Inputs", layout.headings[0]) + heading("Outputs", layout.headings[1])
    body += (f"{DASHED}{dashed}</g>" if dashed else "") + (f"{SOLID}{solid}</g>" if solid else "")
    body += "".join(end(item, *place) for item, place in zip(ends, layout.places))
    size = f'width="{layout.width}" height="{layout.height}"'
    return (
        f'<svg class="flow {layout.css}" {size} viewBox="0 0 {layout.width} {layout.height}"'
        f' fill="currentColor" font-size="14" role="img" aria-labelledby="{TEXT_ID}">{body}</svg>'
    )


def airplay_end(area):
    # After login, a playing line names the phone, and the detail is the name alone.
    return End(area.state, "AirPlay", [area.value.removeprefix("Playing from ")])


def receiver_end(status, logged_in):
    active = look(status, "receiver.active")
    if active is False:
        return End("off", "AES67 receiver", ["Off"])
    if active is not True:
        return End("", "AES67 receiver", ["Unknown"])
    try:
        details = list(receiver_source(status)) if logged_in else ["On"]
    except Unknown:
        details = ["On"]
    return End("ok", "AES67 receiver", details)


def sender_end(status, area, logged_in):
    details = [area.value]
    if logged_in and look(status, "sender.active") is True:
        try:
            port = need(status, "sender.dst_port", NUMBER)
            details = [f"{need(status, 'sender.dst_ip')}:{port:g}"]
        except Unknown:
            pass
    return End(area.state, "AES67 sender", details)


def text_equivalent(status, logged_in):
    """What the drawing shows, in words, with every detail whole."""
    active = look(status, "sender.active")
    first = {
        True: "AirPlay is routed to the AES67 sender.",
        False: "AirPlay isn't routed to the AES67 sender.",
    }.get(active, "The route from AirPlay to the AES67 sender is unknown.")
    second = {
        "ap": "AirPlay is routed to the analog output.",
        "rx": "The AES67 receiver is routed to the analog output.",
        "none": "Nothing is routed to the analog output.",
        "mixed": "The analog output route didn't apply.",
    }.get(look(status, "route.applied"), "The analog output route is unknown.")
    if active is True and look(status, "route.applied") == "ap":
        first, second = "AirPlay is routed to the AES67 sender and the analog output.", ""
    return " ".join(filter(None, (first, second, receiver_text(status, logged_in))))


def receiver_text(status, logged_in):
    active = look(status, "receiver.active")
    if active is False:
        return "The AES67 receiver is off."
    if active is not True:
        return "The AES67 receiver's state is unknown."
    if logged_in:
        try:
            return "The AES67 receiver is on, {} ({}).".format(*receiver_source(status))
        except Unknown:
            pass
    return "The AES67 receiver is on."


def routing(status, areas, logged_in, has_status):
    """Both drawings and the text equivalent. Before login, no address and no phone's name."""
    analog = areas["route"]
    ends = [
        airplay_end(areas["airplay"]),
        receiver_end(status, logged_in),
        sender_end(status, areas["sender"], logged_in),
        End(analog.state, "Analog output", [analog.value]),
    ]
    applied = look(status, "route.applied")
    set_paths = (look(status, "sender.active") is True, applied == "ap", applied == "rx")
    text = text_equivalent(status, logged_in) if has_status else NO_STATUS
    html = drawing(WIDE, ends, set_paths) + drawing(STACKED, ends, set_paths)
    html += f'<p class="hint" id="{TEXT_ID}">{escape(text)}</p>'
    if analog.state == "fail":
        html += f'<p class="hint">{escape(analog.action)}</p>'
    return html
