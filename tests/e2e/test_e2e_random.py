from unittest.mock import patch
from playwright.sync_api import expect


def test_random_item(page, live_server, mock_market_data, eme_module):
    page.goto(live_server)

    with patch.object(
        eme_module.random, "choice",
        side_effect=[5121, "Primal"]
    ):
        page.locator("#random-item-button").click()

        expect(page).to_have_url(f"{live_server}/random")

        expect(page.locator(".search-header")).to_have_text(
            "Darksteel Ore (Primal)"
        )

        expect(page.locator("#world")).to_have_value("Primal")

        expect(page.locator("#sale-price-chart")).to_be_visible()

        expect(page.locator(".chart-status")).to_contain_text(
            "Loaded 2 sales for the last 7 days."
        )