# Legacy Windows updater root cause — 2026-12-05

## User-observed state

The installed application reported:
- Installed build: `0.1.0b2`
- Available release: `v0.1.0b5`

After the user accepted the update, the desktop application closed but the updated build did not appear.

## Verified code path

The `v0.1.0b2` desktop client starts PowerShell with:

```python
cwd=str(install_directory)
```

It suppresses PowerShell stdout/stderr and unconditionally schedules the desktop window to close after 350 ms. It does not wait for an updater-ready acknowledgement.

The release updater then performs:

```powershell
Move-Item -LiteralPath $install -Destination $backup -ErrorAction Stop
```

without first changing PowerShell's current working directory. That process was launched with its current directory inside `$install`.

Microsoft documents that PowerShell cannot move a directory when that directory is its current location. The updater therefore fails at the installation-folder swap; the legacy client hides the output and closes, making the failure appear silent.

## Fix prepared for v0.1.0b6

1. The PowerShell updater explicitly changes both its provider location and process current directory to the installation parent before moving the installation folder.
2. New desktop builds launch PowerShell with the installation parent as `cwd`.
3. A regression test asserts that both directory changes precede the installation-folder move.
4. The Pages workflow also responds to published releases and waits for all eight verified release assets before refreshing the static update manifest.

The PowerShell fix is backward-compatible with b2 because it does not require the newer `-StatusPath` argument. It runs inside the updater script downloaded from the new release.

## Verification gate

- Windows CI must pass the Ruff, compile, pytest, desktop acceptance, license and artifact-integrity checks.
- The tagged `v0.1.0b6` workflow must publish all eight assets.
- A real `0.1.0b2 → 0.1.0b6` in-place update must then be tested on the user's Windows installation. Do not close the incident based on CI alone.
