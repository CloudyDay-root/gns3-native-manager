# Development setup

Use a clean Git clone outside the managed installation. For source checks use Git, Bash, GNU coreutils and Python 3.12. Python also runs the installer/removal and management-progress fixtures. A modern Node.js runtime checks the embedded JavaScript and runs the bundled synthetic alert tests; it is required for those developer checks, not for installed manager operation. Full integration testing needs the [installation prerequisites](../INSTALL.md#requirements).

## Inspect a clean checkout

Run from the repository root. Stop if the working tree has unexpected changes or a checksum fails.

```bash
git status --short
git log -1 --oneline
sha256sum --check --quiet SHA256SUMS
git switch -c my-change-name
```

Choose a new branch name for each task. A downloaded source archive can be checked with the checksum command alone. For changes intended for review, work from a clone so the diff retains its history.

## Editing

Edit the source in your checkout. The installed scripts use absolute paths and can affect real services even when invoked from a clone. Run only the [read-only checks](TESTING.md#source-checks) on a working lab machine. Use a separate test installation with disposable data for changes that need live services.

Preserve named terminal stages and truthful PASS/FAIL/STOP results for maintenance operations. Distinguish successful commands from verified readbacks, and unavailable observations from actual values. Never use shell tracing around credential input or print credentials. Keep machine-facing JSON, snapshot paths, journal text and operation return codes compatible. Run all four isolated fixtures in [Testing](TESTING.md) before release. When adding a runtime file, add its basename to [runtime.list](../runtime.list). Check install and removal together. Update any version checks in the installer when the dashboard version changes. Keep the release tag, dashboard version and documentation aligned. For v1.0.0 these are v1.0.0 and v9.29.6. Build archives using the `native-lab-manager` prefix and retain the matching checksum manifest; do not rename runtime integration identifiers as part of a cosmetic change. The runtime does not need a JavaScript build tool. Document new dependencies and their licenses.

## Updating the manifest

The installer and uninstaller verify SHA256SUMS, including documentation. Review changes and stage only intended paths. Rebuild the manifest only after reviewing the index for private files. The command records binary-safe checksums for the tracked paths.

```bash
git diff --cached --name-status
git diff --cached --check
```

After inspecting the output, run this block from the repository root.

```bash
(
  set -euo pipefail
  git diff --quiet
  manifest=$(mktemp)
  trap 'rm -f "$manifest"' EXIT
  git ls-files -z -- . ':(exclude)SHA256SUMS' |
    LC_ALL=C sort -z | xargs -0 -r sha256sum > "$manifest"
  test -s "$manifest"
  sha256sum --check --quiet "$manifest"
  cp "$manifest" SHA256SUMS
  git add -- SHA256SUMS
)
```

Review the final staged diff. Checksums detect changed files, but they cannot establish publisher identity. A release maintainer should export only the reviewed commit, compare the archive file list and modes with Git, and publish a separate digest for the finished archive.

The v1.0.0 publication refreshed documentation and manifests after acceptance without changing executable or fixture bytes. Future contributors should retain the same separation between evidence updates and runtime changes.
