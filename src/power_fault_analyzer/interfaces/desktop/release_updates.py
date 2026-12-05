"""Discover and apply public portable Windows updates from GitHub Releases.

The desktop application only queries public release metadata.  Installation assets
are downloaded only after the user accepts an update, and every executable update
input is checked against the release's SHA-256 manifest before PowerShell is started.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version

DEFAULT_REPOSITORY = "ValentinoAlvarado/POWER_FAULT_ANALYZER"
DEFAULT_RELEASE_MANIFEST_URL = (
    "https://valentinoalvarado.github.io/POWER_FAULT_ANALYZER/update-manifest.json"
)
_REQUIRED_ASSETS = (
    "PFA-Windows-x64.zip",
    "SHA256SUMS.txt",
    "Update-PFA-Portable.ps1",
)
_DOWNLOAD_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ReleaseUpdate:
    """A published GitHub release containing a complete portable update bundle."""

    tag_name: str
    version: str
    name: str
    html_url: str
    published_at: str
    body: str
    asset_urls: dict[str, str]
    asset_api_urls: dict[str, str] = field(default_factory=dict)
    asset_hashes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DownloadedUpdateBundle:
    """Verified local files required by the portable PowerShell updater."""

    directory: Path
    archive: Path
    checksum_manifest: Path
    updater_script: Path


def load_installation_build_info(
    install_directory: str | Path | None = None,
) -> dict[str, str] | None:
    """Read BUILD-INFO.json from a frozen portable build.

    Development checkouts intentionally return None: they have no isolated
    installation directory and must not offer to replace the user's source tree.
    """
    if install_directory is None:
        if not getattr(sys, "frozen", False):
            return None
        install_directory = Path(sys.executable).resolve().parent

    build_info_path = Path(install_directory) / "BUILD-INFO.json"
    try:
        metadata = json.loads(build_info_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(metadata, dict):
        return None

    version_value = metadata.get("version")
    try:
        if not isinstance(version_value, str) or not version_value.strip():
            return None
        Version(version_value.strip().removeprefix("v"))
    except InvalidVersion:
        return None

    if (
        metadata.get("product") != "POWER_FAULT_ANALYZER"
        or metadata.get("architecture") != "x64"
        or not isinstance(metadata.get("version"), str)
        or not isinstance(metadata.get("git_commit"), str)
        or not metadata["version"].strip()
        or not metadata["git_commit"].strip()
    ):
        return None
    return {
        "version": metadata["version"].strip(),
        "git_commit": metadata["git_commit"].strip(),
        "architecture": "x64",
    }


def _release_from_payload(
    payload: dict,
    *,
    repository: str = DEFAULT_REPOSITORY,
) -> ReleaseUpdate | None:
    if payload.get("draft"):
        return None

    tag_name = str(payload.get("tag_name", "")).strip()
    try:
        version = Version(tag_name.removeprefix("v"))
    except InvalidVersion:
        return None

    trusted_asset_prefix = f"/{repository}/releases/download/"
    assets: dict[str, str] = {}
    asset_api_urls: dict[str, str] = {}
    asset_hashes: dict[str, str] = {}
    for asset in payload.get("assets", ()):
        name = str(asset.get("name", ""))
        url = str(asset.get("browser_download_url", ""))
        try:
            parsed_url = urlsplit(url)
        except ValueError:
            continue
        is_trusted_github_asset = (
            parsed_url.scheme == "https"
            and parsed_url.hostname == "github.com"
            and parsed_url.path.startswith(trusted_asset_prefix)
        )
        if name in _REQUIRED_ASSETS and is_trusted_github_asset:
            assets[name] = url
            asset_id = asset.get("id")
            if isinstance(asset_id, int) and not isinstance(asset_id, bool) and asset_id > 0:
                asset_api_urls[name] = (
                    f"https://api.github.com/repos/{repository}/releases/assets/{asset_id}"
                )
            digest = str(asset.get("digest") or "").strip()
            digest_match = re.fullmatch(r"sha256:([a-fA-F0-9]{64})", digest)
            if digest_match:
                asset_hashes[name] = digest_match.group(1).lower()
    if any(name not in assets for name in _REQUIRED_ASSETS):
        return None

    return ReleaseUpdate(
        tag_name=tag_name,
        version=str(version),
        name=str(payload.get("name") or tag_name),
        html_url=str(payload.get("html_url") or ""),
        published_at=str(payload.get("published_at") or ""),
        body=str(payload.get("body") or ""),
        asset_urls=assets,
        asset_api_urls=asset_api_urls,
        asset_hashes=asset_hashes,
    )


def _release_items_from_document(payload: object) -> list[dict]:
    """Extract release records from the static Pages manifest or REST API response."""
    if isinstance(payload, list):
        releases = payload
    elif isinstance(payload, dict) and payload.get("schema_version") == 1:
        releases = payload.get("releases")
    else:
        raise ValueError("The release manifest has an unsupported format.")

    if not isinstance(releases, list) or not releases:
        raise ValueError("The release manifest contains no published releases.")
    if not all(isinstance(item, dict) for item in releases):
        raise ValueError("The release manifest contains an invalid release record.")
    return releases


def _rate_limit_error_message(error: HTTPError) -> str:
    """Build a useful message for GitHub's unauthenticated REST API quota response."""
    message = (
        "The static update manifest is unavailable and GitHub's public API "
        "rate limit has been exhausted."
    )
    headers = error.headers or {}
    reset_value = headers.get("X-RateLimit-Reset")
    if reset_value:
        try:
            reset_at = datetime.fromtimestamp(int(reset_value), tz=timezone.utc)
            message += f" The API quota resets at {reset_at:%Y-%m-%d %H:%M:%S} UTC."
        except (ValueError, OverflowError, OSError):
            pass
    message += " Try the update check again after the reset."
    return message


