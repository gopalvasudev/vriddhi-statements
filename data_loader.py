"""
Data loader for Vriddhi Statement App.

Downloads parquet files from GitHub Releases and loads them into Polars DataFrames.
Uses Streamlit caching to avoid repeated downloads.
"""

import streamlit as st
import polars as pl
import requests
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import tempfile
import os


@dataclass
class ReleaseInfo:
    """Information about a GitHub release."""
    tag_name: str
    published_at: str
    assets: list[dict]


def get_github_token() -> str:
    """Get GitHub token from Streamlit secrets."""
    return st.secrets.get("github_token", "")


def get_github_repo() -> str:
    """Get GitHub repo from Streamlit secrets."""
    return st.secrets.get("github_repo", "gopalvasudev/vriddhi-pipeline")


def get_latest_release(repo: str, token: str) -> Optional[ReleaseInfo]:
    """
    Fetch the latest release from a GitHub repo.

    Args:
        repo: Repository in "owner/repo" format
        token: GitHub personal access token

    Returns:
        ReleaseInfo or None if no releases found
    """
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    response = requests.get(url, headers=headers)
    if response.status_code == 404:
        return None
    response.raise_for_status()

    data = response.json()
    return ReleaseInfo(
        tag_name=data["tag_name"],
        published_at=data["published_at"],
        assets=data.get("assets", []),
    )


def download_asset(api_url: str, token: str, dest_path: Path) -> Path:
    """
    Download a release asset to a local file.

    For private repos, uses the GitHub API URL with authentication.

    Args:
        api_url: API URL for the asset (from asset["url"])
        token: GitHub personal access token
        dest_path: Local path to save the file

    Returns:
        Path to the downloaded file
    """
    headers = {
        "Accept": "application/octet-stream",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    # Follow redirects - GitHub API redirects to a temporary download URL
    response = requests.get(api_url, headers=headers, stream=True, allow_redirects=True)
    response.raise_for_status()

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(dest_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    return dest_path


def download_release_assets(release: ReleaseInfo, token: str, cache_dir: Path) -> dict[str, Path]:
    """
    Download all parquet assets from a release.

    Args:
        release: ReleaseInfo from get_latest_release()
        token: GitHub personal access token
        cache_dir: Directory to cache downloaded files

    Returns:
        Dict mapping filename to local path
    """
    downloaded = {}

    for asset in release.assets:
        name = asset["name"]
        if not name.endswith(".parquet"):
            continue

        # Use tag in path to handle version changes
        dest_path = cache_dir / release.tag_name / name

        # Skip if already downloaded
        if dest_path.exists():
            downloaded[name] = dest_path
            continue

        # Download using API URL (works for private repos)
        # The "url" field is the API endpoint, not browser_download_url
        api_url = asset["url"]
        download_asset(api_url, token, dest_path)
        downloaded[name] = dest_path

    return downloaded


def get_local_data_dir() -> Optional[str]:
    """Get local data directory from Streamlit secrets (for development)."""
    return st.secrets.get("local_data_dir", None)


@st.cache_resource(ttl=3600)  # Cache for 1 hour
def load_dataframes() -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame, str]:
    """
    Load all required DataFrames from GitHub Releases or local directory.

    If local_data_dir is set in secrets, loads from local files.
    Otherwise, downloads from GitHub Releases.

    Uses Streamlit caching to avoid repeated downloads within a session.

    Returns:
        Tuple of (user_df, account_df, account_state_df, transaction_df, release_tag)
    """
    # Check for local data directory (development mode)
    local_dir = get_local_data_dir()
    if local_dir:
        return _load_from_local(Path(local_dir))

    # Production mode: download from GitHub
    return _load_from_github()


def _load_from_local(data_dir: Path) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame, str]:
    """Load DataFrames from local directory."""
    required = {
        "NewDB_User.parquet": data_dir / "NewDB_User.parquet",
        "NewDB_Account.parquet": data_dir / "NewDB_Account.parquet",
        "NewDB_Account_State.parquet": data_dir / "NewDB_Account_State.parquet",
        "NewDB_Transaction.parquet": data_dir / "NewDB_Transaction.parquet",
    }

    # Check all files exist
    missing = [name for name, path in required.items() if not path.exists()]
    if missing:
        raise ValueError(f"Missing required files in {data_dir}: {missing}")

    # Load DataFrames
    user_df = pl.read_parquet(required["NewDB_User.parquet"])
    account_df = pl.read_parquet(required["NewDB_Account.parquet"])
    account_state_df = pl.read_parquet(required["NewDB_Account_State.parquet"])
    transaction_df = pl.read_parquet(required["NewDB_Transaction.parquet"])

    return user_df, account_df, account_state_df, transaction_df, "local"


def _load_from_github() -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame, str]:
    """Load DataFrames from GitHub Releases."""
    token = get_github_token()
    repo = get_github_repo()

    if not token:
        raise ValueError("GitHub token not configured in secrets")

    # Get latest release
    release = get_latest_release(repo, token)
    if release is None:
        raise ValueError(f"No releases found for {repo}")

    # Use temp directory for cache
    cache_dir = Path(tempfile.gettempdir()) / "vriddhi-statements"

    # Download assets
    files = download_release_assets(release, token, cache_dir)

    # Check required files
    required = ["NewDB_User.parquet", "NewDB_Account.parquet",
                "NewDB_Account_State.parquet", "NewDB_Transaction.parquet"]

    missing = [f for f in required if f not in files]
    if missing:
        raise ValueError(f"Missing required files in release: {missing}")

    # Load DataFrames
    user_df = pl.read_parquet(files["NewDB_User.parquet"])
    account_df = pl.read_parquet(files["NewDB_Account.parquet"])
    account_state_df = pl.read_parquet(files["NewDB_Account_State.parquet"])
    transaction_df = pl.read_parquet(files["NewDB_Transaction.parquet"])

    return user_df, account_df, account_state_df, transaction_df, release.tag_name


def get_data_status() -> dict:
    """
    Get status information about the loaded data.

    Returns:
        Dict with release tag and row counts
    """
    try:
        user_df, account_df, account_state_df, transaction_df, release_tag = load_dataframes()
        return {
            "status": "loaded",
            "release": release_tag,
            "users": len(user_df),
            "accounts": len(account_df),
            "account_states": len(account_state_df),
            "transactions": len(transaction_df),
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


def clear_cache():
    """Clear the cached data to force a refresh."""
    load_dataframes.clear()
