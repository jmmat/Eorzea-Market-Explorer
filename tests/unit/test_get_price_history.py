from unittest.mock import Mock, patch, call
from requests.exceptions import Timeout, HTTPError
import pytest


START_TIMESTAMP = 1_800_000_000
SECONDS_PER_DAY = 86400
END_TIMESTAMP = START_TIMESTAMP - 7 * SECONDS_PER_DAY
HISTORY_URL = "https://universalis.app/api/v2/history/Primal/5121"


def make_sale(timestamp):
    return {
        "timestamp": timestamp,
        "pricePerUnit": 70,
        "quantity": 99,
        "hq": False
    }


def make_history_response(entries):
    response = Mock()
    response.json.return_value = {"entries": entries}
    response.request.url = HISTORY_URL

    return response


def expected_request(cursor, limit=3, days=7):
    return call(
        HISTORY_URL,
        params={
            "entriesToReturn": limit,
            "entriesWithin": cursor - (START_TIMESTAMP - days * SECONDS_PER_DAY),
            "entriesUntil": cursor
        },
        timeout=16
    )
    
@pytest.mark.parametrize("days", [7, 365])
@pytest.mark.parametrize("has_sales", [True, False])
def test_price_history_single_page(eme_module, days, has_sales):
    entries = [
        make_sale(START_TIMESTAMP),
        make_sale(START_TIMESTAMP - days * SECONDS_PER_DAY)
    ] if has_sales else []

    with patch.object(eme_module.requests, "get",
                      return_value=make_history_response(entries)) as mock_api:

        result = eme_module.get_price_history(
            5121, "Primal",
            days=days,
            entry_limit=3,
            start_timestamp=START_TIMESTAMP
        )

        assert result == entries
        assert mock_api.call_args_list == [
            expected_request(START_TIMESTAMP, days=days)
        ]
        
def test_price_history_pagination(eme_module):
    newest = make_sale(START_TIMESTAMP - 10)
    next_newest = make_sale(START_TIMESTAMP - 20)
    boundary = make_sale(START_TIMESTAMP - 100)
    additional_boundary = boundary.copy()
    older = make_sale(START_TIMESTAMP - 200)
    oldest = make_sale(END_TIMESTAMP)

    pages = [
        make_history_response([newest, next_newest, boundary]),
        make_history_response([boundary, additional_boundary, older]),
        make_history_response([older, oldest])
    ]

    with patch.object(eme_module.requests, "get",
                      side_effect=pages) as mock_api:

        result = eme_module.get_price_history(
            5121, "Primal",
            entry_limit=3,
            start_timestamp=START_TIMESTAMP
        )

        assert result == [
            newest,
            next_newest,
            boundary,
            additional_boundary,
            older,
            oldest
        ]

        assert mock_api.call_args_list == [
            expected_request(START_TIMESTAMP),
            expected_request(boundary["timestamp"]),
            expected_request(older["timestamp"])
        ]
        
def test_price_history_exact_limit(eme_module):
    entries = [
        make_sale(START_TIMESTAMP - 10),
        make_sale(START_TIMESTAMP - 20),
        make_sale(START_TIMESTAMP - 30)
    ]

    pages = [
        make_history_response(entries),
        make_history_response([entries[-1]])
    ]

    with patch.object(eme_module.requests, "get",
                      side_effect=pages) as mock_api:

        result = eme_module.get_price_history(
            5121, "Primal",
            entry_limit=3,
            start_timestamp=START_TIMESTAMP
        )

        assert result == entries
        assert mock_api.call_count == 2
        
def test_price_history_exact_limit(eme_module):
    entries = [
        make_sale(START_TIMESTAMP - 10),
        make_sale(START_TIMESTAMP - 20),
        make_sale(START_TIMESTAMP - 30)
    ]

    pages = [
        make_history_response(entries),
        make_history_response([entries[-1]])
    ]

    with patch.object(eme_module.requests, "get",
                      side_effect=pages) as mock_api:

        result = eme_module.get_price_history(
            5121, "Primal",
            entry_limit=3,
            start_timestamp=START_TIMESTAMP
        )

        assert result == entries
        assert mock_api.call_count == 2
        
def test_price_history_default_timestamp(eme_module):
    with (
        patch.object(eme_module, "time",
                     return_value=START_TIMESTAMP),
        patch.object(eme_module.requests, "get",
                     return_value=make_history_response([])) as mock_api
    ):
        result = eme_module.get_price_history(5121, "Primal")

        assert result == []
        assert mock_api.call_args_list == [
            expected_request(START_TIMESTAMP, limit=9999)
        ]
        
@pytest.mark.parametrize("invalid_timestamp", [
    END_TIMESTAMP - 1,
    START_TIMESTAMP - 99
])
def test_price_history_unexpected_timestamp(eme_module, invalid_timestamp):
    boundary = START_TIMESTAMP - 100

    pages = [
        make_history_response([
            make_sale(START_TIMESTAMP - 10),
            make_sale(START_TIMESTAMP - 20),
            make_sale(boundary)
        ]),
        make_history_response([make_sale(invalid_timestamp)])
    ]

    with patch.object(eme_module.requests, "get", side_effect=pages):
        with pytest.raises(RuntimeError, match="Unexpected value in pagination"):
            eme_module.get_price_history(
                5121, "Primal",
                entry_limit=3,
                start_timestamp=START_TIMESTAMP
            )

def test_price_history_cursor_stalled(eme_module):
    entries = [
        make_sale(START_TIMESTAMP - 100)
        for _ in range(3)
    ]

    pages = [
        make_history_response(entries),
        make_history_response(entries)
    ]

    with patch.object(eme_module.requests, "get",
                      side_effect=pages) as mock_api:

        with pytest.raises(RuntimeError, match="Price history cursor failed to advance"):
            eme_module.get_price_history(
                5121, "Primal",
                entry_limit=3,
                start_timestamp=START_TIMESTAMP
            )

        assert mock_api.call_count == 2
        
def test_price_history_request_timeout(eme_module):
    with patch.object(eme_module.requests, "get", side_effect=Timeout()):
        with pytest.raises(Timeout):
            eme_module.get_price_history(5121, "Primal")


def test_price_history_http_error(eme_module):
    response = make_history_response([])
    response.raise_for_status.side_effect = HTTPError()

    with patch.object(eme_module.requests, "get", return_value=response):
        with pytest.raises(HTTPError):
            eme_module.get_price_history(5121, "Primal")

    response.json.assert_not_called()