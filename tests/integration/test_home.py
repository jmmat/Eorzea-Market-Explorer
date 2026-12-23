from unittest.mock import patch
import pytest

def test_home(client, eme_module):
    with patch.object(eme_module, "render_market_page",
                      return_value="Market page") as mock_render:
        
        response = client.get("/")
        
        assert response.status_code == 200
        mock_render.assert_called_once_with()
        
@pytest.mark.parametrize("available", [True, False])
def test_home_rendering(client, eme_module, monkeypatch, available):
    monkeypatch.setattr(
        eme_module, "random_item_available", available
    )

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<!DOCTYPE html>" in html
    assert 'value="Primal"' in html
    assert ('id="random-item-button"' in html) == available
    
def test_home_partial_rendering(client):
    response = client.get("/", headers={"EME-Partial": "1"})
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<!DOCTYPE html>" not in html
    assert 'class="site-header"' not in html
    assert 'class="market-content"' in html
    assert 'class="search-form"' in html