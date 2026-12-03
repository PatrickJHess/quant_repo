import sys
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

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
) -> pd.DataFrame:
    """Fetch historical UST rate data from local/Drive Parquet cache or GitHub repo."""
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

    if file_path.exists():
        df = pd.read_parquet(file_path)
    else:
        github_url = f"{GITHUB_RAW_BASE_URL}/{filename}"
        response = requests.get(github_url, timeout=10)
        if response.status_code == 404:
            raise FileNotFoundError(
                f"Data for {name} ({start_d} to {end_d}) not found in GitHub repo: {filename}"
            )
        response.raise_for_status()

        df = pd.read_parquet(BytesIO(response.content))
        df.to_parquet(file_path)

    if not isinstance(df.index, pd.DatetimeIndex) and "Date" in df.columns:
        df = df.set_index(pd.to_datetime(df["Date"])).sort_index()

    return df.loc[str(start_d) : str(end_d)].copy()
