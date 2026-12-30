"""Turns a missing or broken saved file into the 500 reply that shows the way out."""

import page
import store


def answers_unreadable(handler):
    """A handler that answers 500 with the way out when a saved file is missing or broken."""

    def handle(*args):
        try:
            return handler(*args)
        except store.Unreadable:
            return 500, page.unreadable_page()

    return handle
