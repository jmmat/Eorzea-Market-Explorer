from playwright.sync_api import expect


def test_search_success(page, live_server, mock_market_data):
    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect(page.locator(".search-header")).to_have_text(
        "Darksteel Ore (Primal)"
    )

    expect(page.locator("#world")).to_have_value("Primal")

    expect(page.locator(".current-listings-section")).to_contain_text(
        "Test Seller"
    )

    expect(page.locator("#sale-history-body")).to_contain_text(
        "Test Buyer"
    )

    expect(page.locator("#sale-price-chart")).to_be_visible()

    expect(page.locator(".chart-status")).to_contain_text(
        "Loaded 2 sales for the last 7 days."
    )