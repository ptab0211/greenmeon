import datetime as dt

import pytest
from weather_open_meteo import ingest

VOLUME_ROOT = "/Volumes/greenmelon/raw/files"
EXPECTED_PATH = f"{VOLUME_ROOT}/weather_open_meteo/fetch_date=2026-12-05/novi_sad.json"
EXPECTED_URL = (
    "https://archive-api.open-meteo.com/v1/archive"
    "?latitude=45.25&longitude=19.85"
    "&start_date=2000-01-01&end_date=2026-11-28"
    "&daily=temperature_2m_max%2Ctemperature_2m_min%2Cprecipitation_sum"
    "&timezone=Europe%2FBelgrade"
)


class FakeFiles:
    """Records uploads in memory and reports which paths already exist."""

    def __init__(self, existing=()):
        self._existing = set(existing)
        self.uploaded = {}

    def exists(self, path):
        return path in self._existing

    def upload(self, path, body):
        self.uploaded[path] = body
        self._existing.add(path)


def test_ingest_uploads_the_response_unchanged_under_its_fetch_date():
    requested = []

    def fake_fetch(url):
        requested.append(url)
        return b'{"daily": {}}'

    files = FakeFiles()

    path = ingest(
        "novi_sad",
        45.25,
        19.85,
        dt.date(2000, 1, 1),
        dt.date(2026, 11, 28),
        dt.date(2026, 12, 5),
        VOLUME_ROOT,
        fake_fetch,
        files,
    )

    assert path == EXPECTED_PATH
    assert files.uploaded == {EXPECTED_PATH: b'{"daily": {}}'}
    assert requested == [EXPECTED_URL]


def test_ingest_refuses_to_replace_a_raw_file():
    files = FakeFiles(existing=[EXPECTED_PATH])
    requested = []

    with pytest.raises(FileExistsError) as error:
        ingest(
            "novi_sad",
            45.25,
            19.85,
            dt.date(2000, 1, 1),
            dt.date(2026, 11, 28),
            dt.date(2026, 12, 5),
            VOLUME_ROOT,
            lambda url: requested.append(url) or b"second",
            files,
        )

    assert str(error.value) == f"Raw file exists and stays unchanged: {EXPECTED_PATH}"
    assert files.uploaded == {}
    assert requested == []
