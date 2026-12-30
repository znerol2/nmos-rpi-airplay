# Review stop 4: wave 3

[Work order](../work-order.md) · [Parked items](../parked.md) · [Adapter contract](../../adapter-contract.md) · [Stop 3](stop-3.md)

Status: wave 3 is complete. The gateway runs as service users from a checked, root-owned release. Two Ansible playbooks install it, a container builds the release from pinned inputs, and the README describes both setups. Every suite passes. Wave 3 itself touched no Pi; the only board work was the two read-only lookups below. The owner's decisions are at the end of this note. Every commit below is on the owner's Forgejo preview, and nothing goes to GitHub before the owner says so.

## Commits

| Commit | What it does |
| --- | --- |
| Run the gateway as a service user from an installed release | WP-F2a: the runner, the units and the settings helper, with the challenger's points. |
| Add the Ansible playbooks that install the gateway | WP-F2b: the image and device playbooks and the release check, with the challenger's points. |
| Build the gateway release in a container, with its release workflows | WP-R1: the release tarball, the driver and PipeWire builds, the two workflows and the verify script, with the challenger's points. The tone node leaves the repository. |
| Make the README match the installer and the release build | WP-G. |
| Add the AES67 packet-time research note | [`aes67-packet-times.md`](../../packet-times.md), the owner's research on every AES67 packet time, copied on the owner's request. |
| Record review stop 4 | This note, the work order's status, its rule 11 and its release text, and P-65. |

WP-F2 is two commits, because the runner and the playbooks each needed a full review. The playbooks read what the runner records, so the runner came first.

## Packages

| Package | Agent | Result | Independent review | Production lines against budget |
| --- | --- | --- | --- | --- |
| WP-F2a runner and units | Opus 5.5, High | The gateway runs from `/opt/aes67-gateway/current` as `aes67-gateway`, inside the namespace, with systemd's runtime, state and configuration folders. `scripts/aes67-settings.py` reads `identity.env` and `settings.json` once and exits 2 on a value it can't use, which systemd doesn't restart. The runner reports ready only after the clock settles, `alsa-hw0` is the graph's only driver, and the capture, sender, adapter, route and Node API work, each with a time limit. ptp4l runs as `aes67-ptp` with two capabilities, and every `pmc` read uses its read-only socket. AirPlay runs as the service user from a root-owned script. The runner is a 70-line main path that sources one helper file per job. | Challenger: 3 blocking, 12 should fix, nits. | +916, −752 against about 400. See below. |
| WP-F2b playbooks | Opus 5.5, High | `ansible/image.yml` needs no board. `ansible/device.yml` writes the identity from the CPU serial and the inventory, and picks the analog driver from the board's model. A release is unpacked as root, checked file by file against its manifest, and becomes `current` only then; the one it replaces stays as `previous`. A run after a failed one still restarts the gateway. | Challenger: 2 blocking, 10 should fix, nits. | +605, −78 against about 400. See below. |
| WP-R1 release build | Opus 5.5, High | `release/build.sh` builds the tarball in the build image from `git archive HEAD`: the programs, nmos-cpp from its pin, the patched PipeWire 1.4.2 stage, the Pi 4 driver for `6.18.65+rpt-rpi-v8`, and a manifest that lists every file. Every download has a version and a sha256, and the build image takes its packages from one Debian snapshot. Two clean builds gave the same digest. Two workflows build the images and, for an annotated tag on `main`, a draft release with `SHA256SUMS`, an SPDX SBOM and attestations. `release/verify.py` checks a download. | Challenger: 0 blocking, 10 should fix, nits. | +660, −1,535 against about 400; the tone node is most of the removed lines. See below. |
| WP-G README | Sonnet 5.5, Medium | The README names the tested profile, splits the setup into "Standalone AirPlay speaker" and "Gateway (Ansible)", and says before each procedure where it runs, from which folder, with which rights and what you see. The identity example passes the settings helper, and the sink settings are `settings.json` keys. | No challenger in the plan. The writer walked every command: the ones that run offline ran, and the others were checked by their file and option names. | Documentation only. |

**WP-F2a is over budget.** About 400 of its changed lines are the runner's body, which moved from one 430-line file into eleven helper files by job, so they count as removed and added. The rest is the settings helper, the namespace and AirPlay units, and the fixes from the review.

