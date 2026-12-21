# 06 · AI-assisted systems work (Muse workflow)

**Across all projects above · Dec 2026**

Most of this portfolio was built by pair-directing an AI
assistant (Muse): it drove terminals, SSH sessions, screenshots,
and scripts while I made decisions, supplied credentials
per-session, and verified results on the real machines.

## The workflow
- **Screenshot → verify loop:** the assistant sees the screen,
  takes an action, screenshots the result; nothing is assumed
  done without evidence.
- **Read-only first:** status checks, logs, and config reads
  before any change; backups before edits; explicit human
  approval for anything destructive.
- **GUI automation toolkit:** small PowerShell scripts
  (click / type / key / scroll / screenshot) to operate console
  GUIs reliably — including the discipline of focusing the
  correct window before typing (a real mistake, logged and
  re-run correctly during the firewall labs).
- **Secret discipline:** credentials live in chat/per-session
  only — never in files, logs, or repos. Public copies are
  scrubbed (addresses, usernames, passwords, session IDs,
  raw configs) before publishing; when a repo was published
  too early with sensitive files, it was deleted and rebuilt
  clean rather than merely edited.
- **Honest logging:** an append-only admin log and in-flight
  work logs, including corrections when earlier claims turned
  out wrong (unticked tasks, stale snapshots superseded by
  live checks).

## Community/server admin work
- Founded and run the **Networking n Security** Discord
  server (rules post and role setup from Jul 2025,
  "ping for help" support inbox, mod-team channel) — the
  same community where most of the project posts in this
  portfolio were documented day to day.

## Skills evidenced
AI-assisted operations · terminal/GUI automation · verification
discipline · documentation · secret hygiene · rollback thinking ·
community server administration/moderation
