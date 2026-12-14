"""Download the UCI Bike Sharing hourly file (Fanaee-T & Gama, 2013) from a GitHub mirror."""
from pathlib import Path
import urllib.request

URL = ("https://raw.githubusercontent.com/udacity/deep-learning-v2-pytorch/master/"
       "project-bikesharing/Bike-Sharing-Dataset/hour.csv")
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "hour.csv"

if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(URL, OUT)
    n = sum(1 for _ in OUT.open()) - 1
    assert n == 17379, f"unexpected row count {n}"  # the UCI hourly file has 17,379 rows
    print(f"saved {n} rows to {OUT}")
