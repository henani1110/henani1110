"""Render the public contribution calendar as the profile's 3D SVG."""
import argparse
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

SOURCE = "https://github.com/users/henani1110/contributions"
COUNT = re.compile(r"^(No|[0-9][0-9,]*)\s+contributions?\b", re.IGNORECASE)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.counts = {}
        self.target = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        ident = a.get("id", "")
        if tag == "td" and ident.startswith("contribution-day-component-") and a.get("data-date"):
            self.days[ident] = date.fromisoformat(a["data-date"])
        elif tag == "tool-tip" and a.get("for", "").startswith("contribution-day-component-"):
            self.target = a["for"]
            self.parts = []

    def handle_data(self, data):
        if self.target:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.target:
            match = COUNT.match("".join(self.parts).strip())
            if match:
                value = match[1]
                self.counts[self.target] = 0 if value.lower() == "no" else int(value.replace(",", ""))
            self.target = None


def parse(html):
    p = Calendar()
    p.feed(html)
    p.close()
    # GitHub aligns the calendar's first week to Sunday, adding up to six days
    # to the inclusive one-year range (including leap years).
    if not 365 <= len(p.days) <= 373 or p.days.keys() != p.counts.keys():
        raise ValueError("Incomplete public calendar; refusing to overwrite the existing SVG")
    result = sorted((day, p.counts[key]) for key, day in p.days.items())
    if any(b[0] - a[0] != timedelta(days=1) for a, b in zip(result, result[1:])):
        raise ValueError("Calendar dates are not consecutive")
    heading = re.search(r"([0-9][0-9,]*)\s+contributions? in the last year", html)
    if heading and int(heading[1].replace(",", "")) != sum(count for _, count in result):
        raise ValueError("Daily counts disagree with the public total")
    return result[-365:]


def point(c, r, z=0):
    return 135 + 16 * c - 9 * r, 166 + 2 * c + 8 * r - z


def polygon(points, fill, attrs=""):
    coordinates = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
    return f'<polygon points="{coordinates}" fill="{fill}"{attrs}/>'


def render(days):
    offset = (days[0][0].weekday() + 1) % 7
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    peak = max(n for _, n in days)
    scale = min(5.25, 120 / max(1, peak))
    end_col = (len(days) - 1 + offset) // 7 + 1
    board = polygon([point(-.5, -.5), point(end_col, -.5), point(end_col, 7.5),
                     point(-.5, 7.5)], "#111f32", ' stroke="#234057" stroke-width="1.2"')
    columns, labels = [], []
    cells = [(i // 7, i % 7, day, n) for i, (day, n) in enumerate(days, offset)]
    for c, r, day, n in sorted(cells, key=lambda cell: (2 * cell[0] + 8 * cell[1], cell[0])):
        l, k, s = c + .1, r + .1, .76
        corners = [(l, k), (l + s, k), (l + s, k + s), (l, k + s)]
        base = [point(*p) for p in corners]
        if n:
            a, b, cc, dd = [point(*p, 3 + scale * n) for p in corners]
            top, front, side = (("#2d96ab", "#19798d", "#245f88") if n < 2 else
                                ("#4dc9d4", "#2595a8", "#237f96") if n < 4 else
                                ("#a4fbf2", "#39b8ba", "#2f8bab"))
            shape = (polygon([base[1], base[2], cc, b], side)
                     + polygon([base[2], base[3], dd, cc], front)
                     + polygon([a, b, cc, dd], top,
                               ' stroke="#91f4ec" stroke-opacity=".28" stroke-width=".55"'))
        else:
            shape = polygon(base, "#1c3147", ' stroke="#28445b" stroke-width=".4"')
        columns.append(f"<g><title>{day.isoformat()}: {n} contributions</title>{shape}</g>")

    for c, _, day, _ in cells:
        if day.day == 1:
            x, y = point(c, 7.7)
            labels.append(f'<text x="{x}" y="{y+12:.1f}" fill="#8aa6be" font-size="11" '
                          f'text-anchor="middle">{MONTHS[day.month-1]}</text>')
    for r, name in [(1, "MON"), (3, "WED"), (5, "FRI")]:
        x, y = point(-.6, r + .4)
        labels.append(f'<text x="{x-8:.1f}" y="{y+2:.1f}" fill="#829db5" font-size="9" '
                      f'letter-spacing="1" text-anchor="end">{name}</text>')
    start, end = days[0][0], days[-1][0]
    period = f"{MONTHS[start.month-1].upper()} {start.year} – {MONTHS[end.month-1].upper()} {end.year}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="400" viewBox="0 0 1080 400" role="img" aria-label="3D contribution graph for henani1110: {total} contributions across {active} active days">
<defs><linearGradient id="bg" x2="1" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#0e1a2c"/><stop offset="1" stop-color="#07121f"/></linearGradient></defs>
<rect width="1079" height="399" x=".5" y=".5" rx="18" fill="url(#bg)" stroke="#294157"/>
<g font-family="DejaVu Sans, sans-serif"><text x="35" y="47" font-size="25" font-weight="700" fill="#edf8ff">GitHub activity</text><text x="37" y="73" font-size="11" letter-spacing="1.5" fill="#85a9c0">@HENANI1110  ·  {period}</text>
<rect x="830" y="25" width="216" height="57" rx="11" fill="#10293a" stroke="#204559"/>
<text x="1029" y="50" font-weight="700" font-size="18" fill="#a2f8ec" text-anchor="end">{total:,} contributions</text><text x="1029" y="68" font-size="10" fill="#9ab4c7" text-anchor="end">{active} active days</text>
{board}{''.join(columns)}{''.join(labels)}
<line x1="36" x2="1045" y1="362" y2="362" stroke="#203548"/>
<text x="37" y="381" font-size="11" fill="#89a7be">One column per day · Taller columns mean more contributions</text>
<text x="1044" y="381" font-size="10" fill="#89a7be" text-anchor="end">PUBLIC PROFILE SNAPSHOT</text></g></svg>
"""


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--html", type=Path, help="Use a saved public calendar for offline verification")
    args.add_argument("--output", type=Path, default=Path("contributions-3d.svg"))
    opts = args.parse_args()
    if opts.html:
        html = opts.html.read_text(encoding="utf-8")
    else:
        req = Request(SOURCE, headers={"User-Agent": "GitHub-profile-calendar", "Accept-Language": "en-US"})
        with urlopen(req, timeout=30) as response:
            payload = response.read(2_000_001)
        if len(payload) > 2_000_000:
            raise ValueError("Unexpectedly large calendar")
        html = payload.decode("utf-8")
    days = parse(html)
    if not opts.html and abs(days[-1][0] - datetime.now(timezone.utc).date()) > timedelta(days=1):
        raise ValueError("Public calendar date is stale")
    svg = render(days).encode("utf-8")
    if not opts.output.exists() or opts.output.read_bytes() != svg:
        temporary = opts.output.with_name(opts.output.name + ".tmp")
        temporary.write_bytes(svg)
        temporary.replace(opts.output)
    print(f"Public calendar: {days[0][0]} through {days[-1][0]}, {sum(n for _, n in days)} contributions")


if __name__ == "__main__":
    main()
