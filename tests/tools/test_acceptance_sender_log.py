"""sender_log_check.py: the sender rate and FIFO verdict over one session."""

import pytest

import sender_log_check


def line(t, ratio=-100.0, fifo=46.0, under=0):
    return (
        f"t={t}s packets={t * 8000} fifo_ms={fifo} ratio_ppm={ratio} underflow={under} "
        "overflow=0 late_gt2ms=0 max_late_ms=0.32 eof=0"
    )


def session(ratio=lambda t: -100.0, fifo=lambda t: 46.0, under=lambda t: 0, first=1880, last=2120):
    return [line(t, ratio(t), fifo(t), under(t)) for t in range(first, last + 1, 10)]


def test_one_line_at_minus_718_ppm_with_a_block_mean_in_limits_passes():
    start = 1880 + 130  # the first line after the 120 s of start-up
    log = session(ratio=lambda t: -718.0 if t == start else -100.0)
    v = sender_log_check.judge(log)
    assert v.status == "PASS", v.invalid + v.failed


def test_a_block_mean_over_300_ppm_fails():
    assert sender_log_check.judge(session(ratio=lambda t: -350.0)).status == "FAIL"


def test_the_start_up_ratio_is_not_judged():
    assert (
        sender_log_check.judge(session(ratio=lambda t: -900.0 if t < 2000 else -100.0)).status
        == "PASS"
    )


@pytest.mark.parametrize("fifo", [29.9, 80.1])
def test_a_fifo_fill_out_of_30_to_80_ms_fails(fifo):
    assert (
        sender_log_check.judge(session(fifo=lambda t: fifo if t == 2050 else 46.0)).status == "FAIL"
    )


def test_an_empty_fifo_in_the_start_up_is_not_judged():
    assert (
        sender_log_check.judge(session(fifo=lambda t: 0.0 if t == 1880 else 46.0)).status == "PASS"
    )


def test_a_rising_underflow_count_fails():
    assert sender_log_check.judge(session(under=lambda t: int(t > 2000))).status == "FAIL"


def test_a_log_without_a_full_block_after_start_up_is_invalid():
    assert sender_log_check.judge(session(last=2040)).status == "INVALID"


def test_a_malformed_line_is_invalid():
    log = session()
    log[3] = "t=1910s packets=12 fifo_ms=oops"
    assert sender_log_check.judge(log).status == "INVALID"


def test_an_empty_log_is_invalid():
    assert sender_log_check.judge([]).status == "INVALID"
