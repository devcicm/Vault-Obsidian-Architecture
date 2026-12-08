---
name: vault-onboard
description: Populates a vault from a code project that has none — git archaeology, module map, retroactive ADRs, environment and infrastructure notes. Use when a project has code but no vault, when the user asks to "onboard", "bootstrap a vault", "poblar el vault" or "document this repo", or right after vault_init on an empty vault.
allowed-tools: Bash(python *) Bash(vault *) Read Glob Grep
argument-hint: "--project NAME --path REPO [--mode auto|greenfield|brownfield] [--deep-ast] [--post-check] [--esqueleto] [--dry-run] [--depth N] [--max-commits N] [--skip NN ...]"
version: "2.4"
---

# vault-onboard

Take a code project (greenfield or brownfield) and populate or enrich a vault,
respecting the norms from the first note.

Version 2.4. Previous definitions remain next to this one as `SKILL-v1.0.md`,
`SKILL-v2.0.md`, `SKILL-v2.1.md`, `SKILL-v2.2.md` and `SKILL-v2.3.md`.

## Usage

```bash
# Always start here — writes nothing, shows what it would create
vault run vault_onboard --project mi-api --path /ruta/al/repo --dry-run

# The vault's home: create it once, with its own git history
vault run vault_init --name mi-api   # ~/.vault-master/mi-api/ (Windows: %USERPROFILE%\.vault-master\mi-api\)
vault run vault_init --list          # the vaults of the home

# For real, into the vault VAULT_ROOT points at
VAULT_ROOT=$HOME/.vault-master/mi-api vault run vault_onboard \
    --project mi-api --path /ruta/al/repo

# Write exactly the plan you reviewed: pass the dry run's plan_id
vault run vault_onboard --project mi-api --path /ruta/al/repo --accept-plan 3f9c0a1b2d4e5f60

# Bound the git window explicitly; the cap is reported, never silent
vault run vault_onboard --project mi-api --path /repo --max-commits 2000

# Skip sections you will write by hand — two-digit codes, not folder names
vault run vault_onboard --project mi-api --path /repo --skip 07 13
```

`vault run vault_onboard …` is the installed CLI (the wheel). From a checkout of
the standard, `python scripts/vault_onboard.py …` takes the same arguments.

## Arguments

`--project` and `--path` are required — except in `--heal-legacy` mode, which
operates on `VAULT_ROOT` alone. The rest have defaults, and the tool's own help
owns them. This table must list exactly the flags of the argparse —
`tests/test_skills_versionadas.py` fails otherwise.

| Argument | Description |
|---|---|
| `--project` | Project name — becomes the slug under each section |
| `--path` | Path to the code repository. **Read-only**: the tool never writes there |
| `--dry-run` | Show the plan without writing |
| `--accept-plan` | Write only if the current plan has this `plan_id` (the one `--dry-run` published). If the vault or the source changed since, it answers `PLAN_CHANGED` and writes nothing. Not combinable with `--dry-run` |
| `--heal-legacy` | Maintenance pass: walks the whole vault and heals legacy frontmatter (quotes `title:` values containing `:`, fills required `status`/`tags`/`updatedAt`). Use it after upgrading a vault from an older standard version |
| `--no-git` | Skip git archaeology entirely |
| `--git-phases` | Maximum number of development phases reconstructed from the commit history |
| `--depth` | How deep to walk the source tree for the module map |
| `--max-commits` | Cap on commits read; hitting the cap lands in `warnings` |
| `--max-modules` | Cap on modules mapped |
| `--skip` | Two-digit section codes to leave alone (`07`, `13`, …). Any other value is rejected with exit 2, and the tool's help lists the accepted ones |
| `--lang` | The project's programming language. When given it replaces detection from the manifest and file extensions |
| `--agent` | Agent name recorded in the frontmatter |
| `--mode` | Onboarding mode: `auto` (detects greenfield vs brownfield; the evidence and reason land in `mode_resolution`), `greenfield` (emits `greenfield_checklist` without inventing notes), or `brownfield` (emits `brownfield_checklist`: verify claims, `--deep-ast`, retroactive ADRs, sanación when prior notes exist, drift baseline). With prior notes in brownfield the measured, read-only sanación plan lands in `sanacion_plan` (`phases_apply`, `next`); otherwise `ran: false` with the reason. A forced mode that contradicts the evidence is reported in `warnings` |
| `--deep-ast` | Enables deterministic AST analysis (`PAT-10`) for official patterns in `05_Patterns` and value-stream flows in `13_Flows` |
| `--post-check` | After writing (non-dry-run), runs `vault_audit` (including `toReach100`) and takes an initial `vault_drift_detect --mode snapshot` |
| `--esqueleto` | Writes one stub skeleton note per section that would end with no notes (AP-45): registry description, what the scan measured, the owning tool (`tool_hint`) and `expand_by`. Born `stub` with `document_shape: esquema`, it declares the gap instead of faking coverage. Opt-in: without the flag onboarding is unchanged. `00_System`/`99_Index`/`14_Requirements` are not skeletoned - the first two have owners (`vault_init`/`vault_reindex`) and the third requires the requirement contract on every note (a placeholder broke the census with `INDEX_STALE`); all are reported in `esqueleto.pendientes_por_dueno` |

