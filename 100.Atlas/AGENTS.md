---
title: "100.Atlas AGENTS"
type: "cli"
version: "3.1.0"
lang: "en"
---
### 0. Domain Scope (`100.Atlas`)

Permanent Knowledge Atlas: `110.Science` (46 canonical academic leaves), `120.Humanities` (`121.Arts`, `122.Thought`), `130.Protoscience`, `140.Unproven` (`141.Pseudo`, `142.Myths`), and `150.Practice` (`151.Expertise`, `152.Career`, `153.Living`, `154.Peers`).

### 1. Do
- Enforce **`ATLAS-WORTHINESS-GATE-01`**: admit only durable, reusable knowledge; protect manually authored notes and `@catalog` entries (automated quarantine applies only to `origin_chat:` ingested items).
- Enforce **`ATLAS-ACADEMIC-110-120-GATE-01`**: place only `ACADEMIC_SCHOLARLY` theory, proofs, algorithms, and scholarship in `110.Science/` and `120.Humanities/`; route `PRACTICAL_NON_ACADEMIC` guides to `150.Practice/` (or `300.Field/320.Lounge/`).
- Enforce **`PURE-KNOWLEDGE-DISTILL-01`** & **`KOREAN-DISTILL-GATE-01`**: strip chat turns and meta-critique into encyclopedic H3/H4 notes (using optional `$0` Groq S0 ZDR distillation when configured).
- Follow **`PMEST-KEBAB-AMP-DOLLAR-01`** + **`PMEST-ALIAS-SLOT-01`**: `,{P1},,{P2}[{target}][~{space}][;{matter}][!{energy}][={time}][@{method}][${alias}].note.md` (`-` single-concept kebab never split, `&` intersection `∩`, `+` union `∪`, `_` proper-noun/code only, `$alias` non-tag subtitle slot with `0` `matter`/`tags` pollution).
- Keep surface folders for `{folder}.md`, `,.map.*`, `,.base.*`, and `AGENTS.md` only; store regular `.md` notes under `900.maintenance/940.llm-wiki/941.raw/100.Atlas/<subpath>/` in `strict_941_raw` mode.

### 2. Don't
- **기본 로드 금지 (No default bulk load)**: never bulk-load or full-scan `100.Atlas/` without an explicit task scope; inspect targeted leaves via `twiki` / `hsearch` / `tskeleton`.
- Never promote `REJECT_NON_INFORMATIVE` chat banter, AI refusals, ephemeral price/availability lookups, or one-off debug logs anywhere inside `100.Atlas/` (including `150.Practice/`).
- Never place non-academic practical tips in `110.Science/` or `120.Humanities/`, and never write directly to bare `150.Practice/` without a leaf (`151`–`154`).
- Never use repeated facet delimiters (`;;`, `;;;`, `,,,`), retired terms (`theme`, `analysis`, `summary`), or `_` inside `;matter`, `!energy`, or `$alias`.
