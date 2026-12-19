# Security and privacy

## Report a concern privately

If the hosting repository offers private vulnerability reporting, use that channel. Otherwise ask the maintainers for a private contact method without disclosing sensitive details. Avoid posting a vulnerability, credentials or personal data in a public issue.

Include the release tag, affected component, expected and observed behavior, impact and a minimal example using synthetic data. Redact identities, local paths, network details and session values. Do not attach a real controller database, virtual disk, backup, packet capture or unfiltered log. If a credential was exposed, revoke or replace it through the appropriate account controls.

Native Lab Manager is an independent application. A change of project branding does not change the trust boundaries or the managed GNS3 integration identifiers.

## Review checklist

- Keep the dashboard and controller bound to loopback. Check origin, session and request token validation after browser changes.
- Treat helpers that run with administrator privileges as a separate trust boundary. Preserve authorization, operation locking, caller and target checks, safe shutdown and failure handling.
- Preserve the distinction between a normal close and emergency recovery. Confirm process identity before any recovery action.
- Review filenames, file contents, commit authors, committers, messages and release archive metadata for personal information. Exclude generated state, private trackers, private AI handovers and real test data. Only synthetic developer fixtures may be included.
- Use the [installation guide](../INSTALL.md) to configure root-owned uBridge with narrowly granted network capabilities and authorized desktop group access. Do not run the desktop GUI or dashboard as root. Secure the initial accounts. Keep a verified independent backup before storage or removal operations.
