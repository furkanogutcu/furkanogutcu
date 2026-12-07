"""Render the profile README graphics into assets/ as dark + light SVGs.

card   one card: name, role, about, then the last 12 months of contributions and their key numbers
link-* labelled buttons for the site, CV, LinkedIn and email

Usage: python3 scripts/profile.py <github-user> <assets-dir>
       python3 scripts/profile.py --test
"""
import base64
import datetime as dt
import html
import re
import sys
import textwrap
import urllib.request

THEMES = {
    "dark": dict(bg="#0f0f0e", fg="#f2efe6", muted="#8a867b", line="#2a2925", empty="#232220", accent="#e0b252"),
    "light": dict(bg="#f7f5ee", fg="#141413", muted="#6b6860", line="#e2ddd0", empty="#e4dfd2", accent="#a8741a"),
}
ABOUT = ("4+ years building backend systems with Node.js and TypeScript: microservices, event-driven systems and "
         "high-traffic APIs. I own the work from system design to production, and I care about software that is "
         "reliable, testable and maintainable.")
FONTS = {"G8": ("grotesk-800", 800), "G5": ("grotesk-500", 500), "M": ("mono-400", 400)}
UA = {"User-Agent": "profile-readme-cards"}
MOTION_OFF = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
FONT_DATA = {}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()


def svg(w, h, t, body, fonts, label, css="", r=24):
    faces = "".join(
        f"@font-face{{font-family:{k};font-weight:{wt};src:url(data:font/woff2;base64,{FONT_DATA[f]}) format('woff2')}}"
        for k, (f, wt) in FONTS.items() if k in fonts)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(label)}">'
            f"<style>{faces}.G8{{font-family:G8,'Helvetica Neue',Arial,sans-serif;font-weight:800}}"
            f".G5{{font-family:G5,'Helvetica Neue',Arial,sans-serif;font-weight:500}}"
            f".M{{font-family:M,ui-monospace,SFMono-Regular,Menlo,monospace}}{css}{MOTION_OFF}</style>"
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r}" fill="{t["bg"]}" stroke="{t["line"]}"/>{body}</svg>')


