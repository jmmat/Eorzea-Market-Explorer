from flask import Flask, render_template, request, jsonify
from datetime import datetime
from statistics import median
import requests
import random
from time import perf_counter, time


app = Flask(__name__)

marketable_item_ids = []
random_item_available = False
WORLDS = [
    "Leviathan",
    "Primal",
    "Behemoth",
    "Excalibur",
    "Exodus",
    "Famfrit",
    "Hyperion",
    "Lamia",
    "Ultros",
    "Aether",
    "Adamantoise",
    "Cactuar",
    "Faerie",
    "Gilgamesh",
    "Jenova",
    "Midgardsormr",
    "Sargatanas",
    "Siren",
    "Crystal",
    "Balmung",
    "Brynhildr",
    "Coeurl",
    "Diabolos",
    "Goblin",
    "Malboro",
    "Mateus",
    "Zalera",
    "Dynamis",
    "Cuchulainn",
    "Halicarnassus",
    "Kraken",
    "Maduin",
    "Marilith",
    "Rafflesia",
    "Seraph"
    ]

@app.context_processor
def inject_random_item_status():
    return {
        "random_item_available": random_item_available,
        "worlds": WORLDS
    }


def render_market_page(**context):
    """Return a full page for normal visits, or just the market panel for fetch()."""
    partial = request.headers.get("EME-Partial") == "1"
    return render_template("index.html", partial=partial, **context)



try:
    start = perf_counter()
    response = requests.get(
        "https://universalis.app/api/v2/marketable",
        timeout=10
    )
    response.raise_for_status()
    print(f"Request took {perf_counter() - start:.3f} seconds")

    marketable_item_ids = response.json()
    random_item_available = len(marketable_item_ids) > 0

except (requests.RequestException, ValueError) as error:
    print(f"Could not load marketable items: {error}")



def format_hq(entries):
    for entry in entries:
        if entry["hq"]:
            entry["hq"] = "HQ"
        else:
            entry["hq"] = "NQ"

def get_price_history(item_id, world, days=7, entry_limit=9999, start_timestamp=None):
    all_entries = []
    
    if start_timestamp is None:
        start_timestamp = int(time())
        
    end_timestamp = start_timestamp - (days * 24 * 60 * 60) 
    cursor_timestamp = start_timestamp 
    
    while True:
        start = perf_counter()
        
        history_response = requests.get(
            f"https://universalis.app/api/v2/history/{world}/{item_id}",
            params={
                "entriesToReturn": entry_limit,                      # max number of sales to retrieve
                "entriesWithin": cursor_timestamp - end_timestamp,   # how far back in time to retrieve sales in seconds
                "entriesUntil": cursor_timestamp                     # ending point of that time range, defaults to current time
            },
            timeout=16
        )

        print(f"Universalis price history request took {perf_counter() - start:.3f} seconds")
        
        history_response.raise_for_status()
        history_data = history_response.json()
        
        entries = history_data["entries"]
        
        if entries:
            oldest_timestamp = min(sale["timestamp"] for sale in entries)

            print(
                "Oldest recorded sale:",
                datetime.fromtimestamp(oldest_timestamp)
            )
            
            for sale in entries:
                if not end_timestamp <= sale["timestamp"] <= cursor_timestamp:
                    raise RuntimeError(f"Unexpected value in pagination: {sale}")
        
        print(f"Request URL: {history_response.request.url}")
        print(f"Retrieved {len(entries)} sales")
                
        if len(entries) < entry_limit:
            all_entries.extend(entries)
            break
        
        all_entries.extend(
            sale for sale in entries
            if sale["timestamp"] > oldest_timestamp
        )
        
        if oldest_timestamp >= cursor_timestamp:
            raise RuntimeError("Price history cursor failed to advance")
        
        cursor_timestamp = oldest_timestamp

    print(f"Total number of sale entries: {len(all_entries)}")

    return all_entries


def get_market_data(item_id, world):
    try:
        start = perf_counter()
        item_data = requests.get(
            f"https://v2.xivapi.com/api/sheet/Item/{item_id}",
            timeout=10
        )
        print(f"XIVAPI item sheet request took {perf_counter() - start:.3f} seconds")
        item_data.raise_for_status()
        item_data = item_data.json()
        
        start = perf_counter()
        item_icon_url = requests.get(
            "https://v2.xivapi.com/api/asset",
            params={"path": item_data["fields"]["Icon"]["path"], "format": "png"},
            timeout=10
        ).url
        print(f"XIVAPI asset (image) request took {perf_counter() - start:.3f} seconds")
        if item_data["fields"]["IsUntradable"]:
            return {
                "untradable": True,
                "searched_item": item_data["fields"]["Name"],
                "searched_world": world,
                "item_icon_url": item_icon_url,
            }
        start = perf_counter()
        universalis_response = requests.get(
            f"https://universalis.app/api/v2/{world}/{item_id}",
            timeout=10
        )
        print(f"Universalis request took {perf_counter() - start:.3f} seconds")

        if universalis_response.status_code != 200:
            return {
                "search_error": True,
                "status_code": universalis_response.status_code,
            }

        universalis_data = universalis_response.json()

        item_recent_history = universalis_data["recentHistory"]
        item_current_listings = universalis_data["listings"]
        cheapest_listing = universalis_data["minPrice"] if item_current_listings else "---"
        average_sale_price = round(universalis_data["averagePrice"], 2) if item_recent_history else "---"
        sales_per_day = round(universalis_data["regularSaleVelocity"], 2) if universalis_data["regularSaleVelocity"] is not None else "---"
        
        format_hq(item_recent_history)
        format_hq(item_current_listings)

        return {
            "searched_item": item_data["fields"]["Name"],
            "searched_world": world,
            "item_icon_url": item_icon_url,
            "item_recent_history": item_recent_history,
            "item_current_listings": item_current_listings,
            "item_id": item_id,
            "cheapest_listing": cheapest_listing,
            "average_sale_price": average_sale_price,
            "sales_per_day": sales_per_day
        }

    except requests.exceptions.Timeout:
        return {"timeout": True}

    except requests.exceptions.RequestException as error:
        print(f"API request failed: {error}")
        return {"search_error": True}


