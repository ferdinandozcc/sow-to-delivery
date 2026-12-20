"""Draws the README's images: the scorecard, the animated flow and how to adapt it.

  python tools/readme_art.py            # rewrite docs/readme/*.svg
  python tools/readme_art.py --check    # exit 1 if docs/readme/ is out of date (CI)

Every number in an image is computed here from the contract and the programme data (delivery/), the same
figures as the page and the README table, so an image can't say something the data doesn't.
Text is drawn as outlines of Schibsted Grotesk (SIL Open Font Licence, tools/fonts), in a light and a dark version.
Needs fonttools and brotli (tools/requirements-art.txt).
"""
from __future__ import annotations

import sys
from functools import lru_cache
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/readme"
FONT = ROOT / "tools" / "fonts" / "schibsted-grotesk.woff2"
W = 960

LIGHT = {"bg": "#F3F6F5", "card": "#FFFFFF", "line": "#D6DFDC", "ink": "#142326", "muted": "#55676A", "pine": "#173F44",
         "arrow": "#2C6A6F", "tint": "#E3EFED", "mark": "#E6F36B", "on_mark": "#173F44", "chip": "#FFFFFF"}
DARK = {"bg": "#10282C", "card": "#173F44", "line": "#2F5B5F", "ink": "#F3F6F5", "muted": "#A9C4C0", "pine": "#F3F6F5",
        "arrow": "#9FC0BB", "tint": "#1D4A50", "mark": "#E6F36B", "on_mark": "#173F44", "chip": "#173F44"}


@lru_cache
def _font(weight: int):
    font = instantiateVariableFont(TTFont(FONT), {"wght": weight})
    return font, font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm


def width(text: str, size: float, weight: int = 400) -> float:
    _, glyphs, cmap, upm = _font(weight)
    return sum(glyphs[cmap.get(ord(c), ".notdef")].width for c in text) * size / upm


def text(x: float, y: float, s: str, size: float, fill: str, weight: int = 400, anchor: str = "start") -> str:
    """One <path> with the outlines of s. y is the baseline."""
    _, glyphs, cmap, upm = _font(weight)
    k = size / upm
    x -= {"start": 0, "middle": width(s, size, weight) / 2, "end": width(s, size, weight)}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for c in s:
        g = glyphs[cmap.get(ord(c), ".notdef")]
        g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += g.width * k
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def wrap(s: str, size: float, weight: int, max_width: float) -> list[str]:
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and width(trial, size, weight) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def svg(height: int, body: list[str], title: str, c: dict) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" '
            f'aria-label="{escape(title)}"><title>{escape(title)}</title>'
            f'<rect width="{W}" height="{height}" rx="14" fill="{c["bg"]}"/>' + "".join(body) + "</svg>\n")


def scorecard(tiles: list[tuple[str, str, str]], c: dict) -> str:
    pad, gap = 24, 16
    tw = (W - 2 * pad - gap * 3) / 4
    rows = [(big, wrap(label, 15.5, 700, tw - 36), wrap(sub, 12.5, 400, tw - 36)) for big, label, sub in tiles]
    th = 92 + 20 * max(len(la) for _, la, _ in rows) + 16.5 * max(len(su) for _, _, su in rows)
    body = []
    for i, (big, labels, subs) in enumerate(rows):
        x = pad + i * (tw + gap)
        size = next(z for z in (42, 36, 31, 27, 23) if z == 23 or width(big, z, 800) <= tw - 40)
        body += [f'<rect x="{x:.1f}" y="24" width="{tw:.1f}" height="{th:.1f}" rx="12" fill="{c["card"]}" stroke="{c["line"]}"/>',
                 f'<rect x="{x + 20:.1f}" y="44" width="34" height="6" rx="3" fill="{c["mark"]}"/>',
                 text(x + 20, 98, big, size, c["pine"], 800)]
        y = 122.0
        for ln in labels:
            body.append(text(x + 20, y, ln, 15.5, c["ink"], 700))
            y += 20
        for ln in subs:
            body.append(text(x + 20, y, ln, 12.5, c["muted"], 400))
            y += 16.5
    return svg(round(th + 48), body, ". ".join(f"{a} {b}, {s}" for a, b, s in tiles) + ".", c)


def flow(label: str, boxes: list[tuple[str, str]], c: dict) -> str:
    n, pad, gap, top, bh = len(boxes), 24, 30, 66, 112
    bw = (W - 2 * pad - gap * (n - 1)) / n
    lw = width(label, 14.5, 700) + 28
    body = [f'<rect x="{pad}" y="20" width="{lw:.0f}" height="30" rx="15" fill="{c["mark"]}"/>',
            text(pad + 14, 40.5, label, 14.5, c["on_mark"], 700)]
    cycle = 1.5 * n                               # seconds for the highlight to walk the boxes and rest
    for i, (name, sub) in enumerate(boxes):
        x = pad + i * (bw + gap)
        body.append(f'<rect x="{x:.1f}" y="{top}" width="{bw:.1f}" height="{bh}" rx="12" fill="{c["card"]}" stroke="{c["line"]}"/>')
        on, off = i / (n + 1), (i + 1) / (n + 1)
        times = ";".join(f"{t:.3f}" for t in (0, max(on - 0.02, 0), on, off, min(off + 0.02, 1), 1))
        values = "0;0;1;1;0;0" if i else "1;1;1;1;0;0"
        body.append(f'<rect x="{x:.1f}" y="{top}" width="{bw:.1f}" height="{bh}" rx="12" fill="none" stroke="{c["mark"]}" '
                    f'stroke-width="3" opacity="0"><animate attributeName="opacity" dur="{cycle}s" repeatCount="indefinite" '
                    f'keyTimes="{times}" values="{values}"/></rect>')
        names, subs = wrap(name, 17.5, 700, bw - 22), wrap(sub, 13.5, 400, bw - 18)
        y = top + (bh - (len(names) * 21 + 4 + len(subs) * 17)) / 2 + 16
        for ln in names:
            body.append(text(x + bw / 2, y, ln, 17.5, c["ink"], 700, "middle"))
            y += 21
        y += 2
        for ln in subs:
            body.append(text(x + bw / 2, y, ln, 13.5, c["muted"], 400, "middle"))
            y += 17
        if i < n - 1:
            ax, ay = x + bw + 5, top + bh / 2
            body.append(f'<path d="M{ax:.1f} {ay}h{gap - 14}" stroke="{c["arrow"]}" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
                        f'<path d="M{ax + gap - 16:.1f} {ay - 5.5}l7 5.5l-7 5.5" stroke="{c["arrow"]}" stroke-width="2.2" fill="none" '
                        f'stroke-linecap="round" stroke-linejoin="round"/>')
    return svg(top + bh + 26, body, label + ". " + ", ".join(f"{a} ({b})" for a, b in boxes) + ".", c)


