from unittest.mock import Mock, patch, call
from requests.exceptions import Timeout, ConnectionError, HTTPError
import pytest

@pytest.fixture
def market_responses():
    item = Mock()
    item.json.return_value = {
        "fields": {
            "Name": "Darksteel Ore",
            "IsUntradable": False,
            "Icon": {
                "path": "ui/icon/example.tex"
            }
        }
    }

    icon = Mock()
    icon.url = "https://example.test/icon.png"

    market = Mock()
    market.status_code = 200
    market.json.return_value = {
        "recentHistory": [
            {
                "hq": False,
                "timestamp": 1768501800,
                "pricePerUnit": 70,
                "quantity": 99
            }
        ],
        "listings": [
            {
                "hq": False,
                "pricePerUnit": 65
            }
        ],
        "minPrice": 65,
        "averagePrice": 72.456,
        "regularSaleVelocity": 12.346
    }

    return item, icon, market

def test_get_market_data_success(eme_module, market_responses):
    with patch.object(eme_module.requests, "get",
                      side_effect=market_responses) as mock_api:

        result = eme_module.get_market_data(5121, "Primal")

        assert result == {
            "searched_item": "Darksteel Ore",
            "searched_world": "Primal",
            "item_icon_url": "https://example.test/icon.png",
            "item_recent_history": [
                {
                    "hq": "NQ",
                    "timestamp": 1768501800,
                    "pricePerUnit": 70,
                    "quantity": 99
                }
            ],
            "item_current_listings": [
                {
                    "hq": "NQ",
                    "pricePerUnit": 65
                }
            ],
            "item_id": 5121,
            "cheapest_listing": 65,
            "average_sale_price": 72.46,
            "sales_per_day": 12.35
        }

        assert mock_api.call_args_list == [
            call(
                "https://v2.xivapi.com/api/sheet/Item/5121",
                timeout=10
            ),
            call(
                "https://v2.xivapi.com/api/asset",
                params={
                    "path": "ui/icon/example.tex",
                    "format": "png"
                },
                timeout=10
            ),
            call(
                "https://universalis.app/api/v2/Primal/5121",
                params={"entries": 25},
                timeout=10
            )
        ]
        
def test_get_market_data_untradable(eme_module, market_responses):
    item, icon, market = market_responses

    item.json.return_value["fields"]["IsUntradable"] = True

    with patch.object(eme_module.requests, "get",
                      side_effect=[item, icon]) as mock_api:

        result = eme_module.get_market_data(5121, "Primal")

        assert result == {
            "untradable": True,
            "searched_item": "Darksteel Ore",
            "searched_world": "Primal",
            "item_icon_url": "https://example.test/icon.png"
        }

        assert mock_api.call_count == 2
        
@pytest.mark.parametrize("velocity, expected_velocity", [
    (None, "---"),
    (0, 0)
])
def test_get_market_data_empty(eme_module, market_responses,
                               velocity, expected_velocity):
    item, icon, market = market_responses

    market.json.return_value = {
        "recentHistory": [],
        "listings": [],
        "minPrice": None,
        "averagePrice": None,
        "regularSaleVelocity": velocity
    }

    with patch.object(eme_module.requests, "get",
                      side_effect=market_responses):

        result = eme_module.get_market_data(5121, "Primal")

        assert result["item_recent_history"] == []
        assert result["item_current_listings"] == []
        assert result["cheapest_listing"] == "---"
        assert result["average_sale_price"] == "---"
        assert result["sales_per_day"] == expected_velocity
        
@pytest.mark.parametrize("status_code", [429, 502])
def test_get_market_data_api_error(eme_module, market_responses,
                                   status_code):
    item, icon, market = market_responses

    market.status_code = status_code

    with patch.object(eme_module.requests, "get",
                      side_effect=market_responses):

        result = eme_module.get_market_data(5121, "Primal")

        assert result == {
            "search_error": True,
            "status_code": status_code
        }

        market.json.assert_not_called()
        
def test_get_market_data_sheet_error(eme_module, market_responses):
    item, icon, market = market_responses

    item.raise_for_status.side_effect = HTTPError()

    with patch.object(eme_module.requests, "get",
                      side_effect=[item]) as mock_api:

        result = eme_module.get_market_data(5121, "Primal")

        assert result == {"search_error": True}
        mock_api.assert_called_once()
        
@pytest.mark.parametrize("exception, expected_result", [
    (Timeout, {"timeout": True}),
    (ConnectionError, {"search_error": True})
])
@pytest.mark.parametrize("failure_index", [0, 1, 2])
def test_get_market_data_exception(eme_module, market_responses,
                                   exception, expected_result,
                                   failure_index):

    responses = list(market_responses[:failure_index])
    responses.append(exception())

    with patch.object(eme_module.requests, "get",
                      side_effect=responses) as mock_api:

        result = eme_module.get_market_data(5121, "Primal")

        assert result == expected_result
        assert mock_api.call_count == failure_index + 1