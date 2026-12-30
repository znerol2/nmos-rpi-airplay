"""The offset graph: where the samples sit, how the scale is chosen and what the caption says."""

import re

import pytest

import graph

NO_DATA = '<p class="hint">No offset data yet.</p>'


def polylines(html):
    """Each drawn line as a list of (x, y) points."""
    found = re.findall(r'<polyline class="data"[^>]*points="([^"]*)"', html)
    return [[tuple(map(float, point.split(","))) for point in line.split()] for line in found]


def caption(html):
    return re.search(r'<p class="hint" id="offset-caption">(.*?)</p>', html).group(1)


def test_sixty_samples_make_one_line_with_the_newest_at_the_right_edge():
    (line,) = polylines(graph.offset_graph([100 * i for i in range(60)]))
    assert len(line) == 60
    assert line[0][0] == 0
    assert line[-1][0] == 300


def test_a_short_history_sits_at_the_right_edge():
    (line,) = polylines(graph.offset_graph([100, 200, 300]))
    assert line[-1][0] == 300
    assert line[0][0] == pytest.approx(300 - 2 * 300 / 59, abs=0.01)


def test_a_missing_sample_splits_the_line():
    lines = polylines(graph.offset_graph([100, 200, None, 300, 400]))
    assert [len(line) for line in lines] == [2, 2]


def test_positive_offsets_are_drawn_above_the_zero_line():
    (line,) = polylines(graph.offset_graph([-500, 500]))
    assert line[0][1] > 60 > line[1][1]


@pytest.mark.parametrize(
    "largest_ns, scale",
    [(300, "1"), (1000, "1"), (1001, "2"), (4000, "5"), (60_000, "100"), (999_000, "1000")],
)
def test_the_scale_is_the_smallest_of_one_two_five_that_holds_every_value(largest_ns, scale):
    html = graph.offset_graph([-largest_ns, 0])
    assert f"Scale: ±{scale} µs." in caption(html)
    assert "off the scale" not in caption(html)


def test_the_caption_gives_the_range():
    html = graph.offset_graph([-600, 800])
    assert caption(html) == (
        "Offset from the grandmaster, last 5 minutes. Scale: ±1 µs. Range: −0.6 to +0.8 µs."
    )


def test_values_beyond_one_millisecond_sit_on_the_edge_and_the_caption_says_so():
    html = graph.offset_graph([5_000_000, 0])
    (line,) = polylines(html)
    assert line[0][1] == 0
    assert "Scale: ±1000 µs." in caption(html)
    assert caption(html).endswith("Some values are off the scale.")


def test_the_graph_is_an_image_named_by_its_caption_with_no_text_inside():
    html = graph.offset_graph([100, 200])
    svg = re.search(r"<svg.*</svg>", html).group(0)
    assert 'role="img" aria-labelledby="offset-caption"' in svg
    assert 'viewBox="0 0 300 120"' in svg
    assert not re.sub(r"<[^>]*>", "", svg)


@pytest.mark.parametrize("history", [None, [], [None, None], "slow", [True, "x"]])
def test_without_data_there_is_only_a_note(history):
    assert graph.offset_graph(history) == NO_DATA


def test_a_sample_between_two_gaps_still_shows():
    # A one-point line has no length, so the point is drawn twice and the round cap makes a dot.
    lines = polylines(graph.offset_graph([640, None, 820]))
    assert len(lines) == 2
    assert all(len(line) == 2 and line[0] == line[1] for line in lines)
