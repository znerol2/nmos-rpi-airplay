# Instructions for agents working on the settings page

These rules apply to every change in `setup/`: views, styles, texts and their tests.

1. Read [`DESIGN.md`](DESIGN.md) before you change a view or the stylesheet, and follow it. It holds
   the principles, the design tokens, the components, the state model and the limits.
2. The [settings page spec](../docs/settings-page.md) stays the source of behaviour and texts. A
   change to behaviour adds a row to its change log first. `DESIGN.md` sets the terms.
3. Keep the hard limits: no scripts, no web fonts, one inline stylesheet of at most 4 KiB, light and
   dark from the device only, and contrast and touch-target minimums.
4. Never hide a problem to make a view look calmer. A state the status data can't prove isn't shown.
5. Check a visual change with rendered screenshots at 360, 768 and 1280 px in light and dark, at
   320 px, and at 200 % zoom, as `DESIGN.md` describes.
6. Write texts in the Google developer documentation style.
