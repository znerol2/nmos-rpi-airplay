"""The limits every acceptance tool applies, in one table."""

# Every limit the tools apply. To change one without editing this file, set AES67_LIMITS to a JSON
# object, for example AES67_LIMITS='{"ptp_p99_us": 40}'. Each tool prints the values it used.
LIMITS = {
    # PTP convergence test: restarts, offsets recorded after the lock, and the offset limit
    "ptp_restarts": 5,
    "ptp_post_seconds": 180,
    "ptp_samples_per_second": 8,  # ptp4l summary_interval -3
    "ptp_lock_seconds": 120,
    "ptp_p99_us": 150,
    # Receiver counters (idle, connect and load tests): the most after the start-up seconds,
    # which a run must outlast by the steady seconds
    "startup_seconds": 15,
    "steady_min_seconds": 30,
    "max_under": 0,
    "max_lost": 0,
    "max_resync": 0,
    "max_sink_xruns": 0,
    # Idle receiver tests only
    "max_late": 0,
    "max_slip": 0,
    "cycle_max_ms": 11,
    "prebuffer_min_ms": 5,
    # How complete a run must be: the sample count tolerance, the share of the expected RTP packets
    # that must arrive, and the lowest load average that shows the load reached the board
    "window_tolerance": 0.01,
    "window_slack_samples": 2,
    "max_gap_seconds": 2,  # the longest stretch without a log line or sample inside a window
    "rtp_min_fraction": 0.9,
    "load_min": 2.0,
    # Sender rate test: start-up and block lengths of the log, the mean ratio of a block, the FIFO
    "sender_startup_seconds": 120,
    "sender_block_seconds": 60,
    "sender_block_ppm": 300,
    "sender_fifo_min_ms": 30,
    "sender_fifo_max_ms": 80,
}
