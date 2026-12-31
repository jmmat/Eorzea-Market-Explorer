from playwright.sync_api import expect
from unittest.mock import patch
from requests.exceptions import Timeout, HTTPError
import pytest
import re

@pytest.mark.parametrize("submit_method", ["click", "enter"])
def test_search_success(page, live_server, mock_market_data, submit_method):
    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    
    if submit_method == "click":
        page.locator("#submit-button").click()
    else:
        page.locator("#input-query").press("Enter")

    expect(page.locator(".search-header")).to_have_text(
        "Darksteel Ore (Primal)"
    )

    expect(page.locator("#world")).to_have_value("Primal")

    expect(page.locator("#cheapest-listing")).to_have_text("65")     #  65
    expect(page.locator("#average-sale-price")).to_have_text("75")   #  (70 + 80) / 2
    expect(page.locator("#daily-transactions")).to_have_text("0.29") #  2 / 7

    listing_rows = page.locator(".current-listings-section tbody tr:visible")

    expect(listing_rows).to_have_count(1)

    expect(listing_rows.nth(0).locator("td")).to_have_text([
        "65",
        "99",
        "NQ",
        "Test Seller",
        "Leviathan"
    ])
    
    history_rows = page.locator("#sale-history-body tr:visible")

    expect(history_rows).to_have_count(2)

    date_pattern = re.compile(
        r"^\d{2}/\d{2}/\d{4},\s+\d{1,2}:\d{2}\s+[AP]M$"
    )

    expect(history_rows.nth(0).locator("td")).to_have_text([
        "70",
        "99",
        "NQ",
        date_pattern,
        "Test Buyer 1",
        "Leviathan"
    ])

    expect(history_rows.nth(1).locator("td")).to_have_text([
        "80",
        "50",
        "NQ",
        date_pattern,
        "Test Buyer 2",
        "Leviathan"
    ])

    expect(page.locator("#sale-price-chart")).to_be_visible()

    expect(page.locator(".chart-status")).to_contain_text(
        "Loaded 2 sales for the last 7 days."
    )
    
def test_search_default_world(page, live_server, mock_market_data):
    mock_market_data["searched_world"] = "Leviathan"

    page.goto(live_server)

    expect(page.locator("#world")).to_have_value("Leviathan")

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#submit-button").click()

    expect(page).to_have_url(
        f"{live_server}/search?input-query=darksteel+ore&world=Leviathan"
    )

    expect(page.locator(".search-header")).to_have_text(
        "Darksteel Ore (Leviathan)"
    )

    expect(page.locator(".chart-status")).to_contain_text(
        "Loaded 2 sales for the last 7 days."
    )
    
@pytest.mark.parametrize("search_text", ["", "   "])
def test_search_empty(
    page, live_server, mock_market_data, search_text
):
    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect(page.locator(".chart-status")).to_contain_text(
        "Loaded 2 sales for the last 7 days."
    )

    page.locator("#input-query").fill(search_text)
    page.locator("#submit-button").click()

    expect(page.locator(".item-data-section")).not_to_be_visible()

    expect(page.locator("#world")).to_have_value("Primal")
    expect(page.locator("#input-query")).to_have_value("")
    
@pytest.mark.parametrize("no_listings, no_history", [
    (True, False),
    (False, True),
    (True, True)
])
def test_search_empty_market(
    page, live_server, mock_market_data, eme_module,
    no_listings, no_history
):
    if no_listings:
        mock_market_data["item_current_listings"] = []
        mock_market_data["cheapest_listing"] = "---"

    if no_history:
        mock_market_data["item_recent_history"] = []
        eme_module.get_price_history.return_value = []

    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect(page.locator(".search-header")).to_have_text(
        "Darksteel Ore (Primal)"
    )

    if no_listings:
        expect(page.locator("#cheapest-listing")).to_have_text("---")

        expect(page.locator(".current-listings-section")).to_contain_text(
            "No current listings found."
        )
    else:
        expect(page.locator(".current-listings-section table")).to_be_visible()

    if no_history:
        expect(page.locator(".sale-history-section")).to_contain_text(
            "No recent sale history found."
        )

        expect(page.locator(".chart-status")).to_have_text(
            "No recorded sales in the last 7 days."
        )

        expect(page.locator("#average-sale-price")).to_have_text("---")
        expect(page.locator("#daily-transactions")).to_have_text("0")
    else:
        expect(page.locator(".sale-history-section table")).to_be_visible()

        expect(page.locator(".chart-status")).to_contain_text(
            "Loaded 2 sales for the last 7 days."
        )

    expect(page.locator("#sale-price-chart")).to_be_visible()
    
