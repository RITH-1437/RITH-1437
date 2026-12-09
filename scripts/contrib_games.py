#!/usr/bin/env python3
"""Turn a GitHub contribution calendar into animated SVG games.

Generates, for light and dark themes:
  - sudoku: the last 81 days fill a 9x9 grid; days you contributed are the
    given clues, and the remaining cells are solved one by one.
  - life:   the whole year seeds Conway's Game of Life on the 7-row grid.

Standard library only. Usage:
  GITHUB_TOKEN=... python contrib_games.py --user NAME --out dist
  python contrib_games.py --calendar calendar.json --out dist   (offline)
"""

import argparse
import hashlib
import json
import os
import random
import urllib.request

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

THEMES = {
    "light": {"empty": "#ebedf0", "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
              "text": "#1f2328", "muted": "#59636e", "accent": "#0969da", "line": "#1f2328"},
    "dark": {"empty": "#161b22", "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
             "text": "#e6edf3", "muted": "#9198a1", "accent": "#58a6ff", "line": "#e6edf3"},
}

FONT = "font-family=\"'JetBrains Mono','Segoe UI',Ubuntu,monospace\""


# ─────────────────────────────── data ────────────────────────────────

def fetch_calendar(user, token):
    query = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "contrib-games"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [[{"date": d["date"], "count": d["contributionCount"],
              "level": LEVELS.get(d["contributionLevel"], 0)} for d in w["contributionDays"]]
            for w in weeks]


def text_on(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#0d1117" if (0.299 * r + 0.587 * g + 0.114 * b) > 140 else "#ffffff"


# ─────────────────────────────── sudoku ──────────────────────────────

def solved_grid(rng):
    """A valid, seeded 9x9 sudoku solution (shuffled canonical pattern)."""
    def shuffled_groups():
        out = []
        for band in rng.sample(range(3), 3):
            out += [band * 3 + i for i in rng.sample(range(3), 3)]
        return out

    rows, cols = shuffled_groups(), shuffled_groups()
    digits = rng.sample(range(1, 10), 9)
    return [[digits[(3 * (r % 3) + r // 3 + c) % 9] for c in cols] for r in rows]


def check_sudoku(grid):
    for i in range(9):
        assert sorted(grid[i]) == list(range(1, 10)), "bad row"
        assert sorted(r[i] for r in grid) == list(range(1, 10)), "bad column"
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            box = [grid[r][c] for r in range(br, br + 3) for c in range(bc, bc + 3)]
            assert sorted(box) == list(range(1, 10)), "bad box"


def render_sudoku(days, theme):
    t = THEMES[theme]
    last = days[-81:]
    seed = hashlib.sha256(json.dumps([d["count"] for d in last]).encode()).hexdigest()
    rng = random.Random(seed)
    grid = solved_grid(rng)
    check_sudoku(grid)

    cell, pad, top = 40, 20, 56
    size = cell * 9
    width, height = size + pad * 2, size + top + 56
    givens = [i for i, d in enumerate(last) if d["level"] > 0]
    blanks = [i for i in range(81) if last[i]["level"] == 0]
    rng.shuffle(blanks)

    step, hold = 0.45, 4.0
    total = max(len(blanks), 1) * step + hold
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" role="img" aria-label="Sudoku from contributions">',
           f'<text x="{width / 2}" y="26" text-anchor="middle" {FONT} font-size="16" font-weight="700" '
           f'fill="{t["text"]}">CONTRIBUTION SUDOKU</text>',
           f'<text x="{width / 2}" y="44" text-anchor="middle" {FONT} font-size="11" fill="{t["muted"]}">'
           f'{len(givens)} coding days of the last 81 are the clues · {last[0]["date"]} → {last[-1]["date"]}</text>']

    for i, day in enumerate(last):
        r, c = divmod(i, 9)
        x, y = pad + c * cell, top + r * cell
        fill = t["levels"][day["level"]] if day["level"] else t["empty"]
        out.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cell - 2}" height="{cell - 2}" rx="4" fill="{fill}">'
                   f'<title>{day["date"]}: {day["count"]} contributions</title></rect>')
        cx, cy = x + cell / 2, y + cell / 2 + 6
        if day["level"]:
            out.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" {FONT} font-size="18" font-weight="700" '
                       f'fill="{text_on(fill)}">{grid[r][c]}</text>')

    for n, i in enumerate(blanks):
        r, c = divmod(i, 9)
        x, y = pad + c * cell, top + r * cell
        k = (n * step) / total
        k2 = min(k + 0.002, 0.999)
        k3 = min(k + step * 1.6 / total, 0.9995)
        out.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cell - 2}" height="{cell - 2}" rx="4" '
                   f'fill="{t["accent"]}" opacity="0"><animate attributeName="opacity" '
                   f'values="0;0;0.55;0;0" keyTimes="0;{k:.4f};{k2:.4f};{k3:.4f};1" dur="{total:.2f}s" '
                   f'repeatCount="indefinite"/></rect>')
        out.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 6}" text-anchor="middle" {FONT} font-size="18" '
                   f'font-weight="700" fill="{t["accent"]}" opacity="0">{grid[r][c]}'
                   f'<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;{k:.4f};{k2:.4f};1" '
                   f'dur="{total:.2f}s" repeatCount="indefinite"/></text>')

    for i in range(10):
        w = 2.5 if i % 3 == 0 else 0.6
        o = 0.9 if i % 3 == 0 else 0.25
        p = pad + i * cell
        out.append(f'<line x1="{p}" y1="{top}" x2="{p}" y2="{top + size}" stroke="{t["line"]}" '
                   f'stroke-width="{w}" stroke-opacity="{o}"/>')
        p = top + i * cell
        out.append(f'<line x1="{pad}" y1="{p}" x2="{pad + size}" y2="{p}" stroke="{t["line"]}" '
                   f'stroke-width="{w}" stroke-opacity="{o}"/>')

    done = (len(blanks) * step) / total
    out.append(f'<text x="{width / 2}" y="{top + size + 34}" text-anchor="middle" {FONT} font-size="14" '
               f'font-weight="700" fill="{t["levels"][3] if theme == "light" else t["levels"][4]}" opacity="0">'
               f'✓ SOLVED<animate attributeName="opacity" values="0;0;1;1" '
               f'keyTimes="0;{min(done, 0.998):.4f};{min(done + 0.001, 0.999):.4f};1" dur="{total:.2f}s" '
               f'repeatCount="indefinite"/></text>')
    out.append("</svg>")
    return "\n".join(out)


