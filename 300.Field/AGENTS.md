---
title: "300.Field AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`300.Field`)

Long-term creative focus areas (`310.Focus`) and curated reusable interest domains (`320.Lounge`).

### 1. Do
- **`310.Focus/`**: organize sustained multi-week/multi-month initiatives under `311.Projects/`, `312.Writing/`, and `313.Creative/`.
- **`320.Lounge/`**: curate reusable domain knowledge, guides, and structured references under `321.Media/`, `322.Culture/`, `323.Hobbies/`, and `324.Practice/`.
- Apply **`PMEST-KEBAB-AMP-DOLLAR-01`** + **`PMEST-ALIAS-SLOT-01`** when naming permanent Markdown notes, routing regular `.md` files under `900.maintenance/940.llm-wiki/941.raw/300.Field/<subpath>/` in `strict_941_raw` mode (`gen_vault_note_from_title()`).
- Keep surface folders clean (`{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md`).

### 2. Don't
- Never log app/OS/network/CLI operational troubleshooting in `320.Lounge/` — record operational fixes under `900.maintenance/920.prompt/921.skill/921-200.taskill/`.
- Never run full-tree scans across all of `300.Field/`; inspect only the targeted project or lounge subfolder.
- Never leave regular content `.md` notes loose in surface folders under `strict_941_raw` mode or use deprecated tokens (`theme`, `analysis`, `summary`).
