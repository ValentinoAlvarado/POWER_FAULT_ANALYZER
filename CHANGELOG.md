# Changelog

## 0.1.0b6 — 2026-12-05

- Fix in-place updates from legacy Windows builds by moving PowerShell's current working directory out of the installation folder before the directory swap.
- Launch the updater from the installation's parent directory in current desktop builds.
- Publish the static update manifest after tagged releases, waiting for the complete release assets before deployment.

## 0.1.0b5 — 2026-12-05

- Avoid anonymous GitHub REST API rate limits during desktop update checks by using the static GitHub Pages release manifest first.
- Generate release metadata in GitHub Actions with its short-lived repository token; no personal access token is embedded in the desktop application.
- Keep verified GitHub release asset URLs and SHA-256 metadata in the manifest; retain the REST API as a fallback.

## Unreleased

- Consolidated public source snapshot for the Windows desktop engineering workbench.
- GPL-3.0-or-later project licensing and third-party notices.
- GitHub Pages download page and Windows x64 release automation.
- NSIS setup executable plus portable PyInstaller ZIP in tagged releases.
- Canvas keyboard shortcut ownership and real Qt key-event verification.
- Shared transformer symbol primitives across Qt and SVG/PDF.
