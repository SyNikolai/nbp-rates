from datetime import date, timedelta
from itertools import pairwise

import httpx
import pytest

from nbp_pipeline.ingest import chunk_range, fetch_table, ingest_range
from tests.helpers import make_tables

DAY = date(2026, 1, 5)


def mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    ("days_after_start", "expected_chunks"),
    [(0, 1), (31, 1), (185, 2), (186, 3)],  # one day, short range, exactly two chunks, one day over
)
def test_chunk_range_chunk_count(days_after_start, expected_chunks):
    start = date(2026, 1, 1)
    assert len(chunk_range(start, start + timedelta(days=days_after_start))) == expected_chunks


def test_chunk_range_covers_range_without_gaps_or_overlaps():
    chunks = chunk_range(date(2020, 1, 1), date(2026, 10, 21))
    assert chunks[0][0] == date(2020, 1, 1) and chunks[-1][1] == date(2026, 10, 21)
    assert all(
        next_start == previous_end + timedelta(days=1) for (_, previous_end), (next_start, _) in pairwise(chunks)
    )
    assert all((end - start).days < 93 for start, end in chunks)


def test_chunk_range_empty_when_start_after_end():
    assert chunk_range(date(2026, 1, 2), date(2026, 1, 1)) == []


def test_fetch_table_treats_404_as_no_data():
    assert fetch_table(mock_client(lambda request: httpx.Response(404)), DAY, DAY) == []


def test_fetch_table_retries_server_errors_with_backoff():
    responses = iter([httpx.Response(503), httpx.Response(502), httpx.Response(200, json=[])])
    pauses = []
    assert fetch_table(mock_client(lambda request: next(responses)), DAY, DAY, sleep=pauses.append) == []
    assert pauses == [1, 2]


def test_fetch_table_fails_fast_on_client_errors():
    pauses = []
    with pytest.raises(httpx.HTTPStatusError):
        fetch_table(mock_client(lambda request: httpx.Response(400)), DAY, DAY, sleep=pauses.append)
    assert pauses == []


def test_fetch_table_gives_up_after_all_attempts():
    with pytest.raises(httpx.HTTPStatusError):
        fetch_table(mock_client(lambda request: httpx.Response(500)), DAY, DAY, sleep=lambda seconds: None)


def test_ingest_range_is_idempotent(tmp_path):
    requested_paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_paths.append(request.url.path)
        *_, start, end = request.url.path.strip("/").split("/")
        tables = make_tables(date.fromisoformat(start), date.fromisoformat(end))
        return httpx.Response(200, json=tables) if tables else httpx.Response(404)

    client = mock_client(handler)
    assert ingest_range(client, date(2026, 1, 1), date(2026, 4, 30), raw_dir=tmp_path) == date(2026, 4, 30)
    assert ingest_range(client, date(2026, 1, 1), date(2026, 4, 30), raw_dir=tmp_path) is None
    assert len(requested_paths) == 2  # the second run fetched nothing
