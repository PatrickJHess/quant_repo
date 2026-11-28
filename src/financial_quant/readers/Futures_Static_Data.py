import sys
import requests
import time
import pandas as pd
from io import BytesIO
from pathlib import Path

# 1. Define repo configuration
GITHUB_RAW_BASE_URL = "https://raw.githubusercontent.com/PatrickJHess/Static_Data_Repo/main/Futures"

# 2. Environment-Aware Cache Routing with Google Drive
if 'google.colab' in sys.modules:
    from google.colab import drive
    # Mount Google Drive (will prompt for authorization if not already mounted)
    drive.mount('/content/drive')
    # Route cache to persistent Google Drive folder
    DEFAULT_CACHE_DIR = Path("/content/drive/MyDrive/Futures_Static")
else:
    # Use standard local directory for Jupyter/VSCode
    DEFAULT_CACHE_DIR = Path.cwd() / "cache" / "Futures_Static"

def static_futures_data(
    file_name,
    index_name='Date',
    start_date=None,
    end_date=None,
    cache_dir=DEFAULT_CACHE_DIR,
    force_update=False,
    cache_ttl_hours=24
):
    
    # 3. Standardize Parquet Filename and cache
    filename = f"{file_name}.parquet"
    # Ensure local cache folder exists
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    file_path = cache_path / filename

    # 4. Check how old the cache file is (if it exists)
    is_cache_stale = False
    if file_path.exists():
        # Last modification time number of seconds elapsed since the Unix epoch)
        file_age_seconds = time.time() - file_path.stat().st_mtime

        # Check if ttl is past due
        if file_age_seconds > (cache_ttl_hours * 3600):
            is_cache_stale = True

    # 5. Tier 1: Load Local Cache (If exists, not forced, not stale, and covers required dates)
    is_out_of_bounds = False
    if file_path.exists() and not force_update and not is_cache_stale:
        df = pd.read_parquet(file_path).set_index(index_name)
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        if start_date is not None and df.index.min() > pd.to_datetime(start_date):
            is_out_of_bounds = True
        elif end_date is not None and df.index.max() < pd.to_datetime(end_date):
            is_out_of_bounds = True

import sys
import requests
import time
import pandas as pd
from io import BytesIO
from pathlib import Path

# 1. Define repo configuration
GITHUB_RAW_BASE_URL = "https://raw.githubusercontent.com/PatrickJHess/Static_Data_Repo/main/Futures"

# 2. Environment-Aware Cache Routing with Google Drive
if 'google.colab' in sys.modules:
    from google.colab import drive
    # Mount Google Drive (will prompt for authorization if not already mounted)
    drive.mount('/content/drive')
    # Route cache to persistent Google Drive folder
    DEFAULT_CACHE_DIR = Path("/content/drive/MyDrive/Futures_Static")
else:
    # Use standard local directory for Jupyter/VSCode
    DEFAULT_CACHE_DIR = Path.cwd() / "cache" / "Futures_Static"

def _finalize_df(df, index_name, start_date=None, end_date=None):
    out = df.set_index(index_name)
    if not isinstance(out.index, pd.DatetimeIndex):
        out.index = pd.to_datetime(out.index, format="mixed")
    out = out.sort_index()

    if start_date is not None and end_date is not None:
        return out.loc[start_date:end_date].copy()
    elif start_date is not None:
        return out.loc[start_date:].copy()
    elif end_date is not None:
        return out.loc[:end_date].copy()

    return out


def static_futures_data(
    file_name,
    index_name='Date',
    start_date=None,
    end_date=None,
    cache_dir=DEFAULT_CACHE_DIR,
    force_update=False,
    cache_ttl_hours=24
):
    # 3. Standardize Parquet Filename and cache path
    filename = f"{file_name}.parquet"
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    file_path = cache_path / filename

    # 4. Check cache age if file exists
    is_cache_stale = False
    if file_path.exists():
        file_age_seconds = time.time() - file_path.stat().st_mtime
        if file_age_seconds > (cache_ttl_hours * 3600):
            is_cache_stale = True

    # 5. Tier 1: Load Local Cache if fresh and covers requested date range
    is_out_of_bounds = False
    if file_path.exists() and not force_update and not is_cache_stale:
        cached_raw = pd.read_parquet(file_path)
        prepared_cache = _finalize_df(cached_raw, index_name)

        if start_date is not None and prepared_cache.index.min() > pd.to_datetime(start_date):
            is_out_of_bounds = True
        elif end_date is not None and prepared_cache.index.max() < pd.to_datetime(end_date):
            is_out_of_bounds = True
        else:
            print(f"Loading Parquet data from local cache: {filename}")
            return _finalize_df(cached_raw, index_name, start_date, end_date)

    # 6. Tier 2: Fetch from GitHub when missing, forced, stale, or out of bounds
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
        response.raise_for_status()

        df = pd.read_parquet(BytesIO(response.content))
        df.to_parquet(file_path, index=False)

        return _finalize_df(df, index_name, start_date, end_date)

    except Exception as e:
        print(f"Error loading Parquet data: {e}")
        if file_path.exists():
            print("Falling back to stale local cache due to download error.")
            stale_raw = pd.read_parquet(file_path)
            return _finalize_df(stale_raw, index_name, start_date, end_date)

    return None