**WP-F2b is over budget.** No playbook existed before it. The 605 lines are seven roles, two playbooks and the release check (61 lines), with no older code to replace.

**WP-R1 is over budget.** 127 of its lines are the two workflows, 31 the pinned download lists and 40 the manifest schema. Most of the rest are files the work order asks for: `release/verify.py`, `release/sbom.py` and `release/manifest.py`.

## Owner rules during the wave

On 2026-12-15 the owner asked for minimal, human-reviewable code, with the handling of rare cases kept apart, and "one file, one job". The lead set this compromise, and rule 11 of the work order now holds it:
- One file, one job, with a one-sentence header that has no "and".
- Functions about 25 lines, 40 at most. Files about 5 to 10 functions or about 200 lines; past that, split by job. Lines within 100 characters.
- The main path first. Rare cases fail clearly or live in their own file.
- The limits apply to new and rewritten files. Older files over them wait for a later package (P-65), with no refactor now.

The folds of WP-F2a and WP-F2b followed it: several of the challenger's points were parked instead of built (P-45 to P-55), and the runner was split by job. WP-R1 and WP-G started under it. Three new test files hold 11 to 14 short test functions each; the lead kept them so.

## Independent review

A challenger (Fable 5.2, High, read-only) reviewed each code commit. It saw the code, the findings, the work order and the commit messages, whose claims it was asked to check, and not the lead's view.

**WP-F2a: 3 blocking, 12 should fix, nits.**

| Point | What the lead did |
| --- | --- |
| Blocking: the namespace unit failed on every clean start. Under `set -e`, deleting a namespace that doesn't exist stopped the script. | Fixed. A test runs the script with a fake `ip` and fails on the old script. |
| Blocking: the service user could run code as root. Root's `+` steps read `airplay.env` too, which the user can write; the challenger showed `LD_PRELOAD` reaching root. | Fixed. A root-owned script in the release reads the file in the user's own process, and the unit reads no environment file. The units suite's live-receiver case fails on the old units. |
| Blocking: after ptp4l exits, the gateway stops and doesn't start again. | Fixed: the PTP unit wants the gateway. The units suite kills ptp4l and fails on the old units. |
| Should fix: the start limit ran out twice as fast, because the AirPlay unit started the gateway again during its restart wait. | Fixed: the gateway starts AirPlay once it's ready. In a systemd lab, failed starts are now 6.2 s apart, against back to back before. |
| Should fix: the live shairport-sync didn't come back after a gateway failure, because the stop step read a file in a folder systemd had removed. | Fixed with the blocking point on `airplay.env`. |
| Should fix: the receiver log could fill `/run`. | Fixed: the runner empties it past 4 MB. A test fails on the old runner. |
| Should fix: nothing set the CPU governor any more. | Moved to the playbook's kernel command line. |
| Should fix: a sender that died while idle went unnoticed. | Fixed: the runner watches the sender's control socket. A test kills the sender; on the old runner it timed out. |
| Should fix: the namespace unit didn't retry, the unit tests checked only the syntax, and `s1.py` read the whole boot's journal every 3 s. | Fixed. A units suite runs the real units under systemd as PID 1. |
| Should fix: the strict settings parser refuses the README's `identity.env` example; any node start error counts as a refused setting; `wait_for` counts tries, not seconds; the clock stamp path on the D3 layout. | Parked under the owner's rule (P-45 to P-47, P-51). WP-G fixed the README example. Two of them are decisions below. |
| Nits | The cheap ones are fixed: stale comments, unused PipeWire helpers, the Node API port probe. The ABORT exit, the diagnostic snapshots, misspelled keys and `floor.py`'s override mode are parked (P-48 to P-50, P-52). |

**WP-F2b: 2 blocking, 10 should fix, nits.**

