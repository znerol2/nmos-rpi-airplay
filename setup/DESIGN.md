# Design guidelines for the gateway's page

These guidelines apply to every view, style and text in `setup/`. The
[settings page spec](../docs/settings-page.md) stays the source of behaviour and texts.

## Purpose

The page is the gateway's front panel. It answers one question first: is the gateway working?
Then it lets you set the gateway up and change its settings.

It serves two readers:

- **Someone without network or broadcast training**, often on a phone in a venue, who wants
  AirPlay audio on the AES67 network and needs to know what to do when it doesn't play.
- **A broadcast or network engineer**, who checks PTP, the stream, NMOS and the addresses, and
  wants the numbers without hunting for them.

The first screen serves the first reader; the second reader's details are one tap or one view away.

## Credits

Some principles are paraphrased, not copied, from these sources:

- [charles-skills](https://github.com/LemonFace0309/charles-skills) by Charles Liu, MIT licence.
  The principles draw on charles-design-principles, charles-design-laws, charles-design-tips,
  charles-unslop and charles-polish.
- charles-unslop is adapted from [unslop](https://github.com/heydamir/unslop) by Damir
  Sokolovsky, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Principles

| ID | Principle | Why |
| --- | --- | --- |
| DG-1 | Status opens with one readiness sentence: a word and a mark, then what's happening. | People ask "is it working?" before anything else. |
| DG-2 | Five areas, always in the same order: PTP clock, AirPlay, AES67 sender, NMOS, Network. The AirPlay area becomes "Audio" once the status data proves a signal. | A fixed order lets the eye learn where a problem appears. |
| DG-3 | A state shows as a word and a mark shape. Colour repeats it, never replaces it. | Colour-blind readers, greyscale screens and glare. |
| DG-4 | Every problem line says what to do, in one short sentence beside the cause. | A warning without a next step leaves a beginner stuck. |
| DG-5 | Show only what the page can prove from the status data. Never hide a problem to look calm. | A false "Ready" costs a show. |
| DG-6 | The first screen holds what most people need on most visits. The rest sits behind a disclosure named for what it holds, at most two levels deep. | Less to read, nothing lost. |
| DG-7 | A disclosure that holds a problem renders open. | Problems are never one tap away. |
| DG-8 | Group with space, not with rules, boxes or cards. The gap between groups is at least twice the gap inside one. | Lines and boxes add noise and bytes. |
| DG-9 | Rules appear only in real tables, where they guide the eye along a row. | Diagnostics counters are a table; status lines aren't. |
| DG-10 | One left edge for labels, marks and values. | Fewer edges, faster scanning. |
| DG-11 | One primary action per view, drawn as a filled button. Other actions are text links. | The next step is obvious. |
| DG-12 | Cut any element whose loss nobody can name. | Each part costs reading time and bytes. |
| DG-13 | Labels sit above fields, with the hint under the label and the error at the field. | Works at 320 px and with screen readers. |
| DG-14 | Errors name the field and the fix, and the error summary links to each field. | You reach the field on a long form. |
| DG-15 | Type by role, few sizes, sentence case, regular body weight. | Hierarchy without decoration. |
| DG-16 | Neutrals come from one cool grey family; one accent; status colours keep their usual meanings. | An instrument, not a brand page. |
| DG-17 | Motion only as feedback: a button scales to 97 % while pressed. Nothing else moves. | Full page loads; no JavaScript; CPU on a Pi 3. |
| DG-18 | Contrast, 44 px targets, 16 px inputs and visible focus are floors, not goals. | Phones, gloves, captive portal browsers. |

## Tokens

### Colour

Ratios are against `--bg`; input rows are also checked on `--surface`. Text needs 4.5:1, marks 3:1.

| Token | Use | Light | Ratio | Dark | Ratio |
| --- | --- | --- | --- | --- | --- |
| `--bg` | Page | `#ffffff` | | `#131518` | |
| `--surface` | Inputs | `#ffffff` | | `#1c1f23` | |
| `--fg` | Text | `#1b1e22` | 16.7 | `#e7e9ec` | 15.0 |
| `--muted` | Labels, hints, the off mark | `#5a6068` | 6.4 | `#a4abb3` | 7.9 |
| `--border` | Input edges, graph zero line | `#767c84` | 4.2 | `#878e96` | 5.5 |
| `--rule` | Table rows, graph scale | `#dfe2e6` | Decorative | `#2f3338` | Decorative |
| `--accent` | Links, focus, primary button, synchronising | `#0b57d0` | 6.4 | `#8ab4f8` | 8.7 |
| `--ok` | Healthy | `#16733a` | 5.9 | `#7dca97` | 9.4 |
| `--warn` | Degraded, warning notes | `#8a5a00` | 5.9 | `#f0c75e` | 11.4 |
| `--fail` | Failed, errors, danger button | `#b3261e` | 6.5 | `#f4978e` | 8.4 |
| `--on` | Text on accent and fail | `#ffffff` | 6.4, 6.5 | `#131518` | 8.7, 8.4 |

A state class (`ok`, `sync`, `off`, `warn`, `fail`) sets `--c`, which the mark and the readiness
word use.

### Type

One system font stack, no web fonts, tabular figures throughout.

| Role | Size | Weight | Line height |
| --- | --- | --- | --- |
| Readiness sentence | 20 px | Word 600, rest 400 | 1.5 |
| View heading (`h2`) where shown | 24 px | 600 | 1.25 |
| Gateway name (`h1`) | 18 px | 600 | 1.25 |
| Body, values, inputs, group headings (`h3`, `summary`) | 16 px | 400; headings 600 | 1.5 |
| Labels in detail lists, hints, errors, notes | 14 px | 400 | 1.4 |

### Spacing and widths

- Scale: 4, 8, 12, 16, 24, 32, 40 px.
- Inside a group: 8 px between lines, 4 px between a label and its hint.
- Between groups: 32 to 40 px above an `h3`, 16 px above a `summary`.
- Page: 16 px side padding, content at most 36 rem wide and centred, on every screen.
- Area names: 8.5 rem wide; the value wraps under the name when less than 9 rem is left.

## Components

| Component | Markup | Rules |
| --- | --- | --- |
| Status summary | `p.ready.{state}`: mark, `<strong>` word, sentence | First in `main`. Words: Ready (healthy or off), Starting, Check (degraded), Not ready (failed), Applying, No status, Change failed, Unknown. Never "Ready" with a degraded or failed mark. The sentence says only what the data proves, such as "Studio iPad is playing; the AES67 sender is sending.", and names the cause of a problem and its fix. |
| Area line | `dl.areas > div.{state}`: `dt` with mark and area, `dd` with the state | Problem states are bold, with a `p.hint` holding the action. Hidden text "Warning: " and so on precedes the state. |
| Mark | `span.mark`, `aria-hidden` | CSS only: circle, ring, dash, triangle, square. 0.875 em. |
| Detail list | `dl.list`: label above value | Label 14 px `--muted`; value 16 px `--fg`. |
| Disclosure | `details > summary` | Named for its contents ("Names and addresses"), never "More". Open when it holds a problem (DG-7). |
| Form field | `label`, `p.hint`, `p.error`, `input` | Ids `f-`, `h-`, `e-` (U-15). Error: 2 px `--fail` edge and `aria-invalid`. `input.secret` masks its text while the box just before it isn't ticked. |
| Choice | `input` then `label.choice` | The input comes first, so CSS can react to `:checked`. 44 px row. |
| Error summary | `div.error-summary[role=alert]` | Square mark, the T-13 text, then a link to each field. No box. |
| Note | `p.note` | Warning text in `--fg` after a triangle. No box, no tint. |
| Buttons | `.primary`, `.danger`, `.secondary` | One primary per view, full width in forms. |
| Links | `a` | Underlined in text; the nav's current view keeps its underline. Refresh, Live and Stop sit in `p.meta`, each 44 px high. |
| Table | `table > tr > th[scope=row] + td` | Diagnostics only. Values right-aligned. Jargon rows carry a one-line `p.hint`. |
| Routing diagram | Two server-drawn SVGs, wide and stacked, then a visible caption (U-24, U-25) | A solid path means the path is set, not that audio flows. The stacked drawing shows below 22.4 rem. |
| Graph | Server-drawn SVG (U-19) | `--accent` data on `--border` and `--rule` guides; caption carries the numbers. |

## State model

| State | Word examples | Mark | Token |
| --- | --- | --- | --- |
| Healthy | Locked, Sending, Registered | Filled circle | `--ok` |
| Synchronising | Waiting for the PTP clock, Starting | Ring | `--accent` |
| Off or unconfigured | Off, No registry found | Dash | `--muted` |
| Degraded | Holdover, Sending on internal clock | Triangle | `--warn` |
| Failed | Not locked, AirPlay stopped, Link down, Route not applied | Square | `--fail` |

What sets each area's state, from data that exists today:

| Area | Healthy | Synchronising | Off | Degraded | Failed |
| --- | --- | --- | --- | --- | --- |
| PTP clock | `ptp.state` valid | `gateway.unit` activating, unless the port is SLAVE with a valid or holdover state | None | `holdover`; or `invalid` while sending on the internal clock | `invalid` after start |
| AirPlay | `airplay.state` playing or ready | `gateway.unit` activating | None | None | `gateway.unit` failed or inactive; `airplay.unit` not active |
| AES67 sender | `active`, clock `ptp` | `gateway.unit` activating | Not `enabled` and not active | `active`, clock `internal` | Enabled, not active; in strict mode with `ptp.state` invalid, "Stopped: waits for the PTP clock" |
| NMOS | `nmos.registry` set | `gateway.unit` activating | `""` and no `registry_url` set ("No registry found") | `""` with `registry_url` set | None; null after the start is Unknown |
| Network | `eth_speed_mbps` above 0 | None | None | None | 0; null, a read error, is Unknown |
| Analog output route (Playback, not an area) | `route.applied` `ap`, `rx` or `none` | None; `unknown` or null is Unknown | None | None | `mixed`: links match no route after a failed switch ("Route not applied") |

The spec's ladder (B-1) decides the order when several rows match: failed, then synchronising, degraded and Unknown. The readiness word comes from the worst area, after the badge's first rows: Applying, Change
failed, No status. A temperature of 80 °C or more adds a sixth, degraded line, "Board". A state
the data can't prove isn't shown (DG-5).

## Wording

Follow the [Google developer documentation style](https://developers.google.com/style/tone) for
voice, and these rules for terms:

- A label names what its line shows, and a value claims only what its data proves.
- Use the terms of the standards the reader knows: AES67 *stream*, NMOS *sender* and *receiver*
  (switched on and off by the controller), PTP and *holdover* (IEEE 1588), *IP address*.
- Sentences keep "the gateway". Labels next to network fields don't, because to network staff a
  "gateway address" reads as the router's.
- No abbreviations of product names, such as "RPi". The header already shows the model.
- An area's state is a few words, and its action starts with a verb. An action names the likely cause first, such as a recent save or a phone that left; a restart comes last.

## Limits

- No JavaScript, no web fonts, no images except the server-drawn SVG.
- One inline `<style>` of at most 4,096 bytes; a view at most 24 KiB; no `style` attributes.
- Themes from `prefers-color-scheme` only.
- No `:has()`, `oklch()`, `color-mix()` or flex `gap`; space with margins. Keep `word-wrap` beside `overflow-wrap` for older
  WebViews.
- No horizontal scroll at 320 px; nothing lost at 200 % zoom.
- Before login, no addresses and no client name.
- Opt-in refresh (U-23).

## Deviations from the sources

- **Opaque borders**, not translucent ones: marks and input edges need 3:1.
- **No easing, springs or roll animations:** full page loads and no JavaScript.
- **Hex colours**, derived by eye and checked by script, not `oklch()`.
- **Status colours** beside the single accent, because the state model needs them.

## Validation

For every visual change:

1. Render the views through the repo's own code.
2. Take screenshots with a real mobile viewport and a forced scheme: 360, 768 and 1280 px, in
   light and dark; 320 px; and 200 % zoom (160 CSS px).
3. Check for sideways scroll, targets under 44 px and clipped text. Check by hand what the
   test container can't render without a browser: the routing diagram's geometry and its stacked
   form below 22.4 rem, wrapping at 320 px and 200 % zoom, keyboard focus, and the fixed-address
   fields hidden while DHCP is chosen and shown with a fixed address.
4. Run the contrast script on both themes, and count the bytes of the sheet and each view.
5. Look at every screenshot and name the weakest thing on it. Fix it, then shoot once more.
