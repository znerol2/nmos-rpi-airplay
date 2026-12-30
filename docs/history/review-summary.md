# Engineering review of rpi-airplay

**Hold the shared Pi 3 and Pi 4 installation procedure at the release gate.** Both gateways exchanged stereo audio in the recorded lab runs. A fresh install still depends on manually assembled artifacts and can report readiness with missing audio. The tests can accept incomplete evidence, and several control-plane values can diverge from the media path.

The review found **10 confirmed major findings**, **one unresolved major driver risk**, and five minor or editorial findings, including one unresolved evidence gap. It found no critical issue under the stated scope. It covers the working tree at commit c746765ae90b2b712e11bd6f2aa545e5ad8ef87c, including 48 appended floor results and three local Pi 4 trace pairs. [Baseline and capture coverage](scope.md)

## Address first

1. **Protect and validate the release before switching services.** Use a root-owned artifact set, explicit board inputs and functional readiness checks. Keep a recoverable prior release and test state persistence. [ER-01](findings.md#er-01) · [ER-02](findings.md#er-02) · [ER-10](findings.md#er-10) · [ER-11](findings.md#er-11)
2. **Make the acceptance tests prove that the configured path ran.** Require a fresh service or process generation, expected traffic and session evidence, complete samples and all stated counters. Start with failed restart, missing audio and stale log cases. [ER-06](findings.md#er-06)
3. **Align reported connections with media.** Count actual local send acceptance, publish real socket parameters, filter the negotiated receiver source, handle RTP restart and preserve audio on a failed change. Tie clock and SDP state to the media timeline. [ER-03](findings.md#er-03) · [ER-04](findings.md#er-04) · [ER-05](findings.md#er-05) · [ER-08](findings.md#er-08)
4. **Name the tested stereo profile and keep the Pi 4 driver choice explicit.** The gateway receiver implements stereo at 125 µs and 1 ms. The full ST 2110-30 Level A and B receiver claims exceed that scope. The recorded v3 driver improved some Pi 4 trials, but completion accounting and both-board soak remain open. [ER-07](findings.md#er-07) · [ER-09](findings.md#er-09)

## Preserve these behaviors

- Keep PTP independent of routine gateway restarts. Retain the startup settle window and bounded wait for the namespace and PTP process. Gateway startup (`scripts/phase5-gateway-run.sh` (kept in the lab archive)) · Clock settle (`scripts/phase5-gateway-run.sh` (kept in the lab archive))
- Keep the analog hardware mixer fixed while software AirPlay volume and the session fade act on the AirPlay stream. Continue carrying AirPlay on the network branch while the analog sink plays the network input. Route topology (`scripts/phase3-route-fan.sh` (kept in the lab archive)) · Volume hook (`scripts/phase6-session-hook.sh` (kept in the lab archive))
- Keep stable NMOS UUIDs, distinct names and IS-08 identities, bounded receiver buffers, and saved connections through planned restart. Preserve the staged package digest checks and the rollback evidence in the Phase 8 record. Identity defaults (`nmos/src/node_implementation.cpp`) · Receiver ring (`nmos/rtp_rx.c` (kept in the lab archive)) · Package checks (kept in the lab archive) · Phase 8 rollback (kept in the lab archive)

## Evidence still needed

Current binaries, module identity, scheduler settings and dependency closure require board checks. The new identity needs cold reboot and mDNS verification. The wider release needs measured audio during load and connect transitions, coverage at both packet times, matched stock and patched Pi 4 trials, and a soak on each board. PTP profile and AES67 verdicts require the applicable normative text and timing tests. The [requirements matrix](requirements-matrix.md) separates source observations from interoperability measurements.

The review used static inspection and retained evidence. It changed only these six review files. [Scope and reviewer assignments](scope.md) · [Findings](findings.md) · [Requirements matrix](requirements-matrix.md) · [Roadmap](review-roadmap.md) · Machine-readable findings (kept in the lab archive)
