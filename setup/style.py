"""Holds the style sheet: the eleven tokens of DESIGN.md, light by default and dark when the device
asks for them, then the rules. The page serves it without line breaks, within 4,096 bytes, and
with no :has(), oklch(), color-mix() or flex gap, which older WebViews lack."""

LIGHT = (
    "--bg:#fff;--surface:#fff;--fg:#1b1e22;--muted:#5a6068;--border:#767c84;--rule:#dfe2e6;"
    "--accent:#0b57d0;--ok:#16733a;--warn:#8a5a00;--fail:#b3261e;--on:#fff"
)
DARK = (
    "--bg:#131518;--surface:#1c1f23;--fg:#e7e9ec;--muted:#a4abb3;--border:#878e96;--rule:#2f3338;"
    "--accent:#8ab4f8;--ok:#7dca97;--warn:#f0c75e;--fail:#f4978e;--on:#131518"
)
# One rule or a few short ones per line; the lines join without a separator.
RULES = """\
*{box-sizing:border-box}
body{max-width:36rem;margin:0 auto;padding:16px 16px 48px;background:var(--bg);color:var(--fg);\
font:16px/1.5 system-ui,-apple-system,sans-serif;\
font-variant-numeric:tabular-nums;word-wrap:break-word;overflow-wrap:anywhere}
h1,h2,h3{margin:0;font-weight:600;line-height:1.25}
h1{font-size:18px}
h2{margin:32px 0 16px;font-size:24px}
h3{margin:40px 0 8px;font-size:16px}
p{margin:0 0 16px}
nav{display:flex;flex-wrap:wrap}
nav a{display:flex;align-items:center;min-height:44px;margin-right:12px}
nav a:not([aria-current]){text-decoration:none}
nav form{margin-left:auto}
nav .secondary{margin:0;padding:0;border:0;background:0;color:var(--accent);font-weight:400}
a{color:var(--accent)}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
code,[name=ssh_key]{font-family:ui-monospace,monospace}
.hint,.error,.note{margin:4px 0;font-size:14px;line-height:1.4}
.hint{color:var(--muted)}
.error,.error-summary{color:var(--fail)}
.ok{--c:var(--ok)}.sync{--c:var(--accent)}.off{--c:var(--muted)}.warn{--c:var(--warn)}\
.fail{--c:var(--fail)}
.mark,.note:before{content:"";display:inline-block;flex:none;width:.875em;height:.875em;\
margin-right:12px;border-radius:50%;background:var(--c)}
.sync .mark{background:0;border:.2em solid var(--c)}
.off .mark{height:.25em;border-radius:0}
.warn .mark,.note:before{width:0;height:0;border-radius:0;background:0;\
border:.44em solid transparent;border-top:0;border-bottom:.875em solid var(--warn)}
.fail .mark{border-radius:0;background:var(--fail)}
.ready{display:flex;align-items:baseline;margin:32px 0 4px;font-size:20px}
.ready strong,.flow g{color:var(--c)}
.meta{margin:0;line-height:44px}.meta a{margin-left:12px}
.error-summary a,p>a:only-child,.meta a{display:inline-block;line-height:44px}
dl{margin:16px 0 0}
dl div{padding:8px 0}
.list dt{color:var(--muted);font-size:14px}
dd{margin:0}
.areas div{display:flex;flex-wrap:wrap;align-items:baseline}.areas dd{flex:1 1 9rem}
.areas dt{display:flex;align-items:baseline;width:8.5rem;margin-right:8px}
.areas .hint{margin:0;color:inherit}
summary{margin-top:16px;padding:10px 0;font-weight:600}
table{width:100%;border-collapse:collapse}
th,td{padding:10px 0;border-bottom:1px solid var(--rule);font-weight:400;text-align:left;\
vertical-align:top}
td{padding-left:16px;text-align:right}
label{display:block;margin:20px 0 4px}
input,select{display:block;width:100%;min-height:44px;padding:8px 12px;\
border:1px solid var(--border);border-radius:4px;background:var(--surface);color:var(--fg);\
font:inherit}
fieldset{min-width:0;margin:20px 0 0;padding:0;border:0}legend{padding:0}
[type=checkbox],[type=radio]{position:absolute;width:24px;height:24px;min-height:0;\
margin:10px 0 0;padding:0}
.choice{margin:0;padding:10px 0 10px 36px;line-height:24px}
.choice+.hint{padding-left:36px}
[disabled]+.choice{color:var(--muted)}
[value=dhcp]:checked~.fixed{display:none}
input+p{margin-top:8px}[aria-invalid]{border:2px solid var(--fail)}
.error-summary{margin:24px 0;font-weight:600}
button,a[class]{display:flex;align-items:center;justify-content:center;min-height:44px;\
margin-top:16px;padding:8px 16px;border:1px solid transparent;border-radius:4px;font:inherit;\
font-weight:600;text-decoration:none}
.primary,.danger{width:100%;color:var(--on)}.primary{background:var(--accent)}\
.danger{background:var(--fail)}
.secondary{border-color:var(--border);background:var(--surface);color:var(--fg)}
button:active{transform:scale(.97)}
.visually-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.graph{display:block;width:100%;height:120px}
.zero{stroke:var(--border)}.scale{stroke:var(--rule)}.data{fill:none;stroke:var(--accent)}
.flow{max-width:100%;height:auto}.v{display:none}
@media(max-width:22.4rem){.h{display:none}.v{display:block}}
"""
SHEET = f":root{{{LIGHT}}}@media(prefers-color-scheme:dark){{:root{{{DARK}}}}}" + RULES.replace(
    "\n", ""
)
