from unittest.mock import patch
from requests.exceptions import Timeout, HTTPError
import pytest

START_TIMESTAMP = 1_797_122_053


@pytest.fixture(autouse=True)
def fixed_time(eme_module):
    with patch.object(eme_module, "time", return_value=START_TIMESTAMP):
        yield

def test_price_history_invalid_period(client, eme_module):
    with patch.object(eme_module, "get_price_history") as mock_history:
        response = client.get("/price-history/Primal/5121?days=15")

        assert response.status_code == 400
        assert response.get_json() == {
            "error": "Invalid time range"
        }

        mock_history.assert_not_called()

def test_price_history_timeout(client, eme_module):
    with patch.object(eme_module, "get_price_history") as mock_history:
        mock_history.side_effect = Timeout()
        
        response = client.get("/price-history/Primal/5121?days=30")
        
        assert response.status_code == 504
        assert response.get_json() == {
            "error": "Request timed out"
        }
        
        mock_history.assert_called_once_with(
            5121, "Primal", 30,
            start_timestamp=START_TIMESTAMP
        )
        
@pytest.mark.parametrize("exception, expected_message", [
    (RuntimeError, "Could not retrieve complete price history"),
    (KeyError, "Invalid price history response"),
    (TypeError, "Invalid price history response"),
    (HTTPError, "Could not retrieve price history")
])
def test_price_history_errors(client, eme_module, exception, expected_message):
    with patch.object(eme_module, "get_price_history") as mock_history:
        mock_history.side_effect = exception()

        response = client.get("/price-history/Primal/5121?days=30")

        assert response.status_code == 502
        assert response.get_json() == {
            "error": expected_message
        }

        mock_history.assert_called_once_with(
            5121, "Primal", 30,
            start_timestamp=START_TIMESTAMP
        )
        
@pytest.mark.parametrize("days", [7, 30, 90, 180, 365])
def test_price_history_success(client, eme_module, days):
    sales = [
        {
            "timestamp": 1797122053,
            "pricePerUnit": 70,
            "quantity": 99,
            "hq": False
        }
    ]

    with patch.object(eme_module, "get_price_history") as mock_history:
        mock_history.return_value = sales

        response = client.get(f"/price-history/Primal/5121?days={days}")

        assert response.status_code == 200
        assert response.get_json() == {
            "sales": sales,
            "transactions_per_day": 0.14,
            "average_sale_price": 70.0
        }

        mock_history.assert_called_once_with(
            5121, "Primal", days,
            start_timestamp=START_TIMESTAMP
        )
        
def test_price_history_statistics(client, eme_module):
    sales = [
        {
            "timestamp": START_TIMESTAMP - 86400,
            "pricePerUnit": 70,
            "quantity": 99,
            "hq": False
        },
        {
            "timestamp": START_TIMESTAMP - 604800,
            "pricePerUnit": 80,
            "quantity": 1,
            "hq": True
        },
        {
            "timestamp": START_TIMESTAMP - 604801,
            "pricePerUnit": 10000,
            "quantity": 99,
            "hq": False
        }
    ]

    with patch.object(eme_module, "get_price_history",
                      return_value=sales):

        response = client.get("/price-history/Primal/5121?days=30")

        assert response.status_code == 200
        assert response.get_json() == {
            "sales": sales,
            "transactions_per_day": 0.29,
            "average_sale_price": 75.0
        }
        
def test_price_history_empty(client, eme_module):
    with patch.object(eme_module, "get_price_history") as mock_history:
        mock_history.return_value = []

        response = client.get("/price-history/Primal/5121?days=30")

        assert response.status_code == 200
        assert response.get_json() == {
            "sales": [],
            "transactions_per_day": 0,
            "average_sale_price": None
        }

        mock_history.assert_called_once_with(
            5121, "Primal", 30,
            start_timestamp=START_TIMESTAMP
        )
        
@pytest.mark.parametrize("query", ["", "?days=abc", "?days="])
def test_price_history_default_period(client, eme_module, query):
    with patch.object(eme_module, "get_price_history") as mock_history:
        mock_history.return_value = []

        response = client.get(f"/price-history/Primal/5121{query}")

        assert response.status_code == 200
        mock_history.assert_called_once_with(
            5121, "Primal", 7,
            start_timestamp=START_TIMESTAMP
        )