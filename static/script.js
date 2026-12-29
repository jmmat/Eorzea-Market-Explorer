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
let loadedPriceHistory = null;
let priceHistoryView = "median";
const MILLISECONDS_PER_DAY = 24 * 60 * 60 * 1000;

function formatSaleHistoryTimes(root = document) {
    root.querySelectorAll("td[data-timestamp]").forEach(cell => {
        const timestamp = cell.dataset.timestamp;
        const date = new Date(Number(timestamp) * 1000);

        if (!timestamp || Number.isNaN(date.getTime())) {
            return;
        }

        cell.textContent = date.toLocaleString("en-US", {
            month: "2-digit",
            day: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            hour12: true
        });
    });
}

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

    formatSaleHistoryTimes(market);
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

Chart.Interaction.modes.cursorFirst = function(
    chart, event, options, useFinalPosition
) {
    const modes = Chart.Interaction.modes;

    const hits = modes.point(
        chart, event, options, useFinalPosition
    );

    if (hits.length > 0) {
        let closest = hits[0];
        let minDistance = Infinity;

        for (const hit of hits) {
            const { x, y } = hit.element.getCenterPoint(useFinalPosition);

            const distance = Math.hypot(
                event.x - x,
                event.y - y
            );

            if (distance < minDistance) {
                closest = hit;
                minDistance = distance;
            }
        }

        return [closest];
    }

    return modes.nearest(
        chart, event, options, useFinalPosition
    );
};


const usesTouchTooltips = window.matchMedia(
    "(hover: none) and (pointer: coarse)"
).matches;

const crosshairPlugin = {
    id: "crosshair",

    beforeEvent(chart, args) {
        const event = args.event;

        if (!usesTouchTooltips || event.type !== "click" || args.replay) {
            return;
        }

        const tooltip = chart.tooltip;
        const active = tooltip.getActiveElements();

        if (active.length === 0) {
            return;
        }

        const insideTooltip =
            event.x >= tooltip.x &&
            event.x <= tooltip.x + tooltip.width &&
            event.y >= tooltip.y &&
            event.y <= tooltip.y + tooltip.height;

        const selected = args.inChartArea
            ? chart.getElementsAtEventForMode(
                event, "cursorFirst", chart.options.interaction, false
            )
            : [];

        const sameSelection =
            selected.length === active.length &&
            selected.every((point, index) =>
                point.index === active[index].index &&
                point.datasetIndex === active[index].datasetIndex
            );

        if (insideTooltip || sameSelection) {
            chart.setActiveElements([]);
            tooltip.setActiveElements([], { x: event.x, y: event.y });

            chart.render();

            return false;
        }
    },

    afterDatasetsDraw(chart) {
        const activePoint = chart.tooltip?.getActiveElements()[0];

        if (!activePoint) {
            return;
        }

        const { ctx, chartArea } = chart;
        const x = activePoint.element.x;

        if (x < chartArea.left || x > chartArea.right) {
            return;
        }

        ctx.save();

        ctx.beginPath();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = "rgba(168, 181, 201, 0.6)";
        ctx.lineWidth = 1;

        ctx.moveTo(x, chartArea.top);
        ctx.lineTo(x, chartArea.bottom);

        ctx.stroke();
        ctx.restore();
    }
};

