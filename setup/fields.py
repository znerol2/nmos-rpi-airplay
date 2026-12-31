"""Draws form fields with their labels, hints and errors."""

from html import escape


def attributes(attrs):
    """HTML attributes from a dict. A True value is a bare attribute; an empty one is left out."""
    html = ""
    for name, value in attrs.items():
        if value is True:
            html += f" {name}"
        elif value:
            html += f' {name}="{escape(str(value))}"'
    return html


class Form:
    """Draws the fields of one form. values holds each field's text, errors each bad field's
    error text, both by the field's name, and labels each field's label."""

    def __init__(self, values, errors, labels):
        self.values = values
        self.errors = errors
        self.labels = labels
        # The fields with an error, in the order the form draws them, for the error summary.
        self.failed = []

    def notes(self, key, hint, warning=False):
        """The hint and the error under a label, and the attributes that tie them to the input."""
        html = ""
        ids = []
        if hint:
            html += f'<p class="{"note" if warning else "hint"}" id="h-{key}">{escape(hint)}</p>'
            ids.append(f"h-{key}")
        if key in self.errors:
            html += f'<p class="error" id="e-{key}">{escape(self.errors[key])}</p>'
            ids.append(f"e-{key}")
            self.failed.append(key)
        invalid = "true" if key in self.errors else None
        return html, {"aria-describedby": " ".join(ids), "aria-invalid": invalid}

    def text(self, key, hint="", label=None, warning=False, before="", **attrs):
        """An input, after the html of before. A password never goes back into the page."""
        notes, aria = self.notes(key, hint, warning)
        attrs = {"type": "text", "id": f"f-{key}", "name": key, **attrs, **aria}
        if attrs["type"] != "password" and attrs.get("class") != "secret":
            attrs["value"] = self.values.get(key)
        name = escape(label or self.labels[key])
        return f'<label for="f-{key}">{name}</label>{notes}{before}<input{attributes(attrs)}>'

    def secret(self, key, hint, label=None, **attrs):
        """A password that the user can show while typing it. The box has no name, so it isn't
        posted. It comes first, because the sheet can only change what follows a ticked box."""
        show = (
            f'<input type="checkbox" id="show-{key}">'
            f'<label class="choice" for="show-{key}">Show the password</label>'
        )
        return self.text(key, hint, label, before=show, **{"class": "secret"}, **attrs)

    def select(self, key, options, hint=""):
        """A list to pick from. options holds (value, text) pairs."""
        notes, aria = self.notes(key, hint)
        items = ""
        for value, text in options:
            selected = " selected" * (self.values.get(key) == value)
            items += f'<option value="{value}"{selected}>{escape(text)}</option>'
        attrs = attributes({"id": f"f-{key}", "name": key, **aria})
        label = f'<label for="f-{key}">{escape(self.labels[key])}</label>'
        return f"{label}{notes}<select{attrs}>{items}</select>"

    def checkbox(self, key, hint="", label=None, **attrs):
        """The box comes before its label, so the sheet can mute the label of a disabled box."""
        notes, aria = self.notes(key, hint)
        attrs = {
            "type": "checkbox",
            "id": f"f-{key}",
            "name": key,
            "checked": key in self.values,
            **attrs,
            **aria,
        }
        text = escape(label or self.labels[key])
        choice = f'<label class="choice" for="f-{key}">{text}</label>'
        return f"<input{attributes(attrs)}>{choice}{notes}"

    def radios(self, key, options, inside=""):
        """A group of radios, each before its label, then the html of related fields. All are
        children of one fieldset, so the sheet can hide the fields after a checked radio."""
        notes, aria = self.notes(key, "")
        chosen = self.values.get(key, options[0][0])
        radios = ""
        for number, (value, text) in enumerate(options):
            attrs = {
                "type": "radio",
                "id": f"f-{key}-{value}",
                "name": key,
                "value": value,
                "checked": chosen == value,
                "required": number == 0,
            }
            choice = f'<label class="choice" for="f-{key}-{value}">{escape(text)}</label>'
            radios += f"<input{attributes(attrs)}>{choice}"
        legend = f"<legend>{escape(self.labels[key])}</legend>"
        return f"<fieldset{attributes(aria)}>{legend}{notes}{radios}{inside}</fieldset>"
