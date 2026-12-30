from playwright.sync_api import expect


def test_homepage(page, live_server):
    page.goto(live_server)

    expect(page).to_have_title("Eorzea Market Explorer")
    expect(page.locator("#input-query")).to_be_visible()
    expect(page.locator("#world")).to_be_visible()
    expect(page.locator("#submit-button")).to_be_visible()
    expect(page.locator("#random-item-button")).to_be_visible()
    