| Point | What the lead did |
| --- | --- |
| Blocking: a release that lacked files the units need passed the check and became current. | Fixed: the manifest lists every file of the release, and the check verifies each one. WP-R1 makes the real build do the same. The missing-file test also passes on the old check, so it guards the rule but doesn't prove the fix. |
| Blocking: a run after a failed one didn't restart the gateway, and neither did a new identity. | Fixed: a restart role compares the release and identity the runner recorded with the installed ones. With the role removed, both tests fail. The restart under real systemd isn't proven. |
| Should fix: with umask 000 the release was writable by everyone, and a link to another user's file passed the check. | Fixed: the check refuses a file root doesn't own, a group or other write bit, and a link out of the release. With those rules removed, the test fails. |
| Should fix: one playbook mixed the image and the board steps, the switch file did five jobs, and a role edited the release between the unpack and the check. | Two playbooks, the switch split by job, and the WirePlumber profile ships in the release. |
| Should fix: no package task, `nqptp` enabled in two places, and the enabled file written on every run. | One package task with `libsndfile1`; `nqptp` only in `build-airplay2.sh` (kept in the lab archive); the enabled file only with the first release. With that condition removed, the turned-off test fails. |
| Should fix: the reply route, the D3 layout and the command on the board for the tuning list. | Parked (P-53 to P-55). |
| Nits | Fixed, among them the serial console comment and the retired housekeeping script, which is deleted. |

**WP-R1: 0 blocking, 10 should fix, nits.** The challenger confirmed each action hash against the version its comment names, and the permissions of every job against the work order. The session lead added one point of its own: the build copied `scripts/` from the working tree after its clean-tree check.

| Point | What the lead did |
| --- | --- |
| Should fix: the workflow fetched the tag again after the checkout had checked it, so a tag moved during the run could get a commit that isn't on `main` attested. | Fixed: the second fetch is gone, and the workflow compares the manifest's tag with the pushed tag. Only the workflow test checks the workflow offline. |
| Should fix: the same commit gave other bytes with a reused nmos-cpp, another mount path or other `BUILD` and `IMAGE_DIGEST` values; untracked files reached the release; files edited during a build did too. | Fixed: the build unpacks `git archive HEAD` at a fixed path and builds only from there, always builds nmos-cpp from its pin, and takes the build image from `release/build-image`. The `build` field is gone, so anyone who rebuilds a commit gets the same manifest. Tests: an untracked file stays out, and a dirty tree is refused. |
| Should fix: `verify.py`'s manifest check, three of its five policy flags and a missing file had no failing test, and an extra tarball member passed. | Tests added for each, and one set comparison refuses the extra member. Each test fails on a copy with its check removed. `verify.py` now prints its usage and stops after the attestation problems. |
| Should fix: the sort order, the owner and the gzip header of the tarball had no failing test. | The second pack differs in order and owner, and the test reads the gzip header. Removing the sort or the owner makes it fail. Without `-n`, gzip 1.13 writes the same header from a pipe, so that copy still passes. |
| Should fix: nothing offline ran `build.sh` or `sbom.py`. | Tests for the clean-tree refusal, the untracked file and `sbom.py`. The SBOM date now comes from the commit time. The full build runs only in the container. |
| Should fix: the manifest named shairport-sync and `nqptp`, which the release doesn't hold. | The two pins are gone from the manifest. AirPlay is still built on the board: P-60 and a decision below. |
| Should fix: the release ships every top-level script and the package documentation; no version, commit or manifest digest in `/status`. | Parked (P-61, P-62). |
| Nits | Fixed: the Debian URLs moved to the snapshot, a manual trigger for the image workflow, the tone node's last two comments, two long lines and the file headers. Parked: the Raspberry Pi archive URLs, which go away when the archive moves on (P-63), and a lost nmos-cpp build log (P-64). |

## Tests

At stop 3, `tests/run-all.sh` ran 238 tests in seven suites. It now runs 299 tests in ten suites, and all pass: `format` 9, `tools` 116, `rtp_rx` 24, `sender` 14, `adapter` 48, `node` 16, `build` 33, and the new `runner` 22, `ansible` 12 and `units` 5. The `units` suite runs systemd as PID 1 in its own privileged container. `verify_commits.sh` passes at each code commit.

Each fix sits next to a test that fails without it:

