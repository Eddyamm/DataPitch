import os
import sqlite3
import pandas as pd
import requests


API_KEY = os.getenv("fapi_zH1qM9EZMBzFtBdYWCwNop5Q3kCS5bNe")
URL = "https://api.thestatsapi.com/api"

headers={"Authorization": f"Bearer {os.environ[API_KEY]}"},
