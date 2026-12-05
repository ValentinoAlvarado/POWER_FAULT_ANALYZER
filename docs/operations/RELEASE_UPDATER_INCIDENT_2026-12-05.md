# Release and updater incident — 2026-12-05

## Current verified state

- Repository: `ValentinoAlvarado/POWER_FAULT_ANALYZER`; default branch: `main`.
- Current main HEAD at this audit: `9d956125f91ab690c68d87a08d2d846f4e42d0df`.
- Project version in `pyproject.toml`: `0.1.0b4`.
- Latest public GitHub Release remains `v0.1.0b3` (2026-11-28); no `v0.1.0b4` release or tag exists.
- The `main` Windows desktop release workflow completed successfully for `9d956125...` (run `47529797590`).
- The successful run uploaded artifact `POWER-FAULT-ANALYZER-Windows-9d956125...` (artifact `15936998029`).
- The downloaded build artifact's `BUILD-INFO.json` reports product `POWER_FAULT_ANALYZER`, version `0.1.0b4`, architecture `x64`, and source commit `9d956125...`.
- The artifact contains the expected eight distribution files: setup EXE, portable ZIP, SHA256SUMS, updater PowerShell, BUILD-INFO, SBOM, Python dependency license inventory and third-party notices.
- All seven entries in `SHA256SUMS.txt` were recomputed against the downloaded artifact and matched.
- The dependency inventory contains 64 package rows and zero `NOASSERTION` license metadata rows. The license-review verifier only requires CSV review entries for unresolved `NOASSERTION`/UNKNOWN/empty license values. The blank review register therefore does not itself block this candidate when the generated inventory has zero unresolved rows. The tagged workflow will execute the actual verifier as the authoritative gate.
- The website at `website/index.html` + `website/release.js` already queries GitHub Releases and automatically selects the newest complete published Windows release. No hard-coded version edit is needed for b4; the website will expose it once GitHub publishes the complete release.

## User-visible symptom and cause

An installed copy from `v0.1.0b3` discovers published GitHub Releases only. It cannot update itself from a push to `main` or from a temporary GitHub Actions artifact. The new source/build version `0.1.0b4` is not visible to the installed updater until the matching tag-triggered workflow publishes a complete GitHub Release.

The merged update-handoff implementation (PR #4) adds a PowerShell `ready`/`accepted` handshake before the GUI closes, then waits for the old process to exit, stages and verifies the ZIP payload, swaps the application directory, preserves the previous version for rollback, attempts restart, and records status/logs. CI success is useful evidence but does not substitute for a real `b3 → b4` update on a Windows laptop.

## Candidate artifact verification

Downloaded artifact from run `47529797590` and checked:

- `BUILD-INFO.json`: `0.1.0b4`, x64, commit `9d956125...`.
- `PFA-Setup-x64.exe`: present, non-empty.
- `PFA-Windows-x64.zip`: present, non-empty.
- `SHA256SUMS.txt`: all seven listed artifacts matched their SHA-256 values.
- `Update-PFA-Portable.ps1`: present and covered by SHA-256.
- `SBOM.cdx.json`, `PYTHON-DEPENDENCY-LICENSES.md`, `THIRD_PARTY_NOTICES.md`: present and non-empty.
- Python dependency inventory: 64 package rows, no unresolved `NOASSERTION` entries.

## Remaining release procedure

1. Create the Git tag `v0.1.0b4` pointing exactly to `9d956125f91ab690c68d87a08d2d846f4e42d0df`.
2. The existing `.github/workflows/windows-release.yml` triggers on `v*`; it rebuilds from the tag, runs the release license verifier, validates checksums and publishes all eight assets. Do not attach the main-branch artifact manually as a substitute for the tag build.
3. Verify the tag workflow succeeds and the release contains the expected assets.
4. Confirm `website/release.js` now resolves `v0.1.0b4` and links to the setup EXE. No website source change should be required.
5. On a Windows x64 laptop with PFA `v0.1.0b3` installed, use **Help → Check for Updates…**, accept the update, and verify the process restarts with `BUILD-INFO.json` version `0.1.0b4`. Inspect the updater status/log and ensure the old backup remains available.

## Explicit limitations

- The GitHub Actions artifact is built and checksum-verified, but no real user's laptop has been updated or interactively tested by this audit.
- The GitHub connector available in this session supports repository/file commits and read access to releases, but does not expose a tag-creation or workflow-dispatch action. The owner must create the tag in GitHub UI (or locally with Git) to start the release workflow.
- Do not mark the issue resolved until the public release exists and the installed `b3 → b4` transition is verified.