| Tests | Run against | Result there |
| --- | --- | --- |
| Runner suite | The runner before WP-F2a, and the commit before the fold | Ready before any part worked; `pmc` on the read-write socket; no driver, capture or adapter check; an ignored copy error; exit 3 for a refused setting. Before the fold: the namespace start with no namespace (exit 1), a 5 MB receiver log kept, a killed sender unnoticed after 15 s, the wrong Node API port, and `s1.py`'s journal command. |
| Units suite | The units before the fold | A ptp4l kill left the gateway stopped, the live shairport-sync stayed off after a gateway failure, and the namespace unit didn't retry. Exit 2 and the socket modes pass on both. |
| Ansible suite | Each rule undone in a copy | A bad release became current, also on a first install; no previous link; tarball owners and modes kept; a second run not clean; the wrong driver for the Pi 4; no restart after a failed run or with a new identity; a gateway the operator turned off came back; a file of another user, a 0666 file and a link to `/etc/passwd` passed. |
| Build suite | The scripts before WP-R1, and the fixed code with one check removed at a time | Before WP-R1: 13 failures and 4 errors. Of the 12 copies with a check removed, 11 fail a test; the gzip `-n` copy passes, as above. |

A real release build of the WP-R1 commit took 6 minutes. Its manifest lists 641 entries. Unpacked as root, the playbook's check accepted it, and refused it with one file changed and with one missing. Before the fold, two clean builds of the same commit gave one sha256.

## Findings

The code parts of these findings are done offline. None counts as closed until the board checks in wave 4 pass.

| Finding | Done in wave 3 | Still open |
| --- | --- | --- |
| ER-01 privileged files | The release and every unit belong to root. The gateway, ptp4l and AirPlay run as service users, and no root step reads a file a service user can write. | `sudo` for the service account (P-41, a decision below). |
| ER-02 install and readiness | A release becomes current only after its check, and ready means every part works. | A real install on each board. |
| ER-07 receiver claim | The README names the tested profile and drops the level claim, as the node did in wave 2. | None in the text. |
| ER-10 build artifacts | The release builds in a container from the commit and from pinned inputs, and its manifest lists every file. Two clean builds match. | The workflows never ran. AirPlay is built on the board (P-60). |
| ER-11 saved state | A failed state save stops the runner. The PTP clean-up acts only on the service's own namespace and process. | The clock stamp path on the D3 layout (P-51). |
| ER-12 settings | One checked settings file, and the identity from the serial and the inventory. | A saved group after an address change (P-33). |
| ER-14 handoff | Each README procedure states its host, folder, rights and output. The lab's Phase 8 handoff opens with a dated status block. | None in the text. |

## Parked items

Added in wave 3, all in the [parked list](../parked.md):
- P-37, P-38 and P-40 to P-44 from the runner and the playbooks: the runner's debug diagnostics, the fixed interface name, the driver chosen at install time, `sudo` for the service account, a kernel update, the host name, and a dry run without a release.
- P-45 to P-55 from the two folds, parked under the owner's rule instead of built.
- P-56 to P-64 from the release build: the bundled libraries, no attestation of the build images, the SBOM attestation that `verify.py` doesn't check, an SBOM made from the manifest, AirPlay built on the board, the extra files in the release, no release version in `/status`, the Raspberry Pi archive URLs, and a lost build log.
- P-65, which this note adds: the older files over the limits of rule 11, for a later package.

Done: P-16 to P-20 and P-22, in the release build. P-21 now has the real patch offsets. P-39, the receiver log, was dropped during the WP-F2a fold, because the runner now bounds the log, so the list has no row with that number.

## Board lookups

Before the wave, the lead read `aes67_receiver_ptimes_us` on both boards, read-only. Every copy holds `1000,125` on the Pi 3 and on the Pi 4, so no list holds 250, the value the node now refuses. The Pi 4 runs `6.18.65+rpt-rpi-v8`, the kernel the release builds the driver for. Its package changelog names raspberrypi/linux commit `5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb`. The Pi 3 runs `6.18.60+rpt-rpi-v8`.

## Not proven

