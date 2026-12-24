---
name: xlsx
description: "Use when a spreadsheet file is the main input or output: open, read, edit, fix or create .xlsx, .xlsm, .csv or .tsv files, including formulas, formatting, charts, format conversion, and cleaning messy tabular data into a proper sheet. Trigger even on a casual mention, such as \"the xlsx in my downloads\". Not when the deliverable is a Word document, HTML report, standalone script, database pipeline or Google Sheets API integration."
---

# xlsx (pointer skill)

Pointer skill — the implementation is **not** stored here. The `name` above is the stable local contract; the body lives upstream and is fetched/installed from source so consumers always get the latest version.

- **Canonical source:** https://github.com/anthropics/skills/blob/main/skills/xlsx/SKILL.md
- **Raw SKILL.md:** https://raw.githubusercontent.com/anthropics/skills/main/skills/xlsx/SKILL.md
- **What it does:** Create, modify, and analyze Excel/CSV spreadsheets with formulas, professional formatting, charts, and error validation.
- **License:** see the anthropics/skills repo LICENSE.

## Installing this skill

- **Claude Code (recommended):** `/plugin marketplace add anthropics/skills`, then `/plugin install document-skills@anthropic-agent-skills` — this skill ships in the **document-skills** plugin.
- **Claude.ai (paid plans):** already available, no install.
- **Claude API:** upload/enable via the Skills API.
- **Cursor / GitHub Copilot:** copy `skills/xlsx/` from anthropics/skills into your skills dir (`.cursor/skills/`, `.github/skills/`, or the shared `.claude/skills/`).

Do not copy the upstream body into this file; that would freeze the version and defeat the pointer.
