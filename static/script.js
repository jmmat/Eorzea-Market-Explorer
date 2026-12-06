/*
 * Fetches and updates market content dynamically without
 * reloading the entire webpage.
 */

// Keep the page's static elements alive while
// search and random results are requested from Flask.
const marketSelector = ".market-content";
let activeMarketRequest = null;
let activePriceHistoryRequest = null;
const priceHistoryPeriods = [7, 30, 90, 180, 365];
const priceHistoryStorageKey = "emePriceHistoryDays";
let selectedPriceHistoryDays = getSavedPriceHistoryDays();
let loadedPriceHistoryDays = null;

function getSavedPriceHistoryDays(){
    try {
        const savedPriceHistoryPeriod = Number(
            sessionStorage.getItem(priceHistoryStorageKey) // browser variable to persist after refresh
        );

        if(priceHistoryPeriods.includes(savedPriceHistoryPeriod)) {
            return savedPriceHistoryPeriod;
        }
    } catch (error) {
        // if unavailable, default to 7
        console.warn("Could not retrieve saved price history period:", error);
    }

    return 7;
}

// Manually save the market panel so the Back button can restore it without a reload.
const initialMarket = document.querySelector(marketSelector);
if (initialMarket) {
    history.replaceState(
        { ...history.state, emeMarketHtml: initialMarket.outerHTML },
        "",
        window.location.href
    );
}

function setMarketLoading(loading, message = "") {
    const market = document.querySelector(marketSelector);
    const status = market?.querySelector(".request-status"); // ?. is optional chaining, prevents error if value isn't assigned
    const submitButton = market?.querySelector("#submit-button");
    const randomButton = document.getElementById("random-item-button");

    if (market) {
        market.setAttribute("aria-busy", String(loading));
    }
    if (status) {
        status.textContent = message;
    }
    if (submitButton) {
        submitButton.disabled = loading;
    }
    if (randomButton) {
        randomButton.disabled = loading;
    }
}

function marketNodeFromHtml(html) {
    const page = new DOMParser().parseFromString(html, "text/html");
    const market = page.querySelector(marketSelector);
    if (!market) {
        throw new Error("The server did not return the market content.");
    }
    return market;
}

// Avoids recreating the entire page, preserving the header, background, and other static elements
function replaceMarket(market) {
    const currentMarket = document.querySelector(marketSelector);
    if (!currentMarket) {
        throw new Error("The current market content is missing.");
    }

    window.Chart.getChart("sale-price-chart")?.destroy();

    currentMarket.replaceWith(market); 
    initPriceChart();
    loadPriceHistory();
}

async function loadMarket(url, addHistory = true) {
    if (activeMarketRequest) {
        activeMarketRequest.abort();
    }

    const controller = new AbortController();
    const fetchOptions = {
        cache: "no-store", // Prevent the browser from reusing a cached response
        headers: { "EME-Partial": "1" },
        signal: controller.signal
    };

    activeMarketRequest = controller;
    setMarketLoading(true, "Loading market data…");

    try {
        const response = await fetch(url, fetchOptions);  // Fetch the HTML market data from Flask
        if (!response.ok) {
            throw new Error(`Server returned status ${response.status}.`);
        }

        const html = await response.text();
        if (controller.signal.aborted) {
            return;
        }

        const newMarket = marketNodeFromHtml(html);
        const marketSnapshot = newMarket.outerHTML; // Store the HTML snapshot for manual history management
        replaceMarket(newMarket);

        if (addHistory) {
            history.pushState({ emeMarketHtml: marketSnapshot }, "", url);
        } else {
            history.replaceState({ emeMarketHtml: marketSnapshot }, "", url);
        }
    } catch (error) {
        if (error.name !== "AbortError") {
            console.error("Market request failed:", error);
            setMarketLoading(false, "Couldn't load the results. Please try again.");
        }
    } finally {
        if (activeMarketRequest === controller) { // Reset the UI after the request completes or is aborted
            activeMarketRequest = null;
            const status = document.querySelector(".request-status");
            if (status?.textContent === "Loading market data…") {
                status.textContent = "";
            }
            setMarketLoading(false, status?.textContent || "");  // Set the loading state to false and update the status message
        }
    }
}

