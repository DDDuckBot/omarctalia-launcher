# 3. Merging the menu and the Policy check stay two calls

Date: 2026-11-28 · Status: accepted

## Context

Every caller that wants a judged menu makes two calls: `MenuModel.mergeMenuSources(defaultItems, userItems, PolicyCheck.effectiveRow)`, then `PolicyCheck.checkMenu(items, itemOrder, policy)`. The callback applies the native Apps exception before links are validated. The callers are `MenuCatalog.qml`, `tools/compatibility-report.cjs`, the Node script in `tools/propose_policy.py`, and several tests.

The second architecture review on 2026-11-28 suggested one PolicyCheck function that merges and judges, so no caller could forget the callback.

## Decision

Keep the two calls.

## Reasons

- The callback seam stays anyway. Tests merge without it on purpose, to test the raw merge, including `tests/policy.test.cjs`, which checks that a link to Apps is rejected without the Apps exception. `mergeMenuSources` keeps its optional callback whatever we do, so its interface would not shrink.
- `PolicyCheck.js` runs in QML and in Node, and cannot import `MenuModel.js` in both. A combined function would have to be handed the model as a parameter, as `Listing.build` is.
- That function would hold the two lines each caller writes today: deleting it would put them back in three places, so it fails the deletion test, and the interface would grow by a function and a parameter.
- Forgetting the callback is caught: link validation fails loudly, and `checkMenu` applies `effectiveRow` itself too, so a row merged without it still has the Apps action removed.

## Consequences

A new caller that wants a judged menu copies the two calls, with `PolicyCheck.effectiveRow` passed to the merge.
