# Development setup

Use a clean Git clone outside the managed installation. For source checks use Git, Bash, GNU coreutils and Python 3.12. Node.js is useful for checking the embedded JavaScript. Full integration testing needs the [installation prerequisites](../INSTALL.md#requirements).

## Inspect a clean checkout

Run from the repository root. Stop if the working tree has unexpected changes or a checksum fails.

```bash
git status --short
git log -1 --oneline
sha256sum --check --quiet SHA256SUMS
git switch -c improve-chart-labels
```

Choose a new branch name for each task. A downloaded source archive can be checked with the checksum command alone. For changes intended for review, work from a clone so the diff retains its history.

## Editing

Edit the source in your checkout. The installed scripts use absolute paths and can affect real services even when invoked from a clone. Run only the [read-only checks](TESTING.md#source-checks) on a working lab machine. Use a separate test installation with disposable data for changes that need live services.

When adding a runtime file, add its basename to [runtime.list](../runtime.list). Check install and removal together. Update any version checks in the installer when the dashboard version changes. Document new dependencies and their licenses.

## Updating the manifest

The installer and uninstaller verify SHA256SUMS, including documentation. Review changes and stage only intended paths. The example below rebuilds the manifest from the Git index. First make sure the index contains every intended change and no private files. This example uses the repository’s simple filenames.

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