function initPriceChart() {
    const canvas = document.getElementById("sale-price-chart");

    if (!canvas) {
        return;
    }

    const medianToggle = document.getElementById("median-toggle");

    if(medianToggle) {
        medianToggle.checked = priceHistoryView === "median";
        medianToggle.disabled = true;
    }

    let previousPointCounts = [];

    new Chart(canvas, {
        type: "line",
        plugins: [{
            id: "expand-start-positions",

            beforeUpdate(chart, args) {
                if (args.mode === "expand") {
                    previousPointCounts = chart.data.datasets.map((_, index) =>
                        chart.getDatasetMeta(index).data.length
                    );
                }
            },

            beforeDatasetUpdate(chart, args) {
                const previousPointCount = previousPointCounts[args.index] ?? 0;
                if (args.mode !== "expand" || previousPointCount === 0) {
                    return;
                }

                const points = args.meta.data;
                const addedCount = points.length - previousPointCount;

                if (addedCount <= 0) {
                    return;
                }

                const lastExistingX = points[previousPointCount - 1].x;

                const spacing = chart.chartArea.width /
                    Math.max(previousPointCount - 1, addedCount, 1);

                for (let i = previousPointCount; i < points.length; i++) {
                    points[i].x = lastExistingX +
                        (i - previousPointCount + 1) * spacing;
                }
            }
        }, crosshairPlugin],
        data: {
            datasets: [{
                quality: "NQ",
                label: "Sale Price (Gil)",
                data: [],
                borderColor: "#58c8f5",
                clip: 6
            }]
        },
        options: {
            events: usesTouchTooltips ? ["click"] : Chart.defaults.events,
            interaction: {
                mode: "cursorFirst",
                axis: "x",
                intersect: false
            },
            plugins: {
                transitions: {
                    rollout: {
                        animations: {
                            x: {
                                from: context => context.chart.chartArea.left
                            },
                            y: {
                                from: context => context.chart.chartArea.bottom
                            }
                        }
                    }
                },
                zoom: {
                    pan: {
                        enabled: true,
                        mode: "x"
                    },
                    zoom: {
                        wheel: {
                            enabled: true
                        },
                        pinch: {
                            enabled: true
                        },
                        mode: "x"
                    }
                },
                tooltip: {
                    filter: (item, index, items) => item.raw.x === items[0].raw.x,
                    callbacks: {
                        title: function(contexts) {
                            const point = contexts[0]?.raw;

                            if(!point) {
                                return "";
                            }

                            if(point.saleCount !== undefined) {
                                return new Date(point.day).toLocaleDateString();
                            }

                            return new Date(point.x).toLocaleString();
                        },
                        afterLabel: function(context) {
                            const point = context.raw;

                            if(point.saleCount !== undefined) {
                                return [
                                    `Recorded sales: ${point.saleCount.toLocaleString()}`,
                                    `Total quantity sold: ${point.quantity.toLocaleString()}`
                                ];
                            }

                            return point.quantity == null
                                ? "" : `Quantity sold: ${point.quantity}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    type: "time",
                    bounds: "data",
                    beforeBuildTicks: function(axis) {
                        const visibleRange = axis.max - axis.min;

                        axis.options.time.minUnit = visibleRange >= 3 * MILLISECONDS_PER_DAY
                            ? "day"
                            : "second";
                    },
                    time: {
                        minUnit: "second",
                        displayFormats: {
                            second: "HH:mm:ss a",
                            minute: "h:mm a",
                            day: "MMM d",
                            week: "MMM d",
                            month: "MMM yyyy",
                            year: "yyyy"
                        }
                    },
                    ticks: {
                        sampleSize: 50,
                        autoSkip: true,
                        autoSkipPadding: 12,
                        maxTicksLimit: 10,
                        maxRotation: 0
                    }
                },
                y: {
                    border: {
                        display: false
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

    const expandListingsButton = event.target.closest("#expand-listing-results");

    if (expandListingsButton) {
        event.preventDefault();
        toggleListings(expandListingsButton);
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

    if(days === selectedPriceHistoryDays &&
        (activePriceHistoryRequest || days === loadedPriceHistory?.days)){
        return;
    }

    selectedPriceHistoryDays = days;

    try {
        sessionStorage.setItem(priceHistoryStorageKey, String(days));
    } catch(error) {}

    loadPriceHistory();
});

document.addEventListener("change", (event) => {
    const toggle = event.target.closest("#median-toggle");

    if (!toggle || !loadedPriceHistory || activePriceHistoryRequest) {
        return;
    }

    priceHistoryView = toggle.checked ? "median" : "sales";

    updatePriceChart(loadedPriceHistory, true);
});

function toggleListings(button) {
    const section = button.closest(".current-listings-section");
    const willExpand = button.getAttribute("aria-expanded") !== "true";

    section.querySelectorAll(".extra-listing").forEach(row => {
        row.hidden = !willExpand;
    });

    button.setAttribute("aria-expanded", String(willExpand));

    button.textContent = willExpand
        ? "▲ Collapse Results"
        : "▼ Expand Results";
}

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
        const data = await response.json().catch(() => null);

        if (data?.timeout) {
            throw new Error("Server timed out. Try again in a moment.");
        }

        if (data?.error) {
            throw new Error(`Unable to retrieve results. Status ${data.status_code}.`);
        }

        if (!response.ok) {
            throw new Error(`Server returned status ${response.status}.`);
        }

        if (!Array.isArray(data?.recentHistory)) {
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

                if (field === "timestamp") {
                    cell.dataset.timestamp = purchase[field] ?? "";
                } else {
                    cell.textContent = purchase[field] ?? "";
                }

                row.appendChild(cell);
            }
            saleHistoryBody.appendChild(row);
        }
        formatSaleHistoryTimes(saleHistoryBody);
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
    const medianToggle = chartSection.querySelector("#median-toggle");

    if (medianToggle) {
        medianToggle.disabled = loading || loadedPriceHistory === null;
    }

    if (status) {
        status.textContent = message;
    }

    const canvas = chartSection.querySelector("#sale-price-chart");
    canvas?.setAttribute("aria-busy", String(loading));
}


async function loadPriceHistory() {
    const days = selectedPriceHistoryDays;
    loadedPriceHistory = null;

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
            throw new Error("Invalid price history response");
        }

        const chartStart = performance.now();

        // uses spread operator to make a copy of the sales array to sort by time (js sort() modifies original array)
        const sortedSales = [...sales].sort((a, b) => a.timestamp - b.timestamp);

        const history = {
            sales: sortedSales,
            qualityGroups: getQualityGroups(sortedSales),
            days: days,
            endTime: Date.now()
        };

        updatePriceChart(history);
        loadedPriceHistory = history;

        console.log(`Chart update took ${(performance.now() - chartStart).toFixed(2)} ms`);

        if (sortedSales.length > 0) {
            const earliestDate = new Date(sortedSales[0].timestamp * 1000);
            const latestDate = new Date(sortedSales[sortedSales.length - 1].timestamp * 1000);

            const dateOptions = {
                month: "short",
                day: "numeric"
            };

            const firstSale = earliestDate.toLocaleDateString("en-US", dateOptions);
            const lastSale = latestDate.toLocaleDateString("en-US", dateOptions);

            const saleLabel = sales.length === 1 ? "sale" : "sales";

            const dateRange = firstSale === lastSale ? firstSale : `${firstSale} - ${lastSale}`;

            statusMessage = `Loaded ${sales.length.toLocaleString()} ${saleLabel} for the last ${days} days.` 
                + `\nRecorded sales: ${dateRange}`;
        } else {
            statusMessage = `No recorded sales in the last ${days} days.`;
        }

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

function getQualityGroups(sales) {
     // Avoid splitting the array if no HQ sales were recorded.
    if (!sales.some(sale => sale.hq === true)) {
        return [{ quality: "NQ", sales }];
    }

    const nqSales = [];
    const hqSales = [];

    for (const sale of sales) {
        (sale.hq === true ? hqSales : nqSales).push(sale);
    }

    const groups = [];

    if (nqSales.length > 0) {
        groups.push({ quality: "NQ", sales: nqSales });
    }

    groups.push({ quality: "HQ", sales: hqSales });
    return groups;
}

function updatePriceChart({sales, qualityGroups, days, endTime}, viewChanged = false) {
    const chart = window.Chart.getChart("sale-price-chart");

    if (!chart) {
        return;
    }

    const rangeStart = endTime - days * MILLISECONDS_PER_DAY;

    const isMedianView = priceHistoryView === "median";

    const series = qualityGroups.map(group => ({
        quality: group.quality,
        points: isMedianView
            ? getDailyMedianPoints(group.sales, rangeStart)
            : group.sales.map(sale => ({
                x: sale.timestamp * 1000,
                y: sale.pricePerUnit,
                quantity: sale.quantity
            }))
    }));

    const pointCount = series.reduce((total, group) =>
        total + group.points.length, 0);

    const isLargeDataset = pointCount > 3500;
    const pointRadius = isLargeDataset ? 0 : 3;
    const hasHQ = qualityGroups.some(group => group.quality === "HQ");
    const previousDatasets = chart.data.datasets;

    let expanding = false;

    // Clear stale hover references before replacing datasets.
    chart.setActiveElements([]);
    chart.tooltip?.setActiveElements([], { x: 0, y: 0 });

    if (viewChanged || isLargeDataset) {
        chart.stop();
    }

    chart.options.animation = isLargeDataset ? false : {};

    chart.data.datasets = series.map(({ quality, points }) => {
        const previousIndex = previousDatasets.findIndex(
            dataset => dataset.quality === quality
        );

        const previous = previousDatasets[previousIndex];

        const recreate = !previous || viewChanged ||
            (previous.pointRadius !== undefined &&
            previous.pointRadius !== pointRadius);

        if (!recreate && previous.data.length > 0 &&
            points.length > previous.data.length) {
            expanding = true;
        }

        const dataset = recreate ? {
            quality,
            borderColor: quality === "HQ" ? "#d6b36a" : "#58c8f5",
            clip: 6,
            hidden: previous
                ? !chart.isDatasetVisible(previousIndex)
                : false
        } : previous;

        const label = isMedianView
            ? "Daily Median Price (Gil)"
            : "Sale Price (Gil)";

        dataset.label = hasHQ ? `${quality} ${label}` : label;
        dataset.pointRadius = pointRadius;
        dataset.pointHitRadius = isLargeDataset ? 4 : 1;
        dataset.data = points;

        return dataset;
    });

    if (!viewChanged) {
        const xAxis = chart.options.scales.x;

        xAxis.min = rangeStart;
        xAxis.max = endTime;
    }

    chart.options.scales.y.ticks.display = sales.length > 0;

    const renderStart = performance.now();

    let updateMode = "rollout";

    if (isLargeDataset || viewChanged) {
        updateMode = "none";
    } else if (expanding) {
        updateMode = "expand";
    }

    chart.update(updateMode);

    console.log(`Chart.js update took ${(performance.now() - renderStart).toFixed(2)} ms`);

    if (sales.length === 1) {
        const point = chart.getDatasetMeta(0).data[0];
        const timestamp = chart.data.datasets[0].data[0].x;

        console.log("Single sale position:", {
            chartCenterX: (chart.chartArea.left + chart.chartArea.right) / 2,
            expectedX: chart.scales.x.getPixelForValue(timestamp),
            currentX: point.x,
            finalX: point.getProps(["x"], true).x
        });
    }

    console.log("Axis diagnostics:", {
        salesCount: sales.length,
        days: days,
        configuredMin: chart.options.scales.x.min,
        configuredMax: chart.options.scales.x.max,
        actualMin: new Date(chart.scales.x.min).toLocaleString(),
        actualMax: new Date(chart.scales.x.max).toLocaleString()
    });

    console.log("X-axis ticks:", chart.scales.x.ticks.map(tick => ({
        label: tick.label,
        date: new Date(tick.value).toLocaleString()
    })));
}

function getDailyMedianPoints(sales, rangeStart) {
    const dailySales = new Map();

    for(const sale of sales) {
        const date = new Date (sale.timestamp * 1000);
        const day = date.setHours(0, 0, 0, 0);

        if(!dailySales.has(day)) {
            dailySales.set(day, {
                prices: [],
                quantity: 0
            });
        }

        const bucket = dailySales.get(day);

        bucket.prices.push(sale.pricePerUnit);
        bucket.quantity += sale.quantity;
    }

    const points = [];

    for(const [day, bucket] of dailySales) {
        const prices = bucket.prices.sort((a, b) => a -  b);
        const middle = Math.floor(prices.length / 2);

        const median = prices.length % 2 === 0
            ? (prices[middle - 1] + prices[middle]) / 2
            : prices[middle];

        points.push({
            x: Math.max(day, rangeStart),
            y: median,
            day: day,
            quantity: bucket.quantity,
            saleCount: prices.length
        });
    }

    return points;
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

formatSaleHistoryTimes();
initPriceChart();
loadPriceHistory();