# Contributing

Use a fork or local clone of the public source. Start from a clean branch and keep each change focused on one issue. For a security concern, follow [private reporting](SECURITY.md) before posting anything publicly.

## Preparing a change

- Describe what users see, what you expected and how to reproduce it with a disposable lab.
- Read [Development](DEVELOPMENT.md) and [Architecture](ARCHITECTURE.md). Discuss changes to supported versions, authentication, storage ownership or removal behavior before relying on a new design.
- Include documentation and [test evidence](TESTING.md). Run the synthetic alert tests when editing monitoring or notification behavior; run the installer/removal and management-progress fixtures when editing operations, safety checks or reporting. Add a [changelog](CHANGELOG.md) entry for user-visible changes. State which tests used fixtures and which exercised an installed system.
- Supply only work you can contribute under the [project license](../LICENSE). Preserve attribution and review [third-party terms](../THIRD_PARTY.md) for new dependencies.

## Before opening a pull request

Review the staged diff and commit identity locally. Git author and committer names and email addresses can become public. Use an appropriate public identity. Stage files individually. Check for secrets, logs, screenshots containing identifiers, databases, disk images and generated test output. Exclude anything unrelated to the change, including private handover notes, trackers and real screenshots. Keep the intended-use statement consistent with the open-source license; do not add a non-commercial license restriction.

Explain the problem, approach, test results and rollback. Include a synthetic example for behavior changes. For a documentation correction, a working link and a short explanation are usually enough.

Keep Native Lab Manager branding distinct from upstream GNS3. Refer to GNS3 in dependency and compatibility descriptions, not as the project brand; do not add upstream logos or imply endorsement. See [trademark attribution](../THIRD_PARTY.md#trademark-attribution).

The initial v1.0.0 scope is complete; future roadmap items are optional. Report reproducible issues with sanitized evidence and avoid implying guaranteed maintenance.