function initPriceChart() {
    const canvas = document.getElementById("sale-price-chart");

    if (!canvas) {
        return;
    }

    new Chart(canvas, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label: "Sale Price (Gil)",
                data: [],
                borderColor: "#58c8f5"
            }]
        },
        options: {
            plugins: {
                tooltip: {
                    callbacks: {
                        title: function(contexts) {
                            const context = contexts[0];
                            const timestamp = context?.dataset.timestamps?.[context.dataIndex];

                            return timestamp == null ? "" : new Date(timestamp * 1000).toLocaleString();
                        },
                        afterLabel: function(context) {
                            const quantity = context.dataset.quantities?.[context.dataIndex];

                            return quantity == null ? "" : `Quantity sold: ${quantity}`; // also called ternary operator
                        }
                    }
                }
            },
            scales: {
                x: {
                    ticks: {
                        sampleSize: 50,
                        autoSkip: true,
                        maxTicksLimit: 10,
                        maxRotation: 0,
                        callback: function(value) {
                            const timestamp = this.chart.data.datasets[0].timestamps?.[value];

                            if(timestamp == null) {
                                return this.getLabelForValue(value);
                            }

                            return new Date(timestamp * 1000).toLocaleDateString("en-US", {
                                month: "short",
                                day: "numeric"
                            });
                        }
                    }
                }
            }
        }
    });
}

// Listen on document because the search form is replaced after each request
document.addEventListener("submit", (event) => {
    const form = event.target.closest(".search-form");
    if (!form) {
        return;
    }
    event.preventDefault(); // Handle submission with JavaScript instead of the default form submission

    const url = new URL(form.action, window.location.href);
    url.search = new URLSearchParams(new FormData(form)).toString();
    loadMarket(url.href); // Load the market data for the given URL
});

document.addEventListener("click", (event) => {
    const randomButton = event.target.closest("#random-item-button");
    if (randomButton) {
        event.preventDefault(); // Allow Javascript to handle the button click instead of the default action
        loadMarket(new URL("/random", window.location.origin).href);
        return;
    }

    const expandButton = event.target.closest("#expand-history-results");
    if (expandButton) {
        event.preventDefault(); // Allow Javascript to handle the button click instead of the default action
        toggleHistory(expandButton);
    }
});

document.addEventListener("click", (event) => {
    const button = event.target.closest(".period-button");

    if(!button){
        return;
    }

    const days = Number(button.dataset.days);

    if(!priceHistoryPeriods.includes(days)) {
        return;
    }

    if(days === selectedPriceHistoryDays && (activePriceHistoryRequest || days === loadedPriceHistoryDays)){
        return;
    }

    selectedPriceHistoryDays = days;

    try {
        sessionStorage.setItem(priceHistoryStorageKey, String(days));
    } catch(error) {}

    loadPriceHistory();
})

async function toggleHistory(button) {
    const saleHistory = button.closest(".sale-history-section");
    const saleHistoryBody = saleHistory?.querySelector("#sale-history-body");
    const errorMessage = saleHistory?.querySelector("#expanded-search-error-message");
    if (!saleHistoryBody || !errorMessage || button.disabled) {
        return;
    }

    if (button.dataset.expanded === "true") {
        saleHistoryBody.querySelectorAll(".expanded-row").forEach(row => row.remove());
        button.textContent = "▼ Expand Results";
        button.dataset.expanded = "false";
        errorMessage.textContent = "";
        return;
    }

    const originalRowCount = saleHistoryBody.rows.length;
    const query = new URLSearchParams({
        item_id: saleHistory.dataset.itemId,
        world: saleHistory.dataset.world
    });

    button.disabled = true;
    errorMessage.textContent = "";
    try {
        const response = await fetch(`/expand-results?${query}`);
        if (!response.ok) {
            throw new Error(`Server returned status ${response.status}.`);
        }
        const data = await response.json();

        if (data.timeout) {
            throw new Error("Server timed out. Try again in a moment.");
        }
        if (data.error) {
            throw new Error(`Unable to retrieve results. Status ${data.status_code}.`);
        }
        if (!Array.isArray(data.recentHistory)) {
            throw new Error("Invalid sale history response.");
        }

        // Prevent updating old sale history if a new search has already finished
        if (!saleHistory.isConnected) {
            return;
        }

        const fields = ["pricePerUnit", "quantity", "hq", "timestamp", "buyerName"];
        if (["Aether", "Primal", "Crystal", "Dynamis"].includes(saleHistory.dataset.world)) {
            fields.push("worldName");
        }

        for (const purchase of data.recentHistory.slice(originalRowCount)) {
            const row = document.createElement("tr");
            row.classList.add("expanded-row");
            for (const field of fields) {
                const cell = document.createElement("td");
                cell.textContent = purchase[field] ?? ""; // Fill the cell with the value, or leave it empty if null or undefined
                row.appendChild(cell);
            }
            saleHistoryBody.appendChild(row);
        }
        button.textContent = "▲ Collapse Results";
        button.dataset.expanded = "true";
    } catch (error) {
        if (saleHistory.isConnected) {
            errorMessage.textContent = error.message;
        }
        console.error("Expanded history request failed:", error);
    } finally {
        if (saleHistory.isConnected) {
            button.disabled = false;
        }
    }
}

function setPriceHistoryLoading(chartSection, loading, message = "") {
    chartSection.classList.toggle("is-loading", loading);

    const status = chartSection.querySelector(".chart-status");

    if (status) {
        status.textContent = message;
    }

    const canvas = chartSection.querySelector("#sale-price-chart");
    canvas?.setAttribute("aria-busy", String(loading));
}


