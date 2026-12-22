from unittest.mock import patch
from requests.exceptions import Timeout, HTTPError
import pytest


@pytest.fixture
def search_mocks(eme_module):
    with (
        patch.object(eme_module.requests, "get") as mock_api,
        patch.object(eme_module, "get_market_data") as mock_market,
        patch.object(eme_module, "render_market_page",
                     return_value="Market page") as mock_render
    ):
        yield mock_api, mock_market, mock_render
        
@pytest.mark.parametrize("query", [
    {"world": "Primal"},
    {"input-query": "", "world": "Primal"},
    {"input-query": "   ", "world": "Primal"}
])
def test_search_empty(client, search_mocks, query):
    mock_api, mock_market, mock_render = search_mocks

    response = client.get("/search", query_string=query)

    assert response.status_code == 200

    mock_api.assert_not_called()
    mock_market.assert_not_called()
    mock_render.assert_called_once_with(searched_world="Primal")
    
def test_search_timeout(client, search_mocks):
    mock_api, mock_market, mock_render = search_mocks

    mock_api.side_effect = Timeout()

    response = client.get(
        "/search?input-query=darksteel+ore&world=Primal"
    )

    assert response.status_code == 200

    mock_market.assert_not_called()
    mock_render.assert_called_once_with(
        timeout=True,
        searched_item="darksteel ore",
        searched_world="Primal"
    )
    
def test_search_api_error(client, search_mocks):
    mock_api, mock_market, mock_render = search_mocks

    mock_api.return_value.raise_for_status.side_effect = HTTPError()

    response = client.get(
        "/search?input-query=darksteel+ore&world=Primal"
    )

    assert response.status_code == 200

    mock_market.assert_not_called()
    mock_render.assert_called_once_with(
        search_error=True,
        searched_item="darksteel ore",
        searched_world="Primal"
    )
    
def test_search_no_results(client, search_mocks):
    mock_api, mock_market, mock_render = search_mocks

    mock_api.return_value.json.return_value = {
        "results": []
    }

    response = client.get(
        "/search?input-query=darksteel+ore&world=Primal"
    )

    assert response.status_code == 200

    mock_market.assert_not_called()
    mock_render.assert_called_once_with(
        failed_search=True,
        searched_item="Darksteel Ore",
        searched_world="Primal"
    )
    
@pytest.mark.parametrize("searched_item", [
    "darksteel ore",
    " darksteel ore ",
    "darksteel  ore",
    "\t darksteel \t ore \n"
])
def test_search_success(client, search_mocks, searched_item):
    mock_api, mock_market, mock_render = search_mocks

    mock_api.return_value.json.return_value = {
        "results": [
            {"row_id": 5121},
            {"row_id": 5395}
        ]
    }

    mock_market.return_value = {
        "searched_item": "Darksteel Ore",
        "searched_world": "Primal",
        "item_id": 5121
    }

    response = client.get("/search", query_string={
        "input-query": searched_item,
        "world": "Primal"
    })

    assert response.status_code == 200

    mock_api.assert_called_once_with(
        "https://v2.xivapi.com/api/search",
        params={
            "query": 'Name~"darksteel ore"',
            "sheets": ["Item"]
        },
        timeout=10
    )

    mock_market.assert_called_once_with(5121, "Primal")

    mock_render.assert_called_once_with(
        searched_item="Darksteel Ore",
        searched_world="Primal",
        item_id=5121
    )
    
@pytest.mark.parametrize("market_result", [
    {"timeout": True},
    {"search_error": True},
    {"search_error": True, "status_code": 502}
])
def test_search_market_error(client, search_mocks, market_result):
    mock_api, mock_market, mock_render = search_mocks

    mock_api.return_value.json.return_value = {
        "results": [{"row_id": 5121}]
    }

    mock_market.return_value = market_result.copy()

    response = client.get(
        "/search?input-query=darksteel+ore&world=Primal"
    )

    assert response.status_code == 200

    mock_market.assert_called_once_with(5121, "Primal")

    mock_render.assert_called_once_with(
        **market_result,
        searched_item="darksteel ore",
        searched_world="Primal"
    )