# ──────────────────────────── game of life ───────────────────────────

def life_step(alive, rows, cols):
    nxt = set()
    counts = {}
    for (r, c) in alive:
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr or dc:
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < rows and 0 <= cc < cols:
                        counts[(rr, cc)] = counts.get((rr, cc), 0) + 1
    for cell, n in counts.items():
        if n == 3 or (n == 2 and cell in alive):
            nxt.add(cell)
    return frozenset(nxt)


def render_life(weeks, theme, generations=48, frame=0.35):
    t = THEMES[theme]
    rows, cols = 7, len(weeks)
    # Days within a week are ordered Sunday..Saturday; the first week may be partial.
    level = {}
    for c, week in enumerate(weeks):
        offset = 7 - len(week) if c == 0 else 0
        for i, day in enumerate(week):
            level[(i + offset, c)] = day["level"]

    states = [frozenset(k for k, v in level.items() if v > 0)]
    seen = {states[0]: 0}
    for _ in range(generations):
        nxt = life_step(states[-1], rows, cols)
        if nxt in seen:  # reached a cycle or still life: stop early
            states.append(nxt)
            break
        seen[nxt] = len(states)
        states.append(nxt)

    cell, gap, pad, top = 11, 3, 16, 40
    width = pad * 2 + cols * (cell + gap) - gap
    height = top + rows * (cell + gap) - gap + 30
    total = len(states) * frame + 2.0
    born = t["levels"][2]

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" role="img" aria-label="Game of Life from contributions">',
           f'<text x="{pad}" y="24" {FONT} font-size="14" font-weight="700" fill="{t["text"]}">'
           f'CONTRIBUTION GAME OF LIFE</text>',
           f'<text x="{width - pad}" y="24" text-anchor="end" {FONT} font-size="11" fill="{t["muted"]}">'
           f'{len(states[0])} live days seed {len(states) - 1} generations</text>']

    for r in range(rows):
        for c in range(cols):
            if (r, c) not in level:
                continue
            x, y = pad + c * (cell + gap), top + r * (cell + gap)
            seed_color = t["levels"][level[(r, c)]] if level[(r, c)] else born
            colors = [seed_color if (r, c) in s and g == 0 else (born if (r, c) in s else t["empty"])
                      for g, s in enumerate(states)]
            colors.append(colors[-1])  # hold the last generation before looping
            if len(set(colors)) == 1:
                out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{colors[0]}"/>')
                continue
            times = [g * frame / total for g in range(len(states))] + [(len(states) * frame) / total]
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{colors[0]}">'
                       f'<animate attributeName="fill" calcMode="discrete" values="{";".join(colors)}" '
                       f'keyTimes="{";".join(f"{k:.4f}" for k in times)}" dur="{total:.2f}s" '
                       f'repeatCount="indefinite"/></rect>')

    out.append(f'<text x="{pad}" y="{height - 8}" {FONT} font-size="10" fill="{t["muted"]}">'
               f'Conway rules: a live day survives with 2–3 neighbours; an empty day is born with 3.</text>')
    out.append("</svg>")
    return "\n".join(out)


# ─────────────────────────────── main ────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--user", help="GitHub login (uses GITHUB_TOKEN)")
    ap.add_argument("--calendar", help="offline: JSON file of weeks (as fetch_calendar returns)")
    ap.add_argument("--out", default="dist")
    args = ap.parse_args()

    if args.calendar:
        with open(args.calendar, encoding="utf-8") as f:
            weeks = json.load(f)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not (args.user and token):
            raise SystemExit("need --user and GITHUB_TOKEN, or --calendar")
        weeks = fetch_calendar(args.user, token)

    days = [d for w in weeks for d in w]
    os.makedirs(args.out, exist_ok=True)
    for theme, suffix in (("light", ""), ("dark", "-dark")):
        for name, svg in (("sudoku", render_sudoku(days, theme)), ("life", render_life(weeks, theme))):
            path = os.path.join(args.out, f"{name}-contribution-graph{suffix}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            print(f"wrote {path} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
