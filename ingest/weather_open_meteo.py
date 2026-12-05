"""Download daily Open-Meteo weather into the greenmelon raw volume."""

import datetime as dt
import io
import os
import urllib.parse
import urllib.request

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
VOLUME_ROOT = "/Volumes/greenmelon/raw/files"
LOCATIONS = {"novi_sad": (45.25, 19.85)}
FIRST_DATE = dt.date(2000, 1, 1)
ARCHIVE_LAG_DAYS = 7


def http_get(url):
    """Return the body of a GET request."""
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


class VolumeFiles:
    """Store raw files in a Unity Catalog volume."""

    def __init__(self, client):
        self._files = client.files

    def exists(self, path):
        """Return True when the volume holds the file at path."""
        try:
            self._files.get_metadata(path)
            return True
        except NotFound:
            return False

    def upload(self, path, body):
        """Upload body to path without replacing an existing file."""
        self._files.upload(path, io.BytesIO(body), overwrite=False)


def ingest(
    location_name,
    latitude,
    longitude,
    start_date,
    end_date,
    fetch_date,
    volume_root,
    fetch,
    files,
):
    """Fetch one weather response and upload it unchanged to the volume."""
    path = (
        f"{volume_root}/weather_open_meteo/fetch_date={fetch_date}/{location_name}.json"
    )
    if files.exists(path):
        raise FileExistsError(f"Raw file exists and stays unchanged: {path}")
    query = urllib.parse.urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "Europe/Belgrade",
        }
    )
    body = fetch(f"{ARCHIVE_URL}?{query}")
    files.upload(path, body)
    return path


def main():
    client = WorkspaceClient(
        profile=os.getenv("DATABRICKS_CONFIG_PROFILE", "development")
    )
    store = VolumeFiles(client)
    today = dt.date.today()
    for name, (lat, lon) in LOCATIONS.items():
        end_date = today - dt.timedelta(days=ARCHIVE_LAG_DAYS)
        print(
            ingest(
                name,
                lat,
                lon,
                FIRST_DATE,
                end_date,
                today,
                VOLUME_ROOT,
                http_get,
                store,
            )
        )


if __name__ == "__main__":
    main()
