import pytest
from playwright.sync_api import expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

def expect_chart_loaded(page, days, sale_count=2):
    expect(page.locator(".chart-status")).to_contain_text(
        f"Loaded {sale_count} sales for the last {days} days."
    )
    
def hover_chart_point(page, dataset_index=0, point_index=0):
    canvas = page.locator("#sale-price-chart")

    position = canvas.evaluate("""
        (canvas, [datasetIndex, pointIndex]) => {
            const chart = Chart.getChart(canvas);
            const point = chart.getDatasetMeta(datasetIndex).data[pointIndex];

            return { x: point.x, y: point.y };
        }
    """, [dataset_index, point_index])

    canvas.hover(position=position)

    page.wait_for_function("""
        ([datasetIndex, pointIndex]) => {
            const tooltip = Chart.getChart("sale-price-chart").tooltip;
            const active = tooltip.getActiveElements();

            return tooltip.opacity > 0 &&
                active.length === 1 &&
                active[0].datasetIndex === datasetIndex &&
                active[0].index === pointIndex;
        }
    """, arg=[dataset_index, point_index])

    return canvas.evaluate("""
        canvas => {
            const tooltip = Chart.getChart(canvas).tooltip;

            return {
                title: tooltip.title,
                lines: tooltip.body.flatMap(body => [
                    ...body.lines,
                    ...body.after
                ])
            };
        }
    """)

@pytest.fixture
def chart_page(page, live_server, mock_market_data):
    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect_chart_loaded(page, 7)

    return page

def test_chart_defaults(chart_page):
    expect(chart_page.locator("#sale-price-chart")).to_be_visible()

    expect(chart_page.locator(".period-button")).to_have_text([
        "7D", "30D", "90D", "180D", "1Y"
    ])

    active_button = chart_page.locator(".period-button.active")

    expect(active_button).to_have_count(1)
    expect(active_button).to_have_attribute("data-days", "7")

    expect(chart_page.locator("#median-toggle")).to_be_checked()
    expect(chart_page.locator("#median-toggle")).to_be_enabled()
    
@pytest.mark.parametrize("days", [7, 30, 90, 180, 365])
def test_chart_period_selection(chart_page, days, mock_market_data):

    if days == 7:
        chart_page.locator('.period-button[data-days="30"]').click()

        expect_chart_loaded(chart_page, 30)

    chart_page.locator(f'.period-button[data-days="{days}"]').click()

    active_button = chart_page.locator(".period-button.active")

    expect(active_button).to_have_count(1)
    expect(active_button).to_have_attribute("data-days", str(days))

    expect_chart_loaded(chart_page, days)
    
    # test that reselecting an already active time period does nothing
    # instead of making unnecessary API calls
    with pytest.raises(PlaywrightTimeoutError, match="waiting for event"):
        with chart_page.expect_request("**/price-history/**", timeout=1000):
            active_button.click()

    expect(active_button).to_have_attribute("data-days", str(days))

    expect_chart_loaded(chart_page, days)
    
    actual_range = chart_page.evaluate("""
        () => {
            const chart = Chart.getChart("sale-price-chart");

            return chart.scales.x.max - chart.scales.x.min;
        }
    """)
    #                            milliseconds per day ↓
    assert actual_range == days * (24 * 60 * 60 * 1000) 
    
    timestamps = [
        sale["timestamp"]
        for sale in mock_market_data["item_recent_history"]
    ]

    first_date, last_date = chart_page.evaluate("""
        timestamps => {
            const dates = timestamps.map(timestamp => new Date(timestamp * 1000));
            const options = {
                month: "short",
                day: "numeric"
            };

            if (dates[0].getFullYear() !== dates[1].getFullYear()) {
                options.year = "numeric";
            }

            return dates.map(date => date.toLocaleDateString("en-US", options));
        }
    """, [min(timestamps), max(timestamps)])

    expected_range = (
        first_date if first_date == last_date
        else f"{first_date} - {last_date}"
    )

    expect(chart_page.locator(".chart-status")).to_contain_text(
        f"Recorded sales: {expected_range}"
    )
    
@pytest.mark.parametrize("view", ["sales", "median"])
def test_chart_tooltip(
    page, live_server, mock_market_data, eme_module, view
):
    sales = eme_module.get_price_history.return_value

    oldest_timestamp = min(sale["timestamp"] for sale in sales)
    latest_timestamp = max(sale["timestamp"] for sale in sales)

    sales.extend([
        {
            "timestamp": oldest_timestamp,
            "pricePerUnit": 100,
            "quantity": 10,
            "hq": False
        },
        {
            "timestamp": oldest_timestamp,
            "pricePerUnit": 400,
            "quantity": 20,
            "hq": False
        }
    ])

    page.goto(live_server)

    page.locator("#input-query").fill("darksteel ore")
    page.locator("#world").select_option("Primal")
    page.locator("#submit-button").click()

    expect_chart_loaded(page, 7, 4)

    toggle = page.locator("#median-toggle")
    toggle.uncheck()

    if view == "sales":
        expected_points = [
            (oldest_timestamp, [
                "Sale Price (Gil): 80",
                "Quantity sold: 50"
            ]),
            (oldest_timestamp, [
                "Sale Price (Gil): 100",
                "Quantity sold: 10"
            ]),
            (oldest_timestamp, [
                "Sale Price (Gil): 400",
                "Quantity sold: 20"
            ]),
            (latest_timestamp, [
                "Sale Price (Gil): 70",
                "Quantity sold: 99"
            ])
        ]
    else:
        toggle.check()

        expected_points = [
            (oldest_timestamp, [
                "Daily Median Price (Gil): 100",
                "Recorded sales: 3",
                "Total quantity sold: 80"
            ]),
            (latest_timestamp, [
                "Daily Median Price (Gil): 70",
                "Recorded sales: 1",
                "Total quantity sold: 99"
            ])
        ]

    point_count = page.evaluate("""
        () => Chart.getChart("sale-price-chart")
            .getDatasetMeta(0).data.length
    """)

    assert point_count == len(expected_points)

    for index, (timestamp, expected_lines) in enumerate(expected_points):
        tooltip = hover_chart_point(page, point_index=index)

        assert tooltip["lines"] == expected_lines

        expected_title = page.evaluate("""
            ([timestamp, view]) => {
                const date = new Date(timestamp * 1000);

                return view === "median"
                    ? date.toLocaleDateString()
                    : date.toLocaleString();
            }
        """, [timestamp, view])

        assert tooltip["title"] == [expected_title]
        
def test_chart_request_failure(chart_page):
    chart_page.route(
        "**/price-history/**",
        lambda route: route.fulfill(status=502)
    )

    button = chart_page.locator('.period-button[data-days="30"]')
    button.click()

    expect(chart_page.locator(".chart-status")).to_have_text(
        "Could not load 30-day price history. "
        "Any visible sales may be from the previous period."
    )

    expect(chart_page.locator("#average-sale-price")).to_have_text("---")
    expect(chart_page.locator("#daily-transactions")).to_have_text("---")

    chart_page.unroute("**/price-history/**")

    button.click()

    expect_chart_loaded(chart_page, 30)

    expect(chart_page.locator("#average-sale-price")).to_have_text("75")
    expect(chart_page.locator("#daily-transactions")).to_have_text("0.29")