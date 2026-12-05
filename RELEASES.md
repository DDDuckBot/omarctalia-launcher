# Release tags

Every released manifest version receives an annotated Git tag named `v<version>`, pushed to GitHub. `manifest.json` is the version source of truth. Tags identify immutable source snapshots; they do not imply Omarchy marketplace approval, which is tracked separately.

## Publishing a new version

1. Update `manifest.json`, the `version` property in `Launcher.qml` (shown in the launcher header), the README version, and CHANGELOG.md.
2. Run the checks appropriate to the changes, including the launcher tests and Omarchy manifest validation for code releases.
   For a live check on the owner's desktop, install the candidate, run `omarchy-restart-shell`, and confirm the launcher header shows the new version before testing.
3. Commit the tested release changes as the release candidate.
4. Run the Matt Pocock code review (`/mattpocock-skills:code-review`) on that commit against the previous release tag, and resolve or report its findings. If corrections change code, commit them, rerun the relevant step 2 checks on the corrected source, then review the corrected commit afresh.
5. Integrate through the approved protected pull request path. In Ducklab, a fresh independent Reviewer approves the exact PR head before the owner authorizes the merge; that Reviewer can run the step 4 review on the exact head when applicable.
6. Tagging and publication require owner authorization separate from merge authorization. Tag the authorized integrated release commit on the protected branch. If that commit is the reviewed PR head, tag it directly. Otherwise, confirm that `git diff --quiet <reviewed-head> <release-commit>` succeeds and record the check; if the trees differ, put the changed source through steps 2, 4 and 5 before tagging. Create an annotated `v<version>` tag on the release commit.
7. Push that specific tag to `origin`, then check the remote tag's identity: `git ls-remote origin 'refs/tags/v<version>' 'refs/tags/v<version>^{}'` shows the local tag object (`git rev-parse v<version>`) and, peeled, the release commit.

Published tags stay fixed: corrections to released code ship as a new version. Documentation-only changes need no version bump or new tag and can follow a release without moving its tag.

## Historical tags

| Tag | Commit |
| --- | --- |
| v1.0.0 | 7b4acb1 |
| v1.1.0 | c62d429 |
| v1.1.1 | 828e696 |
| v1.1.2 | 944d523 |
| v1.1.3 | 9c1bf0c |
| v1.2.0 | 11575db |
| v1.2.1 | 20940af |

The original local v1.0.0 tag was preserved. Later README, licensing, and screenshot additions are not retroactively included in that snapshot. Historical tags record earlier states and do not incorporate subsequent fixes.
