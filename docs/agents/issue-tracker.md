# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues in `DaphnisDuck/omarctalia-launcher`. Use the `gh` CLI for all operations, and name the repository on every command: `--repo DaphnisDuck/omarctalia-launcher` for `gh issue` and `gh pr`, and `repos/DaphnisDuck/omarctalia-launcher/...` for every `gh api` route. The explicit target holds in any checkout, fork or worktree, whatever its remotes say.

## Conventions

- **Create an issue**: `gh issue create --repo DaphnisDuck/omarctalia-launcher --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --repo DaphnisDuck/omarctalia-launcher --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --repo DaphnisDuck/omarctalia-launcher --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Make an issue a sub-issue of a parent**: `gh issue create --repo DaphnisDuck/omarctalia-launcher --parent <parent> ...`, or `gh issue edit <parent> --repo DaphnisDuck/omarctalia-launcher --add-sub-issue <child>` afterwards (`gh` 2.94+). Older `gh`: `gh api --method POST repos/DaphnisDuck/omarctalia-launcher/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (database id, as in **Blocking** below). Without sub-issues, put `Part of #<parent>` at the top of the child body.
- **Blocking**: GitHub's **native issue dependencies**, the canonical, UI-visible representation. Add an edge with `gh issue create --repo DaphnisDuck/omarctalia-launcher --blocked-by <n>,<n> ...` or `gh issue edit <child> --repo DaphnisDuck/omarctalia-launcher --add-blocked-by <blocker>` (`gh` 2.94+). Older `gh`: `gh api --method POST repos/DaphnisDuck/omarctalia-launcher/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is the blocker's numeric **database id** (`gh api repos/DaphnisDuck/omarctalia-launcher/issues/<n> --jq .id`, _not_ the `#number` or `node_id`). Where dependencies aren't available, fall back to a `Blocked by: #<n>, #<n>` line at the top of the child body. A ticket is unblocked when every blocker is closed.
- **Count open blockers**: `gh api repos/DaphnisDuck/omarctalia-launcher/issues/<n> --jq .issue_dependencies_summary.blocked_by` (open blockers only; 0 means startable). `gh issue view <n> --repo DaphnisDuck/omarctalia-launcher --json blockedBy` also lists closed blockers, so filter it: `--jq '[.blockedBy.nodes[] | select(.state == "OPEN")] | length'`.
- **Comment on an issue**: `gh issue comment <number> --repo DaphnisDuck/omarctalia-launcher --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --repo DaphnisDuck/omarctalia-launcher --add-label "..."` / `--remove-label "..."`
- **Close**: post the explanation with `gh issue comment <number> --repo DaphnisDuck/omarctalia-launcher --body "..."`, then `gh issue close <number> --repo DaphnisDuck/omarctalia-launcher`. On an already-closed issue, `gh issue close <number> --repo DaphnisDuck/omarctalia-launcher --comment` drops the comment and still exits 0.

File issues only into `DaphnisDuck/omarctalia-launcher`. The `mattpocock/skills` repository is where these skills come from, not a tracker for this project.

## Marketplace tickets

Omarchy marketplace tickets live in `omacom/omarchy-plugin-marketplace`, outside this tracker; the verification request is issue #6377 (https://github.com/omacom/omarchy-plugin-marketplace/issues/6377). Cite them in this repository's issues as external references, by full URL. Any marketplace action, such as a comment or a submission update, runs only with the owner's authorization for that action and names the marketplace repository explicitly: `--repo omacom/omarchy-plugin-marketplace` or `repos/omacom/omarchy-plugin-marketplace/...`.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same labels and states as issues, using the `gh pr` equivalents:

- **Read a PR**: `gh pr view <number> --repo DaphnisDuck/omarctalia-launcher`, then `gh pr view <number> --repo DaphnisDuck/omarctalia-launcher --comments` (off a TTY, `--comments` prints only the comments, not the body), and `gh pr diff <number> --repo DaphnisDuck/omarctalia-launcher` for the diff.
- **List external PRs for triage**: `gh api --paginate 'repos/DaphnisDuck/omarctalia-launcher/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- **Comment / label / close**: `gh pr comment <number> --repo DaphnisDuck/omarctalia-launcher`, `gh pr edit <number> --repo DaphnisDuck/omarctalia-launcher --add-label`/`--remove-label`, `gh pr close <number> --repo DaphnisDuck/omarctalia-launcher`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either: resolve with `gh pr view 42 --repo DaphnisDuck/omarctalia-launcher` and fall back to `gh issue view 42 --repo DaphnisDuck/omarctalia-launcher`.

## When a skill says "publish to the issue tracker"

Create a GitHub issue as in **Create an issue** above.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue** above.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single issue with **child** issues as tickets.

- **Map**: a single issue labelled `wayfinder:map`, holding the Notes / Decisions-so-far / Fog body. `gh issue create --repo DaphnisDuck/omarctalia-launcher --label wayfinder:map`.
- **Child ticket**: an issue linked to the map as a GitHub sub-issue (see **Make an issue a sub-issue of a parent**). Where sub-issues aren't enabled, add the child to a task list in the map body and put `Part of #<map>` at the top of the child body. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Once claimed, the ticket is assigned to the driving dev.
- **Blocking**: see **Blocking** under Conventions.
- **Frontier query**: list the map's open children (`gh issue list --repo DaphnisDuck/omarctalia-launcher --state open`, scoped to the map's sub-issues / task list), drop any with an open blocker (see **Count open blockers**, or an open issue in the `Blocked by` line) or an assignee; first in map order wins.
- **Claim**: `gh issue edit <n> --repo DaphnisDuck/omarctalia-launcher --add-assignee @me`, the session's first write.
- **Resolve**: `gh issue comment <n> --repo DaphnisDuck/omarctalia-launcher --body "<answer>"`, then `gh issue close <n> --repo DaphnisDuck/omarctalia-launcher`, then append a context pointer (gist + link) to the map's Decisions-so-far.