@pytest.mark.parametrize("exception, expected_message, expected_input", [
    (
        None,
        "Couldn't find any results for: Test Item",
        "Test Item"
    ),
    (
        Timeout,
        "Search timed out, try again in a second",
        "test item"
    ),
    (
        HTTPError,
        "There was an error. Try again in a moment.",
        "test item"
    )
])
def test_search_failure(
    page, live_server, eme_module,
    exception, expected_message, expected_input
):
    with patch.object(eme_module.requests, "get") as mock_api:

        mock_api.return_value.json.return_value = {"results": []}

        if exception is not None:
            mock_api.side_effect = exception()

        page.goto(live_server)

        page.locator("#input-query").fill("test item")
        page.locator("#world").select_option("Primal")
        page.locator("#submit-button").click()

        expect(page.locator(".search-header")).to_have_text(
            expected_message
        )

        expect(page.locator("#world")).to_have_value("Primal")
        expect(page.locator("#input-query")).to_have_value(expected_input)
        expect(page.locator("#sale-price-chart")).not_to_be_visible()
        
@pytest.mark.parametrize("market_result, expected_message, expected_input", [
    (
        {
            "untradable": True,
            "searched_item": "Umbral Rock",
            "item_icon_url": "/static/images/ffxivfavicon.png"
        },
        "Umbral Rock is untradable on the market.",
        ""
    ),
    (
        {
            "search_error": True,
            "status_code": 502
        },
        "There was an error. Code: 502. Try again in a moment.",
        "test item"
    )
])
def test_search_market_failure(
    page, live_server, eme_module,
    market_result, expected_message, expected_input
):
    with (
        patch.object(eme_module.requests, "get") as mock_api,
        patch.object(eme_module, "get_market_data") as mock_market
    ):
        mock_api.return_value.json.return_value = {
            "results": [{"row_id": 5121}]
        }

        mock_market.return_value = market_result.copy()

        page.goto(live_server)

        page.locator("#input-query").fill("test item")
        page.locator("#world").select_option("Primal")
        page.locator("#submit-button").click()

        expect(page.locator(".search-header")).to_have_text(
            expected_message
        )

        expect(page.locator("#world")).to_have_value("Primal")
        expect(page.locator("#input-query")).to_have_value(expected_input)
        expect(page.locator("#sale-price-chart")).not_to_be_visible()
        
        if market_result.get("untradable"):
            image = page.locator(".search-result-summary .item-icon")

            expect(image).to_be_visible()
            expect(image).to_have_attribute("src", market_result["item_icon_url"])
            expect(image).to_have_attribute("alt", market_result["searched_item"])
            
            expect(image).to_have_js_property("complete", True)
            assert image.evaluate("img => img.naturalWidth") > 0
            
@pytest.mark.parametrize("failure", ["connection", "http_error"])
def test_search_request_failure(page, live_server, failure):
    def intercept_search(route):
        if failure == "connection":
            route.abort()
        else:
            route.fulfill(
                status=503,
                body="Service unavailable"
            )

    page.goto(live_server)

    page.route("**/search?*", intercept_search)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect(page.locator(".request-status")).to_have_text(
        "Couldn't load the results. Please try again."
    )

    expect(page.locator("#input-query")).to_have_value("darksteel ore")
    expect(page.locator("#world")).to_have_value("Primal")
    expect(page.locator("#submit-button")).to_be_enabled()
    expect(page.locator(".item-data-section")).not_to_be_visible()