# Release maintenance

The owner has requested that GitHub version tags be maintained whenever a new version is released.

- Treat `manifest.json` as the version source of truth. Use annotated tags named `v<version>` (for example, `v1.2.1`).
- For a release, update the manifest, the `version` property in `Launcher.qml`, README version, and changelog; complete relevant validation before committing.
- Before every release, run the Matt Pocock code review (`/mattpocock-skills:code-review`) against the previous release tag, and resolve or report its findings before tagging. If fixing its findings changes code, run the review again before tagging.
- Tag the exact release commit and push both the branch and that specific tag to `origin` as part of publishing the version. Verify the remote tag resolves to the intended commit.
- Never move, replace, or delete an existing published tag. Corrections that change released code require a new version.
- Documentation-only maintenance does not require a version bump or a new tag.
- Tags describe source releases, not marketplace approval. Track marketplace verification separately.

See RELEASES.md for the tagging convention and historical baseline.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues for `DaphnisDuck/omarctalia-launcher`, managed with the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
