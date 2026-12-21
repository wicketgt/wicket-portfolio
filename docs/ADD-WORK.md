# Adding new work to this portfolio

This repo is a living portfolio: new classroom projects (past
or future) get added here over time. Follow this checklist so
entries stay consistent — and safe to publish.

## 1. Add the project code (if any)
- Put code in `projects/<project-name>/` with its own `README.md`
  (what it is, how it runs/tests, status).
- Never commit: passwords, tokens, private keys, raw firewall /
  router configs, session IDs, or real IP addresses/hostnames
  of live systems. Use placeholders (`<server-ip>`,
  `CHANGE_ME_…`) in examples. `.gitignore` already blocks the
  usual suspects — when in doubt, ask before pushing.

## 2. Write the portfolio entry
- Create `portfolio/NN-<slug>.md` (next number, kebab-case).
- Copy the template below, fill every section honestly
  (note anything unfinished or only partially verified).
- Link it from the root `README.md` projects table.

## 3. Verify before pushing
- `git grep` your new files for: real IPs, usernames, password
  values, `ses_…` IDs, hostnames of live machines, and emails.
  Hits must be placeholders only.
- Run the project's tests if it has them.
- Commit with a clear message, push, then open the GitHub page
  and confirm the rendered page + raw files look right.

## Template (copy/paste)

```markdown
# NN · <Project title>

**<Area> · <Month Year> · Status: <done / live / in progress>**
Code (if any): [`projects/<name>/`](../projects/<name>/)

## What it is
One or two sentences.

## What I did
- Concrete actions, in order, with the verification for each.

## Skills evidenced
Comma-separated skills this project demonstrates.
```
