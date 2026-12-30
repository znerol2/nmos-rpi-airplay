"""Draws the clock offset history as an SVG graph with a caption. The graph has no script and no
text inside, so the caption carries what a screen reader needs."""

WIDTH, HEIGHT, SLOTS = 300, 120, 60
# The graph's half-height, in µs, is the smallest of these that holds every value.
SCALES_US = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)
NO_DATA = '<p class="hint">No offset data yet.</p>'
CAPTION_ID = "offset-caption"


def samples(history):
    """The history as numbers and None, padded at the old end to the graph's slots."""
    if not isinstance(history, list):
        return []
    values = [v if type(v) in (int, float) else None for v in history[-SLOTS:]]
    return [None] * (SLOTS - len(values)) + values


def point(slot, ns, scale_ns):
    clipped = max(-scale_ns, min(scale_ns, ns))
    return f"{slot * WIDTH / (SLOTS - 1):g},{(1 - clipped / scale_ns) * HEIGHT / 2:g}"


def lines(values, scale_ns):
    """One polyline for each run of samples. A missing sample ends the run. A run of one sample
    has no length, so its point goes in twice and the line's round cap draws it as a dot."""
    runs = [[]]
    for slot, ns in enumerate(values):
        if ns is None:
            runs.append([])
        else:
            runs[-1].append(point(slot, ns, scale_ns))
    html = ""
    for run in filter(None, runs):
        points = " ".join(run * 2 if len(run) == 1 else run)
        html += (
            '<polyline class="data" vector-effect="non-scaling-stroke" stroke-width="2"'
            f' stroke-linecap="round" points="{points}"/>'
        )
    return html


def micro(ns):
    return f"{ns / 1000:+.1f}".replace("-", "−")


def caption(found, scale_us, clipped):
    text = (
        f"Offset from the grandmaster, last 5 minutes. Scale: ±{scale_us} µs. "
        f"Range: {micro(min(found))} to {micro(max(found))} µs."
    )
    return text + " Some values are off the scale." * clipped


def offset_graph(history):
    """The graph and its caption, or a note when the history holds no sample."""
    values = samples(history)
    found = [ns for ns in values if ns is not None]
    if not found:
        return NO_DATA
    largest = max(abs(ns) for ns in found)
    scale_us = next((s for s in SCALES_US if s * 1000 >= largest), SCALES_US[-1])
    guides = "".join(
        f'<line class="{css}" vector-effect="non-scaling-stroke" x1="0" x2="{WIDTH}"'
        f' y1="{y}" y2="{y}"/>'
        for css, y in (("scale", 0), ("zero", HEIGHT / 2), ("scale", HEIGHT))
    )
    svg = (
        f'<svg class="graph" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="none"'
        f' role="img" aria-labelledby="{CAPTION_ID}">{guides}{lines(values, scale_us * 1000)}</svg>'
    )
    text = caption(found, scale_us, largest > SCALES_US[-1] * 1000)
    return f'{svg}<p class="hint" id="{CAPTION_ID}">{text}</p>'
