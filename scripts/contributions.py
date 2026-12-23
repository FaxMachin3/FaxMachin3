"""Render a GitHub contribution calendar as a lightweight, animated SVG."""

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
CALENDAR_REFERENCE = re.compile(r'(\b(?:src|srcset)=")assets/(contributions(?:-mobile)?(?:-[0-9a-f]{16})?\.svg)(")')
VERSIONED_FILENAME = re.compile(r"contributions(?:-mobile)?-[0-9a-f]{16}\.svg")
LEVELS = {
    "NONE": "#2a3428",
    "FIRST_QUARTILE": "#455b3b",
    "SECOND_QUARTILE": "#628052",
    "THIRD_QUARTILE": "#87b170",
    "FOURTH_QUARTILE": "#a9da91",
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# SVGs inherit the color scheme from the embedding GitHub page. Keep the dark
# attributes as a fallback and change only paint values in light mode.
CALENDAR_STYLES = """<style>
@media (prefers-color-scheme: light) {
  [fill="#171916"] { fill: #f8f7f2; }
  [stroke="#6f7469"] { stroke: #b2b9a9; }
  [stroke="#3e453b"] { stroke: #d1d7c9; }
  [fill="#a8ad9b"] { fill: #4e5d4a; }
  [fill="#d0eac2"] { fill: #2f6133; }
  [fill="#2a3428"] { fill: #e5e9df; }
  [fill="#455b3b"] { fill: #b8d2aa; }
  [fill="#628052"] { fill: #83b36f; }
  [fill="#87b170"] { fill: #538f45; }
  [fill="#a9da91"] { fill: #2d6732; }
}
@media (prefers-reduced-motion: reduce) { .motion { display: none; } }
</style>"""

QUERY = """
query Calendar($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date weekday contributionCount contributionLevel }
        }
      }
    }
  }
}
"""


def fetch_calendar(login, token):
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "FaxMachin3-profile-calendar",
        },
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL returned errors: {result['errors']}")
    return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def render(calendar):
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]
    width, height = 920, 212
    left, top, step, size = 64, 63, 15.1, 11
    graph_width = step * (len(weeks) - 1) + size
    first_date = weeks[0]["contributionDays"][0]["date"]
    last_date = weeks[-1]["contributionDays"][-1]["date"]
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">',
        f'<title id="title">{total:,} GitHub contributions from {first_date} through {last_date}</title>',
        CALENDAR_STYLES,
        '<rect x="1" y="1" width="918" height="210" rx="7" fill="#171916" stroke="#6f7469"/>',
        '<path d="M24 38H896M24 183H896" stroke="#3e453b"/>',
        '<g font-family="\'Cascadia Mono\', Consolas, \'Liberation Mono\', monospace" font-size="11" fill="#a8ad9b">',
        '<text x="24" y="25">CONTRIBUTION HISTORY</text>',
        f'<text x="896" y="25" text-anchor="end" fill="#d0eac2">{total:,} CONTRIBUTIONS</text>',
    ]
    months = set()
    last_month_x = -100
    for column, week in enumerate(weeks):
        x = left + step * column
        for day in week["contributionDays"]:
            date = day["date"]
            month = date[:7]
            if month not in months and x - last_month_x >= 41:
                months.add(month)
                label = MONTHS[int(date[5:7]) - 1]
                svg.append(f'<text x="{x:.1f}" y="54">{label}</text>')
                last_month_x = x
            y = top + step * day["weekday"]
            color = LEVELS[day["contributionLevel"]]
            count = day["contributionCount"]
            svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="2" fill="{color}"><title>{escape(date)}: {count} contributions</title></rect>')
    for weekday, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = top + step * weekday + 9
        svg.append(f'<text x="24" y="{y:.1f}">{label}</text>')

    # Keep the calendar legible throughout the scan. Motion is decorative.
    svg.append(f'<rect class="motion" x="{left}" y="60" width="{size}" height="109" rx="3" fill="#d0eac2" opacity=".12"><animate attributeName="x" values="{left};{left + graph_width - size:.1f}" dur="12s" repeatCount="indefinite"/></rect>')
    svg.append(f'<text x="24" y="201">{first_date} to {last_date}</text>')
    svg.append('<text x="732" y="201">LESS</text>')
    for index, color in enumerate(LEVELS.values()):
        svg.append(f'<rect x="772" y="192" transform="translate({index * 16})" width="11" height="11" rx="2" fill="{color}"/>')
    svg.append('<text x="896" y="201" text-anchor="end">MORE</text></g></svg>')
    return "\n".join(svg) + "\n"


