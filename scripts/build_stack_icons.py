"""Build the tech-stack icon rows shown in README.md.

Each row is one SVG in assets/stack/. Icons that skillicons.dev has are taken
from it; the others (mostly LLM tools) are drawn from Simple Icons on the same
dark rounded tile, so every icon in a row has the same size and style.

Run from the repository root:  python3 scripts/build_stack_icons.py
"""

import base64
import json
import re
import urllib.request
from pathlib import Path

SKILLICONS = "https://skillicons.dev/icons?i={}"
SIMPLE_ICON = "https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/{}.svg"
SIMPLE_DATA = "https://cdn.jsdelivr.net/npm/simple-icons@latest/data/simple-icons.json"

TILE = 256       # icon size, same as skillicons
GAP = 44         # space between icons, same as skillicons
TILE_BG = "#242938"

# (row file name, [("skill", id) or ("simple", slug)])
ROWS = {
    "languages": [("skill", i) for i in
                  ["py", "cpp", "c", "go", "java", "ts", "rust", "ruby"]],
    "ml-llm": [("skill", "pytorch"), ("simple", "huggingface"), ("skill", "sklearn"),
               ("simple", "numpy"), ("simple", "langgraph"), ("simple", "claude"),
               ("simple", "openai"), ("simple", "googlegemini"), ("simple", "vllm")],
    "backend-data": [("skill", i) for i in
                     ["fastapi", "postgres", "mysql", "redis", "kafka", "graphql", "rails", "react"]],
    "infra-cloud": [("skill", i) for i in
                    ["docker", "kubernetes", "gcp", "aws", "linux", "githubactions", "sentry", "git"]],
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "profile-icon-builder"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode()


def brand_colors() -> dict:
    data = json.loads(fetch(SIMPLE_DATA))
    icons = data["icons"] if isinstance(data, dict) else data
    out = {}
    for icon in icons:
        slug = icon.get("slug") or re.sub(r"[^a-z0-9]", "", icon["title"].lower())
        out[slug] = icon["hex"]
    return out


def readable_on_dark(hex_color: str) -> str:
    """Brand colors that are too dark to see on the tile become white."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    return "#" + hex_color if luminance > 0.25 else "#ffffff"


def simple_tile(slug: str, colors: dict) -> str:
    path = re.search(r'<path d="([^"]+)"', fetch(SIMPLE_ICON.format(slug))).group(1)
    # A slug missing from the data file (e.g. openai) has a black brand color -> white.
    color = readable_on_dark(colors.get(slug, "000000"))
    logo = 150                      # logo size inside the 256 tile
    offset = (TILE - logo) / 2
    scale = logo / 24               # Simple Icons use a 24x24 view box
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{TILE}" height="{TILE}" '
            f'viewBox="0 0 {TILE} {TILE}"><rect width="{TILE}" height="{TILE}" rx="60" '
            f'fill="{TILE_BG}"/><path transform="translate({offset} {offset}) scale({scale})" '
            f'fill="{color}" d="{path}"/></svg>')


def row_svg(tiles: list[str]) -> str:
    width = len(tiles) * TILE + (len(tiles) - 1) * GAP
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{TILE}" '
             f'viewBox="0 0 {width} {TILE}">']
    for i, tile in enumerate(tiles):
        # Each tile is embedded as its own image so ids inside icons cannot clash.
        data = base64.b64encode(tile.encode()).decode()
        parts.append(f'<image x="{i * (TILE + GAP)}" y="0" width="{TILE}" height="{TILE}" '
                     f'href="data:image/svg+xml;base64,{data}"/>')
    parts.append("</svg>")
    return "".join(parts)


def main() -> None:
    colors = brand_colors()
    out_dir = Path("assets/stack")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, icons in ROWS.items():
        tiles = [fetch(SKILLICONS.format(key)) if kind == "skill" else simple_tile(key, colors)
                 for kind, key in icons]
        (out_dir / f"{name}.svg").write_text(row_svg(tiles))
        print(f"{name}: {len(tiles)} icons")


if __name__ == "__main__":
    main()
