from playwright.sync_api import expect


def test_homepage(page, live_server):
    page.goto(live_server)

    expect(page).to_have_title("Eorzea Market Explorer")
    
    expect(page.locator('link[rel="icon"]')).to_have_attribute(
        "href", "/static/images/ffxivfavicon.png"
    )
    response = page.request.get(
        f"{live_server}/static/images/ffxivfavicon.png"
    )

    expect(response).to_be_ok()
    
    expect(page.locator("#random-item-button")).to_be_visible()
    
    expect(page.locator("#input-query")).to_be_visible()
    expect(page.locator("#input-query")).to_have_attribute(
        "placeholder", "Search for an item..."
    )
    expect(page.locator("#input-query")).to_have_value("")
    
    expect(page.locator("#world")).to_be_visible()
    expect(page.locator("#submit-button")).to_be_visible()
    
