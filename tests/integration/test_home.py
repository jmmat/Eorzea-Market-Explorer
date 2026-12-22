from unittest.mock import patch

def test_home(client, eme_module):
    with patch.object(eme_module, "render_market_page",
                      return_value="Market page") as mock_render:
        
        response = client.get("/")
        
        assert response.status_code == 200
        mock_render.assert_called_once_with()