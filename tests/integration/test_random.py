from unittest.mock import patch

def test_random_unavailable(client, eme_module, monkeypatch):
    monkeypatch.setattr(eme_module, "marketable_item_ids", [])

    with patch.object(eme_module, "get_market_data") as mock_market:
        with patch.object(eme_module, "render_market_page",
                          return_value="Market page") as mock_render:

            response = client.get("/random")

            assert response.status_code == 200
            mock_market.assert_not_called()
            mock_render.assert_called_once_with(random_unavailable=True)


   
def test_random_success(client, eme_module, monkeypatch):
    monkeypatch.setattr(eme_module, "marketable_item_ids", [5121])
    monkeypatch.setattr(eme_module, "WORLDS", ["Primal"])

    market_data = {
        "searched_item": "Darksteel Ore",
        "searched_world": "Primal"
    }

    with patch.object(eme_module, "get_market_data",
                      return_value=market_data) as mock_market:
        with patch.object(eme_module, "render_market_page",
                          return_value="Market page") as mock_render:

            response = client.get("/random")

            assert response.status_code == 200
            mock_market.assert_called_once_with(5121, "Primal")
            mock_render.assert_called_once_with(
                searched_item="Darksteel Ore",
                searched_world="Primal"
            )
 
 
           
def test_random_search_error(client, eme_module, monkeypatch):
    monkeypatch.setattr(eme_module, "marketable_item_ids", [5121])
    monkeypatch.setattr(eme_module, "WORLDS", ["Primal"])

    with patch.object(eme_module, "get_market_data",
                      return_value={"search_error": True}) as mock_market:
        with patch.object(eme_module, "render_market_page",
                          return_value="Market page") as mock_render:

            response = client.get("/random")

            assert response.status_code == 200
            mock_market.assert_called_once_with(5121, "Primal")
            mock_render.assert_called_once_with(
                search_error=True,
                searched_world="Primal"
            )