@app.route("/")
def home():
    return render_market_page()


@app.route("/search")
def search():
    searched_item = " ".join(request.args.get("input-query", "").split())
    searched_world = request.args.get("world", "")

    if not searched_item:
        return render_market_page(
            searched_world=searched_world
        )

    try:
        start = perf_counter()
        response = requests.get(
            "https://v2.xivapi.com/api/search",
            params={
                "query": f'Name~"{searched_item}"',
                "sheets": ["Item"]
            },
            timeout=10
        )
        response.raise_for_status()
        ffxivapi_response_data = response.json()
        print(f"XIVAPI search request took {perf_counter() - start:.3f} seconds")

    except requests.exceptions.Timeout:
        return render_market_page(
            timeout=True,
            searched_item=searched_item,
            searched_world=searched_world
        )

    except requests.exceptions.RequestException as error:
        print(f"XIVAPI search failed: {error}")
        return render_market_page(
            search_error=True,
            searched_item=searched_item,
            searched_world=searched_world
        )

    if not ffxivapi_response_data["results"]:
        return render_market_page(
            failed_search=True,
            searched_item=searched_item.title(),
            searched_world=searched_world
        )

    item_id = ffxivapi_response_data["results"][0]["row_id"]

    result = get_market_data(item_id, searched_world)
    
    result.setdefault("searched_item", searched_item)
    result.setdefault("searched_world", searched_world)

    return render_market_page(**result)


@app.route("/expand-results")
def expand_results():
    searched_item_id = request.args["item_id"]
    searched_world = request.args["world"]

    try:
        start = perf_counter()

        response = requests.get(
            f"https://universalis.app/api/v2/{searched_world}/{searched_item_id}",
            params={"entries": 20},
            timeout=10
        )

        print(f"Universalis request took {perf_counter() - start:.3f} seconds")

        if response.status_code != 200:
            print(f"Expanded history request failed: {response.status_code}")

            return jsonify({
                "error": f"Unable to retrieve results. Status {response.status_code}.",
                "status_code": response.status_code
            }), 502

        expanded_search = response.json()
        recent_history = expanded_search["recentHistory"]

        if not isinstance(recent_history, list):
            raise TypeError("recentHistory must be a list")

        format_hq(recent_history)

        return jsonify(expanded_search)

    except requests.exceptions.Timeout as error:
        print(f"Expanded history request timed out: {error}")

        return jsonify({
            "error": "Server timed out. Try again in a moment."
        }), 504

    except (requests.exceptions.JSONDecodeError, KeyError, TypeError) as error:
        print(f"Unexpected expanded history data: {error}")

        return jsonify({
            "error": "Invalid sale history response."
        }), 502

    except requests.exceptions.RequestException as error:
        print(f"Expanded history request failed: {error}")

        return jsonify({
            "error": "Could not retrieve sale history."
        }), 502

@app.route("/random")
def random_item():
    if not marketable_item_ids:
        return render_market_page(random_unavailable=True)

    random_item_id = random.choice(marketable_item_ids)
    random_world = random.choice(WORLDS)

    result = get_market_data(random_item_id, random_world)
    result.setdefault("searched_world", random_world)

    return render_market_page(**result)


@app.route("/price-history/<world>/<int:item_id>")
def price_history(world, item_id):
    try:
        days = request.args.get("days", default=7, type=int)

        if days not in (7, 30, 90, 180, 365):
            return jsonify({"error": "Invalid time range"}), 400
        
        history = get_price_history(item_id, world, days)
        return jsonify(history)

    except requests.exceptions.Timeout as error:
        print(f"Price history request timed out: {error}")
        return jsonify({"error": "Request timed out"}), 504

    except requests.exceptions.RequestException as error:
        print(f"Price history request failed: {error}")
        return jsonify({"error": "Could not retrieve price history"}), 502

    except (KeyError, TypeError) as error:
        print(f"Unexpected price history data: {error}")
        return jsonify({"error": "Invalid price history response"}), 502
    
    except RuntimeError as error:
        print(f"Price history pagination failed: {error}")

        return jsonify({
            "error": "Could not retrieve complete price history"
        }), 502

if __name__ == "__main__":
    app.run()