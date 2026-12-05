# Release and updater incident — 2026-12-05

## Verified repository state
- Default branch: `main`
- Main HEAD: `4be740dbe64ebd64d2ac5430250e95b5c5732cf5`
- Project version in `pyproject.toml`: `0.1.0b4`
- Latest published GitHub Release inspected: `v0.1.0b3` (published 2026-11-28)
- The v0.1.0b3 release targets commit `462bc3854bf2adf9634947616d4cca95100a9e53`, before the handoff/restart fix.
- PR #4 is merged into main at `4be740dbe64ebd64d2ac5430250e95b5c5732cf5`.
- PR #4's Windows Actions run #103 completed successfully on its exact head: 800 pytest tests, frozen Windows application startup, portable updater acceptance, and successful restart/live-process assertion (documented in PR body).
- Main's Windows release workflow run #105 completed successfully on merge commit `4be740d...` (the run inspected by the GitHub connector).
- No `v0.1.0b4` release was found in Releases at inspection time.

## Root cause / user symptom
An installed copy from release `v0.1.0b3` can discover only published releases, not commits or workflow artifacts. Main is now version `0.1.0b4`, but that version is not discoverable by the installed updater until a GitHub Release tagged `v0.1.0b4` is published with the required assets. Thus updating source on a laptop or pushing code does not update already-installed binaries. The older binary is still the process being launched until a complete new release is published, downloaded, and applied.

PR #4 explicitly describes and fixes a prior race: the GUI used to close shortly after spawning PowerShell, assuming that process creation meant the updater was ready. The merged code introduces a `ready`/`accepted` status handshake, persistent states/logs, and restart/rollback acceptance.

## Critical release workflow contract
`.github/workflows/windows-release.yml` publishes a GitHub Release only on a tag push matching `v*`. A push to `main` or manual workflow_dispatch uploads workflow artifacts only; it does not publish a release. The updater intentionally ignores workflow artifacts and only considers complete published releases.

Before publishing v0.1.0b4:
1. Inspect the latest Windows release run and download its artifact.
2. Verify `PFA-Setup-x64.exe`, `PFA-Windows-x64.zip`, `SHA256SUMS.txt`, `Update-PFA-Portable.ps1`, `BUILD-INFO.json`, SBOM and notices.
3. Confirm the build metadata version is 0.1.0b4 and source commit is the intended main commit.
4. Validate the installer and portable update on a clean Windows x64 machine, including an installed v0.1.0b3 -> v0.1.0b4 in-app update.
5. Complete the exact-version dependency-license review gate for tagged releases.
6. Only then push tag `v0.1.0b4` and verify all expected assets are attached to the published release.
7. Confirm installed app Help → About and BUILD-INFO.json report 0.1.0b4 after update, and ensure updater log/status reports success.

## Do not claim
A successful CI run alone does not prove an update was applied to a user's laptop. At this inspection time there is no published v0.1.0b4 release, and no real user's laptop has been updated or interactively tested by this audit.
