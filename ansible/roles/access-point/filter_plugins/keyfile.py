"""A filter for NetworkManager keyfiles, which GLib's KeyFile reads."""


def keyfile_text(value):
    """The text as the value of a keyfile line. GLib reads a backslash as an escape, ends the line
    at a newline and drops spaces before the value, so each of them needs its escape."""
    text = str(value)
    for char, escape in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t")):
        text = text.replace(char, escape)
    return "\\s" + text[1:] if text.startswith(" ") else text


class FilterModule:
    def filters(self):
        return {"keyfile_text": keyfile_text}
