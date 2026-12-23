# design/

Persistent design resources for KTools, shared across people and agents. The add-in code lives at the
repository root; everything about *why* and *what next* lives here.

| Path | What it is |
| --- | --- |
| `HANDOFF.md` | Current state, open questions and how to work on the project. Start here. |
| `GUIDE.md` | How each tool works, its limits and the numbers behind it (moved out of the main README). |
| `SETTINGS.md` | Every dialog setting and what it does. Generated: `python3 tools/make_docs.py`. |
| `START-HERE.txt` | Install and first-run test checklist for Fusion. |
| `FUSION-TEST-HANDOFF.md` | Full test plan for an agent that drives Fusion over MCP; it writes reports to `test-reports/`. |
| `review/review.html` | Clickable review page: tools, every dialog (light and dark), icons. Generated: `python3 tools/review_page.py`. |
| `readme/` | Pictures for the main README. Generated: `python3 tools/readme_art.py`. |
| `source-specs/` | Original specs the pulley and belt generators were ported from (Onshape handoffs). |
| `handoffs/parts-usage-handoff.md` | How an agent in Fusion counts the parts in the team's robots for the Parts Library. Done for two robots; repeat each season. |
| `handoffs/` | Otherwise older handoffs, kept for history. |

Add new specs, decisions and handoffs here rather than in chat, so the next session can find them.
