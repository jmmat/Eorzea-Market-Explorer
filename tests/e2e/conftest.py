import pytest
from threading import Thread
from werkzeug.serving import make_server
from unittest.mock import patch
from time import time

@pytest.fixture(scope="session")
def base_url(live_server):
    return live_server

@pytest.fixture(scope="session")
def live_server(eme_module):
    server = make_server("127.0.0.1", 0, eme_module.app)

    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
        
@pytest.fixture
def mock_market_data(eme_module):
    now = int(time())

    sales = [
        {
            "timestamp": now - 86400,
            "pricePerUnit": 70,
            "quantity": 99,
            "hq": False
        },
        {
            "timestamp": now - 172800,
            "pricePerUnit": 80,
            "quantity": 50,
            "hq": False
        }
    ]

    market_data = {
        "searched_item": "Darksteel Ore",
        "searched_world": "Primal",
        "item_id": 5121,
        "item_icon_url": "/static/images/ffxivfavicon.png",
        "cheapest_listing": 65,
        "item_current_listings": [
            {
                "pricePerUnit": 65,
                "quantity": 99,
                "hq": "NQ",
                "retainerName": "Test Seller",
                "worldName": "Leviathan"
            }
        ],
        "item_recent_history": [
            {
                **sale,
                "hq": "NQ",
                "buyerName": f"Test Buyer {index}",
                "worldName": "Leviathan"
            }
            for index, sale in enumerate(sales, start=1)
        ]
    }

    with (
        patch.object(eme_module.requests, "get") as mock_api,
        patch.object(eme_module, "get_market_data") as mock_market,
        patch.object(eme_module, "get_price_history") as mock_history
    ):
        mock_api.return_value.json.return_value = {
            "results": [{"row_id": 5121}]
        }

        mock_market.return_value = market_data
        mock_history.return_value = sales

        yield market_data