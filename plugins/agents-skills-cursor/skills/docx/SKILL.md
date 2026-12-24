---
name: docx
description: "Use to create, read, edit or convert Word documents (.docx): reports, memos, letters and templates with headings, tables of contents, page numbers or letterheads, plus extracting content, replacing images, find-and-replace, tracked changes and comments. Trigger on \"Word doc\", \".docx\", or a request for a report, memo or letter as a Word file. Not when the result is a PDF, spreadsheet, web page or Google Doc, or for coding tasks unrelated to documents."
---

# docx (pointer skill)

Pointer skill — the implementation is **not** stored here. The `name` above is the stable local contract; the body lives upstream and is fetched/installed from source so consumers always get the latest version.

- **Canonical source:** https://github.com/anthropics/skills/blob/main/skills/docx/SKILL.md
- **Raw SKILL.md:** https://raw.githubusercontent.com/anthropics/skills/main/skills/docx/SKILL.md
- **What it does:** Comprehensive Word (.docx) operations — create with docx-js, edit via XML unpack/repack, extract and analyze content.
- **License:** Proprietary — see upstream LICENSE.txt for complete terms.

## Installing this skill

- **Claude Code (recommended):** `/plugin marketplace add anthropics/skills`, then `/plugin install document-skills@anthropic-agent-skills` — this skill ships in the **document-skills** plugin.
- **Claude.ai (paid plans):** already available, no install.
- **Claude API:** upload/enable via the Skills API.
- **Cursor / GitHub Copilot:** copy `skills/docx/` from anthropics/skills into your skills dir (`.cursor/skills/`, `.github/skills/`, or the shared `.claude/skills/`).

Do not copy the upstream body into this file; that would freeze the version and defeat the pointer.