These need a board, GitHub or both, which wave 3 didn't touch:
- Every unit under the boards' systemd: ptp4l with only `CAP_SYS_TIME` and `CAP_NET_BIND_SERVICE` and its sockets, shairport-sync as the service user in the host namespace, the gateway's return after a ptp4l kill, and the size of `/run`.
- That a real `pw-dump` at start shows `alsa-hw0` as the only driver.
- The playbook's restart under real systemd; the tests use a fake `systemctl`.
- The release's PipeWire libraries and driver on a board. The container's PipeWire build finds D-Bus and libcap but not SELinux, which may differ from the lab build the Pi 3 runs.
- That a fresh Raspberry Pi OS Lite has the node's other libraries (P-56).
- The workflows. No build image is published yet, so `release/build-image` doesn't exist, and the release workflow stops until the owner commits it. No attestation was made, and the SPDX file never went through a validator. Whether the release job can pull a new GHCR package without logging in, and whether `snapshot.debian.org` answers GitHub's runners reliably.
- Three test failures under load, once each, which passed when run again: an adapter and a runner test during a run beside another build (their names weren't kept), and the runner's saved-state test during the double build.

## During the wave

- The Docker VM ran out of space three times. The leads and the session lead removed unused build cache with `docker builder prune -f`, once with `-a` as well, which also cleared other projects' cache, and removed the unused wave 2 test image. No running container was touched.
- Before the rule reached it, the WP-F2a challenger ran `rm -rf` three times inside its own scratch folder on the Mac. Nothing else was removed.

## Decisions for the owner

The owner took the decisions below on 2026-12-15, each as the lead recommended.

1. **Package sizes.** WP-F2a, WP-F2b and WP-R1 are over their budgets, for the reasons under [Packages](#packages). The lead recommends keeping all three: what's left is moved code, new roles and files the work order asks for. **Owner, 2026-12-15:** keep all three as they are.
2. **Timer scheduling on the Pi 4.** The patched Pi 4 driver was tested with timer scheduling on, but the playbook's first `settings.json` leaves `aes67_sink_tsched` off. Today the README tells the operator to turn it on. The lead recommends that the model data name the sink settings each driver was tested with, and that `settings.json` override them, as `aes67_sink_driver` already overrides the driver. That change is small, and it belongs before the wave 4 install. **Owner, 2026-12-15:** the model data names the sink settings each driver was tested with, and `settings.json` overrides them. The change comes before the wave 4 install.
3. **AirPlay in the release (P-60).** shairport-sync and `nqptp` are built on the board, so D4 ("ship built artifacts") isn't met for them. The lead recommends keeping the board build for wave 4 and shipping them with the appliance image (WP-I). **Owner, 2026-12-15:** build them on the board for wave 4, and ship them with the appliance image (WP-I).
4. **The MAC address rule.** The playbook gives the macvlan the address `02:aa:67:xx:xx:xx`, from the last three octets of the LAN address in hex. The lab plan's rule keeps the same first three bytes, then two zero bytes, then the last octet's decimal digits as the last byte. That isn't a valid address for octets of 100 and up. The lead recommends the hex rule. **Owner, 2026-12-15:** the hex rule.
5. **`sudo` for the service account (P-41).** The appliance has no `sudo`, but the playbook needs it to become root. The lead recommends keeping it until the image work (WP-I) builds the appliance without it. **Owner, 2026-12-15:** keep it until WP-I builds the appliance without it.
6. **The clock stamp path on the D3 layout (P-51).** The lead recommends deciding it with the partition layout in WP-I. **Owner, 2026-12-15:** decide it with the partition layout in WP-I.
7. **Any node start error stops the gateway (P-45).** Exit status 2 ends the restarts, so a bad setting doesn't loop, but a crash at start stops the gateway too. The lead recommends keeping it: a stopped gateway with a clear journal line is easier to find than a loop. **Owner, 2026-12-15:** keep it.
8. **The bundled libraries (P-56).** The release carries the node's libcpprest, Boost and libdns_sd from the build image, so they get security updates only with a new release. The lead recommends accepting that for now. **Owner, 2026-12-15:** accept it for now.
9. **Wave 3 on the Forgejo preview.** The lead recommends pushing these commits there through a clone that holds only `main`, so the owner can read them. **Owner, 2026-12-15:** push it.

## Next: wave 4

First comes the change of decision 2, with a test that fails before it. Then wave 4 installs the release with the playbooks on both boards and runs the checks under [Not proven](#not-proven), one step at a time with the owner. Before the first tagged release, the owner creates the ruleset that protects `v*` tags on GitHub; the repository can't record it. The build image must be published, or the release built locally, before the boards get a release.