def discover_latest_release(
    current_version: str,
    *,
    repository: str = DEFAULT_REPOSITORY,
    timeout: float = 8.0,
    opener: Callable | None = None,
    manifest_url: str = DEFAULT_RELEASE_MANIFEST_URL,
) -> ReleaseUpdate | None:
    """Return the newest compatible published release when it is newer.

    The static GitHub Pages manifest is the primary metadata source, avoiding the
    shared 60-request/hour quota for unauthenticated GitHub REST API clients.
    The REST API remains a fallback for deployments where Pages is not yet available.
    Prereleases are considered; drafts and incomplete releases are ignored.
    """
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Repository must use owner/name format.")
    try:
        installed_version = Version(current_version.removeprefix("v"))
    except InvalidVersion as exc:
        raise ValueError(f"Installed PFA version is invalid: {current_version!r}") from exc

    open_url = opener or urlopen
    manifest_request = Request(
        manifest_url,
        headers={
            "Accept": "application/json",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "User-Agent": "POWER-FAULT-ANALYZER-update-check",
        },
    )
    try:
        with open_url(manifest_request, timeout=timeout) as response:
            manifest_payload = json.loads(response.read().decode("utf-8"))
        release_items = _release_items_from_document(manifest_payload)
    except (OSError, ValueError, TypeError):
        api_request = Request(
            f"https://api.github.com/repos/{repository}/releases?per_page=30",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "POWER-FAULT-ANALYZER-update-check",
            },
        )
        try:
            with open_url(api_request, timeout=timeout) as response:
                api_payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code in {403, 429} and "rate limit" in str(exc).lower():
                raise RuntimeError(_rate_limit_error_message(exc)) from exc
            raise
        release_items = _release_items_from_document(api_payload)

    candidates = [
        release
        for item in release_items
        if (release := _release_from_payload(item, repository=repository)) is not None
    ]
    if not candidates:
        return None
    latest = max(candidates, key=lambda item: Version(item.version))
    if Version(latest.version) <= installed_version:
        return None
    return latest


