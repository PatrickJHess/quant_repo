import sys
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
import time
import pandas as pd
import requests

GITHUB_RAW_BASE_URL = (
    "https://raw.githubusercontent.com/PatrickJHess/Static_Data_Repo/main/UST"
)


def get_default_cache_dir() -> Path:
    if "google.colab" in sys.modules:
        from google.colab import drive

        drive.mount("/content/drive", force_remount=False)
        return Path("/content/drive/MyDrive/UST")
    return Path.cwd() / "cache" / "UST"


def _make_date(date_value) -> date | None:
    if isinstance(date_value, datetime):
        return date_value.date()
    if isinstance(date_value, date):
        return date_value
    try:
        return pd.Timestamp(date_value).date()
    except Exception as e:
        print(f"wrong type for date: {e}")
        return None


def UST_Data(
    start_date=date(2025, 1, 2),
    end_date=None,
    name: str = "Daily_T_Bills",
    cache_dir: Path | None = None,
    cache_ttl_hours: float = 168,
    force_update: bool = False,
) -> pd.DataFrame:
    """Fetch historical U.S. Treasury rate data from local/Drive cache or GitHub.

    Checks a local or Google Drive Parquet cache first and falls back to
    downloading the dataset from ``GITHUB_RAW_BASE_URL`` when the file is
    missing, ``force_update`` is true, the cache exceeds ``cache_ttl_hours``,
    or the requested date range falls outside cached dates. If a network fetch
    fails while an existing cached file is available, the function falls back
    to the cached data.

    Args:
        start_date: Inclusive start date for filtering returned rows. Accepts a
            ``date``, ``datetime``, or value parseable by ``pd.Timestamp``.
            Defaults to ``date(2025, 1, 2)``.
        end_date: Inclusive end date for filtering returned rows. Defaults to
            today's date when ``None``.
        name: Base filename (without ``.parquet`` extension) in the cache
            directory and GitHub repository. Defaults to ``"Daily_T_Bills"``.
        cache_dir: Directory where Parquet cache files are stored. Defaults to
            the result of :func:`get_default_cache_dir`.
        cache_ttl_hours: Maximum age of the cached file in hours based on
            modification time before triggering a refresh. Defaults to ``24``.
        force_update: If ``True``, bypasses TTL and date-bounds checks and
            attempts a fresh download from GitHub. Defaults to ``False``.

    Returns:
        A copy of the DataFrame indexed by sorted ``DatetimeIndex`` and sliced
        inclusively from ``start_date`` to ``end_date``.

    Raises:
        ValueError: If ``start_date`` or ``end_date`` cannot be parsed,
            ``start_date`` is in the future, or ``start_date`` is after
            ``end_date``.
        FileNotFoundError: If ``name.parquet`` returns HTTP 404 from GitHub
            and no usable fallback data is available.
        requests.HTTPError: If GitHub returns a non-404 error status and no
            fallback cache is available.
        requests.RequestException: If network requests time out or fail and no
            fallback cache is available.
    """
    if end_date is None:
        end_date = pd.Timestamp.now().date()

    start_d = _make_date(start_date)
    end_d = _make_date(end_date)

    if not start_d or not end_d:
        raise ValueError("Invalid date format for start_date or end_date.")
    if start_d > date.today():
        raise ValueError("start_date is in the future.")
    if start_d > end_d:
        raise ValueError("start_date must be on or before end_date.")

    target_cache_dir = (
        Path(cache_dir) if cache_dir is not None else get_default_cache_dir()
    )
    target_cache_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{name}.parquet"
    file_path = target_cache_dir / filename

    df = None
    is_cache_stale = False
    is_out_of_bounds = False

    if file_path.exists():
        age_hours = (time.time() - file_path.stat().st_mtime) / 3600
        is_cache_stale = age_hours > cache_ttl_hours

        cached_df = pd.read_parquet(file_path)
        if not isinstance(cached_df.index, pd.DatetimeIndex) and "Date" in cached_df.columns:
            cached_df = cached_df.set_index(pd.to_datetime(cached_df["Date"])).sort_index()
        elif isinstance(cached_df.index, pd.DatetimeIndex):
            cached_df = cached_df.sort_index()

        if not cached_df.empty:
            min_cached_date = cached_df.index.min().date()
            max_cached_date = cached_df.index.max().date()
            is_out_of_bounds = (start_d < min_cached_date) or (end_d > max_cached_date)

        if not (force_update or is_cache_stale or is_out_of_bounds):
            df = cached_df
        else:
            df = cached_df  # Keep fallback copy in case network fetch fails

    needs_fetch = df is None or force_update or is_cache_stale or is_out_of_bounds

    if needs_fetch:
        if force_update:
            reason = "Force update requested"
        elif is_cache_stale:
            reason = f"Cache older than {cache_ttl_hours} hours"
        elif is_out_of_bounds:
            reason = "Requested dates outside local cache range"
        else:
            reason = "Not found in cache"

        print(f"Fetching Parquet data from GitHub ({reason}): {filename}")
        github_url = f"{GITHUB_RAW_BASE_URL}/{filename}"
        try:
            response = requests.get(github_url, timeout=10)
            if response.status_code == 404:
                raise FileNotFoundError(
                    f"Data for {name} ({start_d} to {end_d}) not found in GitHub repo: {filename}"
                )
            response.raise_for_status()

            df = pd.read_parquet(BytesIO(response.content))
            df.to_parquet(file_path)
        except Exception as e:
            if file_path.exists() and df is not None:
                print(f"GitHub fetch failed ({e}); falling back to existing cache.")
            else:
                raise

    if not isinstance(df.index, pd.DatetimeIndex) and "Date" in df.columns:
        df = df.set_index(pd.to_datetime(df["Date"])).sort_index()
    elif isinstance(df.index, pd.DatetimeIndex):
        df = df.sort_index()

    return df.loc[str(start_d) : str(end_d)].copy()
