import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize("data_key, section_selector, button_id", [
    (
        "item_current_listings",
        ".current-listings-section",
        "#expand-listing-results"
    ),
    (
        "item_recent_history",
        ".sale-history-section",
        "#expand-history-results"
    )
])
@pytest.mark.parametrize("result_count", [4, 5, 8])
def test_expand_results(
    page, live_server, mock_market_data,
    data_key, section_selector, button_id, result_count
):
    example = mock_market_data[data_key][0]

    mock_market_data[data_key] = [
        {**example, "pricePerUnit": example["pricePerUnit"] + i}
        for i in range(result_count)
    ]
    
    expected_prices = [
        str(entry["pricePerUnit"])
        for entry in mock_market_data[data_key]
    ]

    page.goto(live_server)
    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect(page.locator(".chart-status")).to_contain_text(
        "Loaded 2 sales for the last 7 days."
    )

    rows = page.locator(f"{section_selector} tbody tr:visible")
    button = page.locator(button_id)

    expect(rows).to_have_count(min(5, result_count))

    if result_count <= 5:
        expect(button).to_have_count(0)
    else:
        expect(rows.locator("td:first-child")).to_have_text(
            expected_prices[:5]
        )
        expect(button).to_be_visible()
        expect(button).to_have_attribute("aria-expanded", "false")
        expect(button).to_have_text("▼ Expand Results")

        button.click()

        expect(rows.locator("td:first-child")).to_have_text(
            expected_prices
        )
        expect(rows).to_have_count(result_count)
        expect(button).to_have_attribute("aria-expanded", "true")
        expect(button).to_have_text("▲ Collapse Results")

        button.click()

        expect(rows.locator("td:first-child")).to_have_text(
            expected_prices[:5]
        )
        expect(rows).to_have_count(5)
        expect(button).to_have_attribute("aria-expanded", "false")
        expect(button).to_have_text("▼ Expand Results")