def _expected_hashes(checksum_manifest: Path) -> dict[str, str]:
    expected: dict[str, str] = {}
    for line in checksum_manifest.read_text(encoding="ascii").splitlines():
        match = re.match(r"^\s*([a-fA-F0-9]{64})\s+\*?(.+?)\s*$", line)
        if match:
            expected[Path(match.group(2)).name] = match.group(1).lower()
    return expected


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(_DOWNLOAD_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_asset(
    url: str,
    destination: Path,
    *,
    timeout: float,
    opener: Callable,
    progress: Callable[[int], None] | None,
    asset_index: int,
    asset_count: int,
    api_url: str | None = None,
    expected_sha256: str | None = None,
) -> None:
    """Download an asset, preferring GitHub's asset API and falling back to its browser URL.

    GitHub's release asset API is the canonical binary-download endpoint. The browser
    URL remains a fallback for proxies/CDNs that return an empty API response.
    Empty and truncated responses are rejected instead of being left as zero-byte files.
    """
    candidates = tuple(dict.fromkeys(candidate for candidate in (api_url, url) if candidate))
    failures: list[str] = []
    for candidate in candidates:
        destination.unlink(missing_ok=True)
        request = Request(
            candidate,
            headers={
                "User-Agent": "POWER-FAULT-ANALYZER-update",
                "Accept": "application/octet-stream",
            },
        )
        try:
            with opener(request, timeout=timeout) as response:
                raw_length = getattr(response, "headers", {}).get("Content-Length")
                total_length = (
                    int(raw_length) if raw_length and raw_length.isdigit() else 0
                )
                downloaded = 0
                with destination.open("wb") as output:
                    while chunk := response.read(_DOWNLOAD_CHUNK_SIZE):
                        output.write(chunk)
                        downloaded += len(chunk)
                        if progress:
                            fraction = downloaded / total_length if total_length else 0.0
                            percent = int(
                                ((asset_index + min(fraction, 1.0)) / asset_count) * 100
                            )
                            progress(min(percent, 99))
            if downloaded == 0:
                raise ValueError("GitHub returned an empty release asset.")
            if total_length and downloaded != total_length:
                raise ValueError(
                    f"GitHub returned a truncated release asset "
                    f"({downloaded} of {total_length} bytes)."
                )
            if expected_sha256:
                actual_sha256 = _sha256(destination)
                if actual_sha256 != expected_sha256:
                    raise ValueError(
                        "Downloaded release asset does not match GitHub's SHA-256 digest."
                    )
            return
        except Exception as exc:  # noqa: BLE001 - retry the alternate official URL.
            failures.append(f"{candidate}: {exc}")
            destination.unlink(missing_ok=True)

    raise OSError(
        "Could not download a complete, non-empty GitHub release asset. "
        + " | ".join(failures)
    )


def download_update_bundle(
    release: ReleaseUpdate,
    *,
    destination: str | Path | None = None,
    timeout: float = 60.0,
    opener: Callable | None = None,
    progress: Callable[[int], None] | None = None,
) -> DownloadedUpdateBundle:
    """Download the release ZIP, checksum manifest and updater; verify both scripts.

    The PowerShell updater repeats the ZIP check immediately before touching the
    installed application. The desktop client also verifies the updater script
    itself, because it is executable code downloaded from the release.
    """
    open_url = opener or urlopen
    owns_directory = destination is None
    directory = (
        Path(tempfile.mkdtemp(prefix="PFA-update-"))
        if owns_directory
        else Path(destination)
    )
    directory.mkdir(parents=True, exist_ok=True)

    archive = directory / "PFA-Windows-x64.zip"
    checksum = directory / "SHA256SUMS.txt"
    updater = directory / "Update-PFA-Portable.ps1"
    targets = (
        ("SHA256SUMS.txt", checksum),
        ("Update-PFA-Portable.ps1", updater),
        ("PFA-Windows-x64.zip", archive),
    )

    try:
        for index, (name, target) in enumerate(targets):
            url = release.asset_urls.get(name)
            if not url:
                raise ValueError(f"Release is missing required asset URL: {name}")
            _download_asset(
                url,
                target,
                timeout=timeout,
                opener=open_url,
                progress=progress,
                asset_index=index,
                asset_count=len(targets),
                api_url=release.asset_api_urls.get(name),
                expected_sha256=release.asset_hashes.get(name),
            )

        expected = _expected_hashes(checksum)
        for name, path in (
            ("PFA-Windows-x64.zip", archive),
            ("Update-PFA-Portable.ps1", updater),
        ):
            expected_hash = expected.get(name)
            if not expected_hash:
                raise ValueError(f"SHA256SUMS.txt has no entry for {name}.")
            actual_hash = _sha256(path)
            if actual_hash != expected_hash:
                raise ValueError(f"SHA-256 mismatch for {name}; update was not started.")

        if progress:
            progress(100)
        return DownloadedUpdateBundle(
            directory=directory,
            archive=archive,
            checksum_manifest=checksum,
            updater_script=updater,
        )
    except Exception:
        if owns_directory:
            shutil.rmtree(directory, ignore_errors=True)
        raise