def adapt(cards: list[tuple[str, str]], c: dict) -> str:
    pad, gap = 24, 16
    tw = (W - 2 * pad - gap) / 2
    body, y0, th = [], 24, 96
    for i, (name, line) in enumerate(cards):
        x, y = pad + (i % 2) * (tw + gap), y0 + (i // 2) * (th + gap)
        body += [f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{th}" rx="12" fill="{c["card"]}" stroke="{c["line"]}"/>',
                 f'<rect x="{x:.1f}" y="{y + 20}" width="5" height="{th - 40}" rx="2.5" fill="{c["mark"]}"/>',
                 text(x + 24, y + 34, name, 17.5, c["ink"], 700)]
        ty = y + 56
        for ln in wrap(line, 13.5, 400, tw - 48):
            body.append(text(x + 24, ty, ln, 13.5, c["muted"], 400))
            ty += 17.5
    return svg(y0 + 2 * th + gap + 24, body, " ".join(f"{a}. {b}" for a, b in cards), c)


# ---------------------------------------------------------------- this repo
sys.path.insert(0, str(ROOT))


def facts() -> dict:
    from delivery import changes, data, money

    p = data.load()
    t, last = p.thresholds, p.last_week
    reg = changes.register(p, last)
    return {"weeks": last, "sold": money.sold_margin(p)["margin_pct"], "final": money.margin(p, last)["margin_pct"],
            "floor": t["margin_floor_pct"], "new": money.first_week_below(p, money.RE_ESTIMATE, t["margin_floor_pct"]),
            "old": money.first_week_below(p, money.PLAN_HOLDS, t["margin_watch_pct"]), "changes": len(reg),
            "approved": sum(c["status"] == "approved" for c in reg), "max_days": p.authority["programme_manager_max_days"]}


def tiles(f: dict) -> list[tuple[str, str, str]]:
    return [(str(f["weeks"]), "weeks, one fixed-fee programme", "five questions answered every week"),
            (f"{f['sold']:.1f}% to {f['final']:.1f}%", "margin, as sold and as delivered", f"the floor is {f['floor']:.0f}%"),
            (f"Week {f['new']}", "first warning on margin", f"week {f['old']} if you wait for the timesheets"),
            (str(f["changes"]), "changes raised", f"{f['approved']} approved, each by the person allowed to decide")]


FLOW_LABEL = "From the signed contract to the weekly pack"
FLOW = [("The contract", "fee, days sold, milestones and who decides what"), ("The plan", "every task names the clause it delivers"),
        ("The week", "days booked, and days each lead says are left"), ("A change", "priced by the rules and sent to who may decide it"),
        ("Two packs", "the client one carries no cost or margin")]
ADAPT = [("Your contract", "One file with the fee, the days sold, the milestones, the assumptions and the exclusions."),
         ("Your authority limits", "Who may decide what, the margin floor and the tolerances, kept apart from the plan they judge."),
         ("Your programme", "Plan, timesheets, estimates of work left, changes and risks, as plain files anyone can read."),
         ("Your packs", "A client pack built from a list of allowed fields, and an internal one with cost, margin and risk.")]


def build() -> dict[str, str]:
    f = facts()
    files = {}
    for theme, c in (("light", LIGHT), ("dark", DARK)):
        files[f"scorecard-{theme}.svg"] = scorecard(tiles(f), c)
        files[f"flow-{theme}.svg"] = flow(FLOW_LABEL, [(a.format(**f), b.format(**f)) for a, b in FLOW], c)
        files[f"adapt-{theme}.svg"] = adapt(ADAPT, c)
    return files


def alts() -> dict[str, str]:
    """The words of each image, for the README's alt text."""
    f = facts()
    return {"scorecard": ". ".join(f"{a} {b}, {s}" for a, b, s in tiles(f)) + ".",
            "flow": FLOW_LABEL + ". " + ", ".join(f"{a.format(**f)} ({b.format(**f)})" for a, b in FLOW) + ".",
            "adapt": " ".join(f"{a}. {b}" for a, b in ADAPT)}


def main() -> int:
    files = build()
    if "--check" in sys.argv:
        stale = [n for n, s in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != s]
        print(f"{OUT.relative_to(ROOT)}/ is out of date ({', '.join(stale)}): run python tools/readme_art.py" if stale
              else f"{OUT.relative_to(ROOT)}/ is up to date")
        return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, s in files.items():
        (OUT / name).write_text(s, encoding="utf-8")
    print(f"wrote {len(files)} images to {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