async function loadPriceHistory() {
    const days = selectedPriceHistoryDays;
    loadedPriceHistoryDays = null;

    // Cancel any previous price-history request before starting a new one
    if(activePriceHistoryRequest){
        activePriceHistoryRequest.abort();
    }

    const section = document.querySelector(".sale-history-section");
    const chartSection = document.querySelector(".market-trends");

    if (!section || !chartSection) {
        activePriceHistoryRequest = null;
        return;
    }

    document.querySelector(".chart-period-controls")
    ?.querySelectorAll(".period-button")
    .forEach(button => {
        button.classList.toggle(
            "active",
            Number(button.dataset.days) === days
        );
    });

    const controller = new AbortController();
    activePriceHistoryRequest = controller;
    setPriceHistoryLoading(
        chartSection,
        true,
        `Loading ${days}-day price history…`
    );

    let statusMessage = "";

    try {
        const response = await fetch(`/price-history/${section.dataset.world}/${section.dataset.itemId}?days=${days}`,
            {signal: controller.signal}
        );

        if (!response.ok) {
            throw new Error("Failed to retrieve price history");
        }

        console.log("Price history response received.");
        const parseStart = performance.now();

        const sales = await response.json();

        console.log(`Response parsing took ${(performance.now() - parseStart).toFixed(2)} ms`);

        // Do not update the chart for a cancelled request or a replaced item
        if (controller.signal.aborted || !section.isConnected || !chartSection.isConnected) {
            return;
        }
        
        if(!Array.isArray(sales)) {
            throw new Error("Invalid price history response")
        }

        const chartStart = performance.now();

        updatePriceChart(sales);
        loadedPriceHistoryDays = days;

        console.log(`Chart update took ${(performance.now() - chartStart).toFixed(2)} ms`);

        statusMessage = sales.length
            ? `Loaded ${sales.length.toLocaleString()} sales for the last ${days} days.`
            : `No recorded sales in the last ${days} days.`;

        console.log(`Retrieved ${sales.length} sales.`);

    } catch (error) {
        // A cancelled request is expected, not a failure to report
        if(error.name !== "AbortError" && !controller.signal.aborted){
            console.error("Price history error:", error);
            statusMessage = `Could not load ${days}-day price history. Any visible sales may be from the previous period.`;
        }
    } finally {
        // An old request must not clear the newer request's controller
        if(activePriceHistoryRequest === controller) {
            activePriceHistoryRequest = null;

            if (chartSection.isConnected) {
                setPriceHistoryLoading(
                    chartSection,
                    false,
                    statusMessage
            );
        }
        }
    }
}

function updatePriceChart(sales) {
    const chart = window.Chart.getChart("sale-price-chart");

    if (!chart) {
        return;
    }

    // change some features to maintain performance in high volume charts
    const isLargeDataset = sales.length > 10000;

    chart.options.animation = sales.length > 10000 ? false : {};
    chart.data.datasets[0].pointRadius = isLargeDataset ? 0 : 3;
    chart.data.datasets[0].pointHitRadius = isLargeDataset ? 4 : 1;

    if(sales.length === 0){
        chart.data.labels = [];
        chart.data.datasets[0].data = [];
        chart.data.datasets[0].quantities = [];
        chart.data.datasets[0].timestamps = [];

        chart.update()
        return;
    }

    // uses spread operator to make a copy of the sales array to sort by time (js sort() modifies original array)
    const sortedSales = [...sales].sort((a, b) => a.timestamp - b.timestamp);

    // converts each Unix timestamp to a readable date
    const labelStart = performance.now();

    chart.data.labels = sortedSales.map((_, index) => index);

    console.log(`Date label generation took ${(performance.now() - labelStart).toFixed(2)} ms`);

    chart.data.datasets[0].data = sortedSales.map(sale =>
        sale.pricePerUnit
    );

    chart.data.datasets[0].quantities = sortedSales.map(sale => 
        sale.quantity
    );

    chart.data.datasets[0].timestamps = sortedSales.map(sale => 
        sale.timestamp
    );

    const renderStart = performance.now();

    chart.update();

    console.log(`Chart.js update took ${(performance.now() - renderStart).toFixed(2)} ms`);
}

window.addEventListener("popstate", (event) => {
    if (activeMarketRequest) {
        activeMarketRequest.abort();
        activeMarketRequest = null;
    }

    if (event.state?.emeMarketHtml) {
        replaceMarket(marketNodeFromHtml(event.state.emeMarketHtml));
        setMarketLoading(false);
    } else {
        // Fallback for a history entry without a saved snapshot.
        loadMarket(window.location.href, false);
    }
});

initPriceChart();
loadPriceHistory();