def render_mobile(calendar):
    """Stack the full contribution year into two rows for narrow screens."""
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]
    first_date = weeks[0]["contributionDays"][0]["date"]
    last_date = weeks[-1]["contributionDays"][-1]["date"]
    left, step, size = 27, 10.3, 8.5
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="260" viewBox="0 0 320 260" role="img" aria-labelledby="title">',
        f'<title id="title">{total:,} GitHub contributions from {first_date} through {last_date}</title>',
        CALENDAR_STYLES,
        '<rect x="1" y="1" width="318" height="258" rx="6" fill="#171916" stroke="#6f7469"/>',
        '<path d="M12 28H308M12 231H308" stroke="#3e453b"/>',
        '<g font-family="\'Cascadia Mono\', Consolas, \'Liberation Mono\', monospace" font-size="9" fill="#a8ad9b">',
        '<text x="12" y="18">CONTRIBUTION HISTORY</text>',
        f'<text x="308" y="18" text-anchor="end" fill="#d0eac2">{total:,} CONTRIBUTIONS</text>',
    ]

    # There are at most 54 calendar weeks, including partial weeks at the ends.
    midpoint = (len(weeks) + 1) // 2
    for row, block in enumerate((weeks[:midpoint], weeks[midpoint:])):
        if not block:
            continue
        top = 58 + row * 100
        start = block[0]["contributionDays"][0]["date"]
        end = block[-1]["contributionDays"][-1]["date"]
        svg.append(f'<text x="12" y="{top - 21}">{start} to {end}</text>')
        months = set()
        last_month_x = -100
        for column, week in enumerate(block):
            x = left + column * step
            for day in week["contributionDays"]:
                date = day["date"]
                month = date[:7]
                if month not in months and x - last_month_x >= 30:
                    months.add(month)
                    label = MONTHS[int(date[5:7]) - 1]
                    svg.append(f'<text x="{x:.1f}" y="{top - 5}">{label}</text>')
                    last_month_x = x
                y = top + day["weekday"] * step
                color = LEVELS[day["contributionLevel"]]
                count = day["contributionCount"]
                svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="1.5" fill="{color}"><title>{escape(date)}: {count} contributions</title></rect>')
        for weekday, label in ((1, "M"), (3, "W"), (5, "F")):
            y = top + weekday * step + 7
            svg.append(f'<text x="13" y="{y:.1f}">{label}</text>')
        end_x = left + step * (len(block) - 1)
        svg.append(f'<rect class="motion" x="{left}" y="{top - 2}" width="{size}" height="74" rx="2" fill="#d0eac2" opacity=".12"><animate attributeName="x" values="{left};{end_x:.1f}" dur="12s" repeatCount="indefinite"/></rect>')

    svg.append('<text x="12" y="248">LESS</text>')
    for index, color in enumerate(LEVELS.values()):
        svg.append(f'<rect x="{45 + index * 12}" y="240" width="8" height="8" rx="1.5" fill="{color}"/>')
    svg.append('<text x="109" y="248">MORE</text>')
    svg.append('<text x="308" y="248" text-anchor="end">COMPLETE YEAR</text></g></svg>')
    return "\n".join(svg) + "\n"


def publish_calendar(desktop_svg, mobile_svg, root=ROOT):
    """Give the changed calendar pair new URLs and update its README references."""
    assets = root / "assets"
    readme_path = root / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    matches = list(CALENDAR_REFERENCE.finditer(readme))
    if not matches:
        raise ValueError("Expected a contribution calendar image in README.md")

    previous_filenames = {match.group(2) for match in matches}
    desktop_content = desktop_svg.encode("utf-8")
    mobile_content = mobile_svg.encode("utf-8")
    digest = hashlib.sha256(desktop_content + b"\0" + mobile_content).hexdigest()[:16]
    desktop_filename = f"contributions-{digest}.svg"
    mobile_filename = f"contributions-mobile-{digest}.svg"

    def replace_reference(match):
        filename = mobile_filename if match.group(2).startswith("contributions-mobile") else desktop_filename
        return f'{match.group(1)}assets/{filename}{match.group(3)}'

    updated_readme = CALENDAR_REFERENCE.sub(replace_reference, readme)

    # Keep the original URLs current for existing direct links, too.
    (assets / "contributions.svg").write_bytes(desktop_content)
    (assets / "contributions-mobile.svg").write_bytes(mobile_content)
    (assets / desktop_filename).write_bytes(desktop_content)
    (assets / mobile_filename).write_bytes(mobile_content)
    if updated_readme != readme:
        readme_path.write_text(updated_readme, encoding="utf-8")

        # Retain the previously referenced image while cached README pages expire.
        retained = previous_filenames | {desktop_filename, mobile_filename}
        for path in assets.glob("contributions-*.svg"):
            if VERSIONED_FILENAME.fullmatch(path.name) and path.name not in retained:
                path.unlink()

    print(f"Desktop calendar: assets/{desktop_filename}")
    print(f"Mobile calendar: assets/{mobile_filename}")


if __name__ == "__main__":
    calendar = fetch_calendar(os.environ.get("PROFILE_LOGIN", "FaxMachin3"), os.environ["GITHUB_TOKEN"])
    publish_calendar(render(calendar), render_mobile(calendar))
