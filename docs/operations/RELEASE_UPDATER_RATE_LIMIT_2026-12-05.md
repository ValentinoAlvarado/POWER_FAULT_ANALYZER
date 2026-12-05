# Updater rate-limit incident — 2026-12-05

## Observed failure

The installed Windows desktop application failed while checking for updates. The dialog reported:

`urllib.error.HTTPError: HTTP Error 403: rate limit exceeded`

The failing request was the anonymous GitHub REST endpoint:

`GET https://api.github.com/repos/ValentinoAlvarado/POWER_FAULT_ANALYZER/releases?per_page=30`

The failure occurred during release discovery, before any ZIP download, checksum verification, PowerShell handoff, directory replacement, restart, or rollback stage.

## Root cause

GitHub applies a shared unauthenticated REST API quota per originating IP address. The updater queried that endpoint for each manual update check, so a network with other applications or users consuming the same IP quota could block PFA's release discovery.

Embedding a personal access token in the distributed executable is not an acceptable fix.

## Remediation in v0.1.0b5

- The desktop updater first requests the static manifest at
  `https://valentinoalvarado.github.io/POWER_FAULT_ANALYZER/update-manifest.json`.
- GitHub Actions regenerates the manifest using its short-lived `GITHUB_TOKEN` after a release is published and on Pages deployments.
- The manifest includes only complete published releases and the required distribution assets with GitHub-provided SHA-256 digests.
- The updater continues to validate official GitHub asset URL origins, download the checksum manifest and portable ZIP, and verify the updater script and ZIP before starting PowerShell.
- The anonymous REST API remains a fallback only if the Pages manifest cannot be retrieved. If the fallback is rate-limited, the updater reports that condition instead of showing a generic invalid-metadata message.
- The public website reads the same static manifest rather than making its own anonymous REST API query.

## Deployment and verification status

- v0.1.0b4 was successfully published, but its packaged updater still uses the old direct REST discovery path.
- The static-manifest Pages deployment has been configured and successfully deployed from main.
- The b5 release candidate must pass the Windows workflow (Ruff, compileall, pytest, desktop acceptance, dependency-license gate and artifact hash verification) before the owner creates tag `v0.1.0b5`.
- After publication, an existing b3/b4 installation can discover b5 through its old API-based check once the shared GitHub rate-limit window has reset. After moving to b5, subsequent update checks use the static Pages manifest.
- The end-to-end in-app b3/b4 → b5 update remains pending until verified on a real Windows installation.