def text(x, y, s, cls, size, fill, extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" fill="{fill}" {extra}>{html.escape(s)}</text>'


def path_label(x, y, name, t, size=16):
    return text(x, y, "~/", "M", size, t["accent"]).replace("</text>", f'<tspan fill="{t["fg"]}">{name}</tspan></text>')


# ---------- data ----------

def fetch_calendar(user):
    # shortcut: scrapes the public calendar HTML (no token needed); switch to GraphQL contributionsCollection if GitHub changes the markup.
    page = get(f"https://github.com/users/{user}/contributions").decode()
    cells = {m["id"]: (m["date"], int(m["level"])) for m in re.finditer(
        r'<td[^>]*data-date="(?P<date>[\d-]+)"[^>]*id="(?P<id>contribution-day-component-[\d-]+)"[^>]*data-level="(?P<level>\d)"', page)}
    counts = {m[1]: (0 if m[2].startswith("No") else int(m[2].split()[0].replace(",", ""))) for m in re.finditer(
        r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)', page)}
    days = sorted((dt.date.fromisoformat(d), counts.get(i, 0), lvl) for i, (d, lvl) in cells.items())
    if len(days) < 300:
        raise SystemExit(f"calendar parse failed: {len(days)} days found")
    return days


def streaks(counts):
    """counts: daily totals oldest→newest, last item is today. Returns (current, longest)."""
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    tail = counts[:-1] if counts and not counts[-1] else counts  # an empty today doesn't break the streak yet
    for c in reversed(tail):
        if not c:
            break
        current += 1
    return current, longest


# ---------- card: who, then the contribution calendar as the picture ----------

def card(days, t):
    W, H, X0 = 1200, 790, 48
    counts = [c for _, c, _ in days]
    current, longest = streaks(counts)
    per_weekday = [0] * 7
    for d, c, _ in days:
        per_weekday[d.weekday()] += c
    busiest = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][per_weekday.index(max(per_weekday))]
    stats = [(f"{sum(counts):,}", "contributions"), (f"{current}", "day streak"), (f"{longest}", "longest streak"), (busiest[:3], "busiest day")]

    css = ("@keyframes in{from{opacity:0;transform:translateY(6px)}}.c{animation:in .6s ease-out both}"
           "@keyframes ping{0%{r:7px;opacity:.7}100%{r:22px;opacity:0}}.ping{opacity:0;animation:ping 2.4s ease-out DELAYms infinite}")
    b = [path_label(X0, 64, "furkan-ogutcu", t, 18),
         text(W - X0, 64, "Samsun, Türkiye", "M", 15, t["muted"], 'text-anchor="end"'),
         text(X0 - 4, 166, "Furkan Öğütcü", "G8", 92, t["fg"], 'letter-spacing="-3"'),
         text(X0, 210, "Backend Developer · Computer Engineer", "M", 21, t["accent"])]
    b += [text(X0, 266 + i * 32, line, "G5", 21, t["fg"]) for i, line in enumerate(textwrap.wrap(ABOUT, 106))]
    b.append(f'<line x1="{X0}" y1="384" x2="{W - X0}" y2="384" stroke="{t["line"]}"/>')
    b.append(path_label(X0, 426, "activity", t))
    b.append(text(W - X0, 426, "last 12 months on GitHub", "M", 15, t["muted"], 'text-anchor="end"'))

    STEP = (W - 2 * X0 - 12) / 53
    Y0, rmax = 464, STEP * .32
    offset = (days[0][0].weekday() + 1) % 7  # GitHub columns start on Sunday
    last_month = None
    for n, (d, c, lvl) in enumerate(days):
        col, row = divmod(n + offset, 7)
        cx, cy = X0 + 6 + col * STEP, Y0 + row * STEP
        if d.day <= 7 and row == 0 and d.month != last_month and col < 52:
            last_month = d.month
            b.append(text(f"{cx - 4:.1f}", f"{Y0 + 7 * STEP + 8:.1f}", d.strftime("%b").lower(), "M", 13, t["muted"]))
        fill, op, r = (t["empty"], 1, rmax * .55) if lvl == 0 else (t["accent"], (0, .35, .6, .82, 1)[lvl], rmax * (.7 + lvl * .1))
        b.append(f'<circle class="c" style="animation-delay:{col * 20}ms" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" fill-opacity="{op}"><title>{c} on {d.isoformat()}</title></circle>')
        if n == len(days) - 1:
            b.append(f'<circle class="ping" cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="none" stroke="{t["accent"]}" stroke-width="2"/>')

    top = Y0 + 7 * STEP + 34
    b.append(f'<line x1="{X0}" y1="{top:.0f}" x2="{W - X0}" y2="{top:.0f}" stroke="{t["line"]}"/>')
    col_w = (W - 2 * X0) / 4
    for i, (value, label) in enumerate(stats):
        x, mid = X0 + i * col_w, X0 + (i + .5) * col_w
        if i:
            b.append(f'<line x1="{x:.0f}" y1="{top + 22:.0f}" x2="{x:.0f}" y2="{H - 30}" stroke="{t["line"]}"/>')
        b.append(text(f"{mid:.0f}", f"{top + 66:.0f}", value, "G8", 42, t["accent"] if i == 1 else t["fg"], 'letter-spacing="-1" text-anchor="middle"'))
        b.append(text(f"{mid:.0f}", f"{top + 92:.0f}", label, "M", 14, t["muted"], 'text-anchor="middle"'))
    label = (f"Furkan Öğütcü, Backend Developer and Computer Engineer. {ABOUT} Last 12 months on GitHub: {stats[0][0]} contributions, "
             f"{current} day streak, longest streak {longest}, busiest day {busiest}.")
    return svg(W, H, t, "".join(b), {"G8", "G5", "M"}, label, css.replace("DELAY", str(53 * 20 + 600)))  # ring starts once every dot is in


# ---------- link buttons ----------

ICONS = {
    "site": lambda c: f'<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.8"/><ellipse cx="12" cy="12" rx="4" ry="9" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M3 12h18" stroke="{c}" stroke-width="1.8"/>',
    "cv": lambda c: f'<path d="M6 3h8l4 4v14H6z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/><path d="M9 12h6M9 16h6" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "linkedin": lambda c: f'<rect x="3" y="3" width="18" height="18" rx="4" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M8 10.5v6M8 7.5v.01M11.5 16.5v-6M11.5 13c0-1.6 1-2.5 2.3-2.5S16 11.4 16 13v3.5" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "email": lambda c: f'<rect x="3" y="5" width="18" height="14" rx="3" fill="none" stroke="{c}" stroke-width="1.8"/><path d="m4 7 8 6 8-6" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
}
LINKS = [("site", "furkanogutcu.com", 268), ("cv", "CV", 128), ("linkedin", "LinkedIn", 184), ("email", "Email", 150)]


def button(t, icon, label, w):
    body = (f'<g transform="translate(20 14)">{ICONS[icon](t["accent"])}</g>'
            + text(54, 33, label, "G5", 18, t["fg"]) + text(w - 20, 33, "↗", "G5", 16, t["muted"], 'text-anchor="end"'))
    return svg(w, 52, t, body, {"G5"}, label, r=14)


def test():
    assert streaks([1, 1, 0, 1, 1, 1]) == (3, 3)
    assert streaks([1, 1, 1, 0]) == (3, 3), "empty today keeps yesterday's streak"
    assert streaks([1, 0, 0]) == (0, 1)
    assert streaks([0, 1, 1, 1, 1, 0, 1]) == (1, 4)
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
        sys.exit()
    user, out = sys.argv[1], sys.argv[2]
    FONT_DATA.update({f: base64.b64encode(open(f"{out}/fonts/{f}.woff2", "rb").read()).decode() for f, _ in FONTS.values()})
    days = fetch_calendar(user)
    for name, t in THEMES.items():
        files = {"card": card(days, t)}
        files.update({f"link-{icon}": button(t, icon, label, w) for icon, label, w in LINKS})
        for fn, content in files.items():
            with open(f"{out}/{fn}-{name}.svg", "w") as f:
                f.write(content)
    print(f"{len(days)} days, {sum(c for _, c, _ in days)} contributions")
