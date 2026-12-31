"""The README's folder table lists every top-level folder, and only folders that exist."""

import os
import re

from helpers import REPO


def folder_table_names(readme):
    """Returns the folder names in the first column of the table headed `Folder`.

    Text inside a fenced code block doesn't count, and the header must be followed by a
    separator row.
    """
    lines = outside_code_blocks(readme)
    for i, line in enumerate(lines[:-1]):
        if re.match(r"\|\s*Folder\s*\|", line) and re.match(r"\|\s*-+\s*\|", lines[i + 1]):
            return table_first_column(lines[i + 2 :])
    raise AssertionError("the README has no folder table")


def outside_code_blocks(text):
    lines, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced:
            lines.append(line)
    return lines


def table_first_column(rows):
    names = []
    for row in rows:
        if not row.startswith("|"):
            break
        names.append(row.split("|")[1].strip().strip("`").rstrip("/"))
    return names


def top_level_folders(repo):
    return [d for d in os.listdir(repo) if os.path.isdir(os.path.join(repo, d)) and d[0] != "."]


def readme_text():
    with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
        return f.read()


def test_the_table_lists_every_top_level_folder_and_nothing_else():
    listed = set(folder_table_names(readme_text()))
    present = set(top_level_folders(REPO))
    assert sorted(present - listed) == [], "folders missing from the README table"
    assert sorted(listed - present) == [], "README table rows without a folder"


def test_the_parser_reads_only_the_folder_table():
    text = (
        "| Other | x |\n| --- | --- |\n| `a/` | y |\n\n"
        "| Folder | Job |\n| --- | --- |\n| `b/` | z |\n\n| `c/` | w |\n"
    )
    assert folder_table_names(text) == ["b"]


def test_a_copy_of_the_table_in_a_code_block_does_not_count():
    text = (
        "```\n| Folder | Job |\n| --- | --- |\n| `x/` | y |\n```\n\n"
        "| Folder | Job |\n| --- | --- |\n| `b/` | z |\n"
    )
    assert folder_table_names(text) == ["b"]


def test_a_header_without_a_separator_row_is_not_a_table():
    text = "| Folder | Job |\n| `x/` | y |\n\n| Folder | Job |\n| --- | --- |\n| `b/` | z |\n"
    assert folder_table_names(text) == ["b"]
