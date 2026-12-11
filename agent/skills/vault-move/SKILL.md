---
name: vault-move
description: Moves a note or a whole folder inside the vault with an impact preflight, a dry run and verification. Use when a note is in the wrong section, when a folder must move, or before any relocation that other notes link to — it reports every inbound link and updates them.
allowed-tools: Bash(python *) Bash(vault *) Read Glob Grep
argument-hint: "--from NOTE --to NOTE | --from NOTE --title TITLE | --folder FROM --to-folder TO | --relink --in NOTE --link TARGET --to NOTE | --upgrade-skeleton-titles [--dry-run] [--impact] [--type TYPE] [--json]"
version: "1.3"
---

# vault-move (v1.3)

Move a note or a folder **inside** the vault, and leave no link behind.

> **v1.3 (2026-12-10):** adds `--upgrade-skeleton-titles` to migrate the notes
> seeded with the old `"... - Esqueleto de ..."` title to the stable
> `"... - Esqueleto - <Folder>"` name, through the title owner and with a
> `curated` change-log row. v1.2 is archived in `SKILL-v1.2.md`; v1.1 in
> `SKILL-v1.1.md`; v1.0 in `SKILL-v1.0.md`.

This is the note/folder relocation. Moving the **vault root** —the directory
itself— is a different, multi-consumer decision (active configuration,
clients, history): that one is *not* this command, and it needs the owner's
approval; see the proposal `vault-root-rename-path-impact-and-migration-
proposal` before attempting it.

## Usage

```bash
# Impact analysis before moving anything
vault run vault_move --from 07_Knowledge/nota.md --to 05_Patterns/nota.md --impact

# Dry run: what would move and which links would be rewritten
vault run vault_move --from 07_Knowledge/nota.md --to 05_Patterns/nota.md --dry-run

# Move the note (rewrites inbound links)
vault run vault_move --from 07_Knowledge/nota.md --to 05_Patterns/nota.md

# Retitle in place, or while moving: title: and the matching H1 change
vault run vault_move --from 07_Knowledge/nota.md --title "Nota, ya curada"

# Move a whole folder
vault run vault_move --folder 07_Knowledge/conceptos --to-folder 05_Patterns/conceptos

# Repair one broken inbound link without moving or renaming anything
vault run vault_move --relink --in 04_Sessions/sesion.md --link old-slug --to 19_Audits/real-note.md

# Migrate the old skeleton titles to the stable "<project> - Esqueleto - <Folder>"
vault run vault_move --upgrade-skeleton-titles --dry-run
vault run vault_move --upgrade-skeleton-titles
```

`vault run vault_move …` is the installed CLI (the wheel). From a checkout of
the standard, `python scripts/vault_move.py …` takes the same arguments.

## Arguments

| Argument | Description |
|---|---|
| `--from` | Note origin, relative to the vault root |
| `--to` | Note destination |
| `--folder` | Folder origin (moves the whole folder) |
| `--to-folder` | Folder destination |
| `--dry-run` | Show what would happen without touching anything |
| `--type` | New `type` for the note (validated against the section map) |
| `--title` | New title for the note (with `--from`, and `--to` optional): changes `title:` and, if it was the same, the H1; refreshes `updatedAt`, graph and search index, and leaves a `curated` row in the change-log. Without `--to` the file does not move |
| `--impact` | Find every inbound link and other consequences, without moving. It rejects what the real move rejects (CN-02 type/section, AP-36 `.md`, occupied destination); pass `--type` to preview a reclassification |
| `--relink` | Rewrite, in the note `--in`, only the wikilinks to `--link` that do not resolve, so they point at `--to`; anchor and alias are kept. Nothing moves. With `--dry-run`, counts without writing; no broken link to `--link` is `LINK_NOT_FOUND` |
| `--in` | With `--relink`: the note to repair, relative to the vault root |
| `--link` | With `--relink`: the broken link target, as written in the note |
| `--upgrade-skeleton-titles` | Retitle every note whose `title:` is `"<project> - Esqueleto de <Sección>"` to `"<project> - Esqueleto - <Folder>"`; lists `notes_retitled`, `notes_failed` and `notes_empty` (0-byte notes are never rewritten). With `--dry-run`, reports without writing |
| `--json` | Machine-readable output |

## Procedure

1. **Read the impact first**: run with `--impact` and check every inbound
   link. A note that other notes cite moves with them rewritten; a note whose
   citations you did not see is a note whose context you did not move.
2. **Dry run** for the exact list of operations.
3. **Move**, then **verify**: the destination exists, the origin does not, and
   the inbound links resolve — the envelope reports `links_updated`.
4. If a section has a declared policy (`00_System/inmutable.json`), a move
   out of an immutable section is a **content change**: it needs the owner's
   approval, not a flag.

## Quarantine: when there is no safe destination

A note that does not fit any section (no frontmatter, unknown origin, a suspected
duplicate) is not moved by guessing: it is **held** with `vault_quarantine`. The note
is moved, not copied, into `20_Quarantine/<category>/`, and its origin travels inside
the note and in an append-only ledger.

```bash
# Hold a note (the reason is required)
vault run vault_quarantine --add 07_Knowledge/rara.md --reason "Sin frontmatter y origen desconocido" --category unclassified

# List what is held: each entry publishes its quarantine path and its origin
vault run vault_quarantine --list

# Give it back, by either path the list published
vault run vault_quarantine --restore 20_Quarantine/unclassified/rara.md
vault run vault_quarantine --restore 07_Knowledge/rara.md
```

Rules:

- Restoring by the origin path works only when it is unambiguous. If the same origin has
  two or more live holds, the tool refuses with `INVALID_INPUT` and names them: restore
  by the quarantine path instead (BUG-020, 2026-11-30).
- The category is one of `unclassified`, `suspicious` or `duplicates`.
- Quarantine is not deletion: nothing leaves the vault, and a held note is still
  reported in the closing audit.

## Parity between modes

The impact preflight and the dry run reject exactly what the real move rejects, with
the same `error_code` (CN-02 type/section, AP-36 `.md`, occupied destination), and they
never touch the disk. `tests/test_paridad_de_modos.py` fixes this rule. If a preview
says `ok` and the real move refuses, that is a defect of family F4: report it.

## Execution evidence

In the result to the user, report: this skill and version, the origin and
destination, the inbound links found and updated, and whether the run was a
dry run. Do not claim a move happened unless the run or a readback confirms
it. If the destination already existed, say what happened to it — the tool
refuses to overwrite, and a refusal is not a move.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Moved and verified — or, with `--dry-run`/`--impact`, the plan is complete |
| 1 | Refused: destination exists, invalid path, or immutable policy |
