from unittest.mock import patch
from requests.exceptions import Timeout
import pytest

def test_expand_results_timeout(client, eme_module):
    with patch.object(eme_module.requests, "get") as mock_api:
        mock_api.side_effect = Timeout()
        
        response = client.get("/expand-results?item_id=5121&world=Primal")
        
        assert response.status_code == 504
        assert response.get_json() == {"timeout": True}
    
@pytest.mark.parametrize("status_code", [404, 429, 502])
def test_expand_results_api_error(client, eme_module, status_code):
    with patch.object(eme_module.requests, "get") as mock_api:
        mock_api.return_value.status_code = status_code

        response = client.get(
            "/expand-results?item_id=5121&world=Primal"
        )

        assert response.status_code == 502
        assert response.get_json() == {
            "error": True,
            "status_code": status_code
        }

        mock_api.return_value.json.assert_not_called()
        
def test_expand_results_success(client, eme_module):
    with patch.object(eme_module.requests, "get") as mock_api:
        mock_api.return_value.status_code = 200
        mock_api.return_value.json.return_value = {
            "recentHistory": [
                {
                    "pricePerUnit": 70,
                    "quantity": 99,
                    "hq": True,
                    "timestamp": 1768501800
                }
            ]
        }

        response = client.get(
            "/expand-results?item_id=5121&world=Primal"
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "recentHistory": [
                {
                    "pricePerUnit": 70,
                    "quantity": 99,
                    "hq": "HQ",
                    "timestamp": "01/15/2026  01:30 PM"
                }
            ]
        }

        mock_api.assert_called_once_with(
            "https://universalis.app/api/v2/Primal/5121",
            params={"entries": 20},
            timeout=10
        )
        
def test_expand_results_empty(client, eme_module):
    with patch.object(eme_module.requests, "get") as mock_api:
        mock_api.return_value.status_code = 200
        mock_api.return_value.json.return_value = {
            "recentHistory": []
        }

        response = client.get(
            "/expand-results?item_id=5121&world=Primal"
        )

        assert response.status_code == 200
        assert response.get_json() == {"recentHistory": []}
        
@pytest.mark.parametrize("query", [
    "",
    "?item_id=5121",
    "?world=Primal"
])
def test_expand_results_missing_parameters(client, eme_module, query):
    with patch.object(eme_module.requests, "get") as mock_api:
        response = client.get(f"/expand-results{query}")

        assert response.status_code == 400
        mock_api.assert_not_called()