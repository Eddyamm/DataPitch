'''
Ccommon.py
Shaed settomgs amd the API Helper used by the download scripts.
Dont run file, other scripts import it.

'''

import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

DATA = Path("/Users/eddyamesquita/Documents/GitHub/DataPitch/Data").parent

load_dotenv()
API_URL = "https://api.thestatsapi.com/api/football"
HEADERS = {"Authorization": f"Bearer {os.getenv('API_KEY')}"}

TEAM_NAME = "Barcelona"
LALIGA = "comp_8814"


"""
Get one page from the API and return the JSON.
IF too many request (=429), wait and try,
"""
def api_get(path, params=None, retries=3):
    for attempt in range(retries):
        r = requests.get(f"{API_URL}/{path}", headers=HEADERS, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()
"""
Get a team's finished mathes, page by page
stop if theres no more. the matches are old
"""
def get_matches(team_id, stop_after=None, older_than=None):
    matches, page = [], 1
    while True:
        data = api_get("matches", {"team_id": team_id, "status": "finished",
                                   "sort": "-utc_date", "per_page": 100, "page": page})
        rows = data["data"]
        matches += rows
        if not rows or page >= data["meta"]["total_pages"]:
            break
        if stop_after and len(matches) >= stop_after:
            break
        if older_than and rows[-1]["utc_date"] < older_than:
            break
        page += 1
        time.sleep(1)
    return matches

