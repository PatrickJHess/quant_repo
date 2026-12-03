import sys
import requests
import pandas as pd
from io import BytesIO
from pathlib import Path
from datetime import datetime, date




# 1. Define repo configuration
GITHUB_RAW_BASE_URL = "https://raw.githubusercontent.com/PatrickJHess/Static_Data_Repo/main/UST"

# 2. Environment-Aware Cache Routing with Google Drive
if 'google.colab' in sys.modules:
    from google.colab import drive
    # Mount Google Drive (will prompt for authorization if not already mounted)
    drive.mount('/content/drive')
    # Route cache to persistent Google Drive folder
    DEFAULT_CACHE_DIR = Path("/content/drive/MyDrive/UST")
else:
    # Use standard local directory for Jupyter/VSCode
    DEFAULT_CACHE_DIR = Path.cwd() / "cache" / "UST"

def UST_Data(start_date=date(2025,1,2),end_date=pd.Timestamp.now().date(),
              name='T-Bill', cache_dir=DEFAULT_CACHE_DIR):
    """
    Fetches historical T-Bill data from local Parquet cache or GitHub Static Repo.

    Args:
        start_date (datetime.date): The first date to retrieve prices.
        end_data (datetime.date): Last first date to retrieve prices.
        cache_dir (Path): Local directory to store/retrieve cached Parquet files.

    Returns:
        tuple: (pandas.DataFrame) 
               
        tuple: (str) if the request fails or data is missing.
    """

    def make_date(date_value):
        if not isinstance(date_value, (datetime, date)):
            try:
                date_value = pd.Timestamp(date_value).date()
            except Exception as e:
                print(f"wrong type for date: {e}")
                return None
        else:
            try:
                date_value = date_value.date()
            except AttributeError:
                pass
        return date_value

    # Normalize Dates
    start_date = make_date(start_date)
    end_date= make_date(start_date)
    if not start_date or end_date:
        return "Invalid date format"


    
    if start_date > date.today():
        return "start_date is in the future"
    if start_date>end_date
        return 'start_date>end_date'



    # 3. Standardize Parquet Filename 
    filename = f"{name}.parquet"
    
    # Ensure local cache folder exists
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    file_path = cache_path / filename

    df = None

    # 4. Tier 1: Check Local/Drive Cache First
    if file_path.exists():
        df = pd.read_parquet(file_path)
        df_selected=df.loc[start_date:end_date].copy()
        
    # 5. Tier 2: Fetch from GitHub Static Repo if not in cache
    else:
        github_url = f"{GITHUB_RAW_BASE_URL}/{filename}"
        try:
            # Fetch raw binary data from GitHub
            response = requests.get(github_url, timeout=10)
            response.raise_for_status()
            
            # Read bytes directly into Pandas
            df = pd.read_parquet(BytesIO(response.content))
            df_selected=df.loc[start_date:end_date].copy()
            # Save a copy to Google Drive/Local cache to bypass GitHub next time
            df.to_parquet(file_path, index=False)
            
        except requests.exceptions.HTTPError as e:
            if response.status_code == 404:
                return f"Data for {price_date} not found in GitHub Repo: {filename}", None, None
            return f"HTTP Error fetching from GitHub: {e}", None, None
        except Exception as e:
            return f"Error loading Parquet data: {e}", None, None



    return df_selected



