# Contributing

This repository is two things: a working AirPlay to AES67 gateway, and an example of clean,
reviewable code written with AI assistance. A change should leave both a little better.

## Code

The rules follow a relaxed reading of the coding norm of the 42 school network: small functions,
small files and short lines. They apply to every language in the repository: Python, C, C++,
shell and Ansible. The 100-character limit applies to code, which `tests/format.sh` checks; it
doesn't apply to the tables in Markdown files.

- **One file, one job.** The file's first comment or docstring says that job in one sentence.
- **Small functions.** Aim for 25 lines; 40 is the limit. A function does one thing, and its name
  says what.
- **Small files.** Aim for 200 lines or 10 functions. A larger file usually holds two jobs: split
  it by job, not by size.
- **Lines of 100 characters at most,** one statement per line. `tests/format.sh` formats C, C++,
  Python and shell; `tests/format.sh --check` lists what it would change.
- **Names over comments.** A comment says why, never what the next line does. Leave out comments
  that repeat a name, a type or a default.
- **No references to planning records in code.** A comment, docstring or test name explains the
  rule itself, not a spec row, an issue number or a review round. The specs in `docs/` point to
  the code, not the other way round.
- **The main path stays short.** Rare cases fail clearly rather than add branches. If a rare case
  needs handling, it goes in its own small function or file.
- **Real-time code changes with care.** The sender, the receiver and the PipeWire hooks run on
  the boards at 125 µs packet times. Keep their loops free of new allocations, locks and logging.

## Layout

- **One folder per component,** named for its job: `sender/`, `receiver/`, `nmos/`, `setup/` and
  `status/`. A component's source stays in its folder, whatever the language.
- **Shared kinds of things have their own folders:** `scripts/`, `ansible/`, `image/`, `release/`,
  `tools/`, `docs/` and `tests/`.
- **Tests mirror the components:** `tests/<component>/`.
- **Code that controls a component lives with its caller,** such as the adapter's Python in
  `nmos/`.
- **Every top-level folder is in the README's folder table** with one line on its job.
  `tests/format/test_layout.py` checks it.

## Tests

Each change comes with a test that fails without it. The offline suites need Docker, and run in
containers; see [tests/README.md](tests/README.md). Run `tests/run-all.sh format` before you
commit, and then the suites your change touches, one per call:

```sh
tests/run-all.sh setup
```

## Documents

Write in the voice of the [Google developer documentation style guide](https://developers.google.com/style):
plain, active, second person. A README describes what the code does today, not what is planned.

## Commits

Use the imperative mood in the subject, such as "Read the volume from its own file", and keep it
under 72 characters. The body says why.

## Send a change

To propose a change, open an issue to discuss it, or open a pull request against `main`. Say in the
pull request which suites you ran. To report a bug, open an issue; the
[README](README.md#documentation-and-contributing) lists what to include.