## Large repositories: time and module slots

`vault_onboard` uses the vault-wide budget (`presupuesto_de_vault()` =
`max(VAULT_TOOL_TIMEOUT, 3600)`), not the generic per-tool timeout: it scans an
external project and writes dozens of notes. On a 10,400-file monorepo, 600 s
was not enough and 3,600 s finished. `--dry-run` estimates the write time and
warns when it does not fit; `--max-modules` shrinks the plan. Do not discover
the limit by killing a half-written run.

Test files that live outside test directories are not modules: they are
classified with the canonical `clasificar_test` (`.test.`, `.spec.`, `test_`,
`_test.`) and published in `module_scan.test_files_excluded` and
`test_files_excluded_count`; test directories are counted in
`test_dirs_skipped`. A `*Service.test.ts` no longer takes the slot of the
service it tests. Java's `*Test.java` convention is not covered by
`clasificar_test` yet; report it as a finding instead of assuming it is
excluded.

## Read the envelope, not just `ok`

Three fields carry the honesty of the run, and an agent that ignores them will
report a vault richer than the one that exists:

- **`degraded[]`** — detection steps that could not complete. A project file
  that could not be read is written to the vault as "the project does not have
  this", which is an absence asserted without checking. Each entry names the
  step and the error.
- **`skipped_no_evidence[]`** — notes deliberately not written because there was
  no real content behind them. A note whose body is `_Pendiente_` raises coverage
  and lowers reliability (AP-45).
- **`sections_left_empty_by_design[]`** — `00_System`, `10_Migrated`, `99_Index`,
  `12_Bibliography`, `18_Bugs`, `19_Audits`, `20_Quarantine` and `21_QA` stay
  outside mechanical population by design or owner tool (AP-45). That is also
  why `--skip` does not accept them.

## Order

If the project already has loose documentation, run `vault_migrate_docs` **first**
— staging, classification, distribution — so the onboard does not duplicate what
someone already wrote.

The resulting vault should need no healing. If `vault_audit` reports metadata
debt over it, the generator is broken, not the vault. Check with
`vault_sanacion` and `vault_audit`.

## After the onboarding

Running the onboarding again does not move the vault to a later state of the
repository: on a populated vault it writes nothing new. To see what changed
since the onboarding, record a snapshot of the code right after it and, later,
ask for the report:

```bash
vault run vault_drift_detect --project mi-api --path /ruta/al/repo --mode snapshot
vault run vault_drift_detect --project mi-api --path /ruta/al/repo --mode report
```

The report lists each changed file and a suggested tool. Before following a
suggestion, check whether a note for that file already exists (a module note
declares `source_file:`): update it instead of creating a second one.

## Nothing is invented

Healing preserves; onboarding does not invent. There is no prior content to
protect here — what applies instead is that a note is only written when there is
something real behind it. A commit is not an ADR unless it changed an
architectural decision. A `TODO` in the code is a `TODO`, not an observability
note. A module does not deserve a note for existing; the threshold is that
something else references it. Reconstructed notes are born `stub` or `draft`,
never `implemented` — that would assert a review nobody performed.

## Execution evidence

In the result to the user, identify this skill and version, the resolved vault
and source project, the entry point actually used, and whether the run was a
dry run. Report the tool's warnings, degraded steps and skipped work; do not
claim that an output was created unless the run or a readback confirms it.
When a repository revision is available, report it as provenance; otherwise
say it was unavailable. This is a report, not an automatic lifecycle ledger.
Removing the skill later does not establish which notes it created: preserve
existing notes and use recorded evidence before attributing any output.

## Reference

`docs/MODO-AGENTICO-ONBOARDING.md` — phases 0 to 7 and the decisions no tool
takes. `docs/SKILLS.md` — the skill layer itself.
