"""Download daily Open-Meteo weather into the greenmelon raw volume."""

import datetime as dt
import io
import os
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Protocol

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
VOLUME_ROOT = "/Volumes/greenmelon/raw/files"
LOCATIONS: dict[str, tuple[float, float]] = {"novi_sad": (45.25, 19.85)}
FIRST_DATE = dt.date(2000, 1, 1)
ARCHIVE_LAG_DAYS = 7
HTTP_TIMEOUT_SECONDS = 120


class FileStore(Protocol):
    """Read and write raw files by path."""

    def exists(self, path: str) -> bool:
        """Return whether the store holds a file at the path.

        Args:
            path: The file path to test.

        Returns:
            True when the file exists.
        """
        ...

    def upload(self, path: str, body: bytes) -> None:
        """Write body to the path.

        Args:
            path: The destination file path.
            body: The bytes to write.
        """
        ...


def http_get(url: str) -> bytes:
    """Return the body of a GET request.

    Args:
        url: The URL to request.

    Returns:
        The response body as bytes.
    """
    with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return response.read()


class VolumeFiles:
    """Store raw files in a Unity Catalog volume."""

    def __init__(self, client: WorkspaceClient) -> None:
        """Keep the files API of a Databricks workspace client.

        Args:
            client: The workspace client to use.
        """
        self._files = client.files

    def exists(self, path: str) -> bool:
        """Return whether the volume holds a file at the path.

        Args:
            path: The volume path to test.

        Returns:
            True when the file exists.
        """
        try:
            self._files.get_metadata(path)
        except NotFound:
            return False
        return True

    def upload(self, path: str, body: bytes) -> None:
        """Write body to the path without replacing an existing file.

        Args:
            path: The destination volume path.
            body: The bytes to write.
        """
        self._files.upload(path, io.BytesIO(body), overwrite=False)


def ingest(
    location_name: str,
    latitude: float,
    longitude: float,
    start_date: dt.date,
    end_date: dt.date,
    fetch_date: dt.date,
    volume_root: str,
    fetch: Callable[[str], bytes],
    files: FileStore,
) -> str:
    """Fetch one weather response and upload it unchanged to the volume.

    Args:
        location_name: The file name of the location.
        latitude: Latitude in WGS84 degrees.
        longitude: Longitude in WGS84 degrees.
        start_date: First day of weather to request.
        end_date: Last day of weather to request.
        fetch_date: The download day that names the folder.
        volume_root: The root path of the raw volume.
        fetch: A function that maps a URL to a response body.
        files: A store that holds the raw files.

    Returns:
        The volume path of the file that the function wrote.

    Raises:
        FileExistsError: When the volume already holds this file.
    """
    folder = f"{volume_root}/weather_open_meteo/fetch_date={fetch_date}"
    path = f"{folder}/{location_name}.json"
    if files.exists(path):
        message = f"Raw file exists and stays unchanged: {path}"
        raise FileExistsError(message)
    query = urllib.parse.urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "Europe/Belgrade",
        },
    )
    body = fetch(f"{ARCHIVE_URL}?{query}")
    files.upload(path, body)
    return path


def main() -> None:
    """Download the newest weather for each location into the volume."""
    profile = os.getenv("DATABRICKS_CONFIG_PROFILE", "development")
    client = WorkspaceClient(profile=profile)
    store = VolumeFiles(client)
    today = dt.datetime.now(tz=dt.UTC).date()
    end_date = today - dt.timedelta(days=ARCHIVE_LAG_DAYS)
    for name, (lat, lon) in LOCATIONS.items():
        path = ingest(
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
        print(path)


if __name__ == "__main__":
    main()
