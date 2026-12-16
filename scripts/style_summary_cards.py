"""Restyle the cards made by github-profile-summary-cards so they match the
other cards in the Stats section: the profile's blue accent and a light border.

Run from the repository root after the summary-cards action:
    python3 scripts/style_summary_cards.py
"""

from pathlib import Path

BLUE = "#2f81f7"
CARD_DIR = Path("profile-summary-card-output/react")

for svg in CARD_DIR.glob("*.svg"):
    s = svg.read_text()
    s = s.replace("#61dafb", BLUE).replace("#61DAFB", BLUE)
    # Card background: show a border like github-readme-stats (rx 10, #e4e2e2).
    s = s.replace('rx="5" ry="5"', 'rx="10" ry="10"', 1)
    s = s.replace('stroke="#000000" stroke-width="1" fill="#20232a" stroke-opacity="0"',
                  'stroke="#e4e2e2" stroke-width="1" fill="#20232a" stroke-opacity="1"', 1)
    svg.write_text(s)
    print(f"restyled {svg}")
