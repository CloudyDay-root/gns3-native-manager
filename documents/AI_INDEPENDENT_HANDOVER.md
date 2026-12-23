# AI-independent developer handover

You can maintain Native Lab Manager with the public source and a text editor. No chat history, AI service, original developer machine or private configuration is required. This guide also works as context for a coding assistant if you choose to use one.

Source release: v1.0.0 (dashboard v9.29.6). This is generic developer documentation, not an instance-specific handover or private tracker. Installer, removal, resource changes, lifecycle, storage and password recovery report named terminal stages, skipped work, observations and failures. Both interactive password prompts retry invalid length and mismatched confirmation; cancellation is not an automatic resume. RC.7 fixes the RC.6 physical-reservation failure observed after expansion. Require eager ext4 inode initialization, full FIEMAP coverage and managed TRIM exclusion; do not clear a recovery guard on an uncertain result. RC.7 operator-reported install, resize, extent, reboot, TRIM dry-run and eight runtime checks passed. Version 1.0.0 retains the installed RC.7 code and corrects empty resource override directory cleanup. Live corrected complete removal, clean preflight, fresh v1.0.0 installation and final operator-reported smoke checks passed on the development host. The stable release preserves the accepted executable files and tests. Preserve machine-readable outputs, journal compatibility and existing operation guards. See the [management fixture](TESTING.md#management-progress-fixture) and [terminal feedback](../README.md#terminal-operation-feedback). Installation, notification behavior and manual backup are documented in the README and installation guide. Independent clean-host integration verification across other environments remains necessary. The project name is Native Lab Manager; use `native-lab-manager` as the repository slug and release archive prefix. Refer to GNS3 only as the upstream supported software or a technical integration identifier. See [trademark attribution](../THIRD_PARTY.md#trademark-attribution).

## Start here

1. Read the [supported versions](../README.md#supported-gns3-version) and [testing limits](../README.md#testing-and-limitations). The manager release number and dashboard version are separate.
2. Follow [Development](DEVELOPMENT.md) to check your starting tree. The source is Python, shell scripts, service definitions and embedded web assets. There is no frontend build step.
3. Trace your change in [Architecture](ARCHITECTURE.md). For example, a CPU weight change starts in the dashboard, passes through the resource executor and updates the user slice. Check the effective weight and the activity record.
4. Pick one [roadmap item](ROADMAP.md) or reproduce a reported problem with synthetic data. Write down the expected behavior, failure case and rollback before editing.
5. Follow [Testing](TESTING.md), [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md). Record user-visible changes in the [changelog](CHANGELOG.md).

## Example first change

To improve a chart label, inspect the embedded HTML and the interactiveGraph function in [the dashboard](../runtime/gns3-health-web.py). Trace the displayed text back to its sample timestamp. Keep units, tooltip times and the latest point consistent. For alert changes, run the isolated synthetic test in Testing; do not force real resource exhaustion. Test narrow and wide layouts, pause and resume, theme changes and missing samples. Label-only changes should leave service operations and access checks untouched.

## Handing work to the next contributor

Include these details in the pull request or a local work note. Use synthetic examples and remove personal information.

- Starting release or commit and target platform
- User problem, expected outcome and steps to reproduce
- Files changed and assumptions about installed data
- Tests run, results, simulated parts and outstanding risks
- Migration and rollback procedure, followed by the next unfinished step

If using an AI assistant, provide the relevant public files, the issue and a small synthetic example. Keep private logs, local paths, tokens, backups, images and databases out of prompts. Review suggested commands before executing them. The [disclaimer](../DISCLAIMER.md) covers AI assistance and operational risks.

## Documentation revision 2

Read [Why use Native Lab Manager?](../README.md#why-use-native-lab-manager) for the operator decision, [Architecture](ARCHITECTURE.md#how-the-controls-reach-linux) for implementation paths and [Testing](TESTING.md#documentation-revision-2) for diagram and print checks. The [current guide](native-lab-manager-1.0.0-user-guide-docs-r2.pdf) adds pages 18–23 to the original 17-page manual. The two editable SVGs also work as static figures. Keep the PNGs and Mermaid sources alongside them.

When changing a resource example, check the initial slice, executor and setter, then update the README, architecture and print supplement together. Regenerate the source manifest after reviewing the document list. Leave the v1.0.0 tag, release checksums and release assets intact. R2 adds no runtime behavior or new deployment evidence.

## Documentation revision 1

See [architecture and deployment comparison](ARCHITECTURE.md#deployment-architecture-and-comparison) and the [revised PDF user guide](native-lab-manager-1.0.0-user-guide-docs-r1.pdf). This is a documentation-only revision after v1.0.0; preserve the original release tag and package checksums. Standard native GNS3 also supports bare-metal Linux. The project adds host management, not a new hypervisor. No benchmark or extended compatibility claim.
