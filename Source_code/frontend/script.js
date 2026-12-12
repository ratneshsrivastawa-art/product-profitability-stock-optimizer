const API_BASE = "http://127.0.0.1:8000";

let categoryChartInstance = null;
let forecastChartInstance = null;
let impactChartInstance = null;
let competitorGapChartInstance = null;
let modalTrendChartInstance = null;

let cachedExternalImpact = null;
let productMetaMap = {};

function formatCurrency(value) {
    return "₹" + Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

function formatNumber(value) {
    return Number(value).toLocaleString("en-IN");
}

function getFilterQuery() {
    const store = document.getElementById("filter-store").value;
    const region = document.getElementById("filter-region").value;
    const params = new URLSearchParams();
    if (store && store !== "ALL") params.append("store_id", store);
    if (region && region !== "ALL") params.append("region", region);
    const qs = params.toString();
    return qs ? `?${qs}` : "";
}

function initTheme() {
    const saved = localStorage.getItem("retailiq-theme") || "light";
    document.documentElement.setAttribute("data-theme", saved);
    document.getElementById("theme-toggle-btn").textContent = saved === "dark" ? "Light Mode" : "Dark Mode";
}

document.getElementById("theme-toggle-btn").addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("retailiq-theme", next);
    document.getElementById("theme-toggle-btn").textContent = next === "dark" ? "Light Mode" : "Dark Mode";
});

document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".nav-item").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-section").forEach((s) => s.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById(`section-${btn.dataset.section}`).classList.add("active");
    });
});

async function checkApiHealth() {
    const statusEl = document.getElementById("api-status");
    try {
        const res = await fetch(`${API_BASE}/`);
        if (res.ok) {
            statusEl.textContent = "API Online";
            statusEl.className = "status-pill online";
            return true;
        }
    } catch (err) {
        console.error("API connection error:", err);
    }
    statusEl.textContent = "API Offline";
    statusEl.className = "status-pill offline";
    return false;
}

async function loadFilters() {
    const res = await fetch(`${API_BASE}/api/filters`);
    const data = await res.json();

    const storeSelect = document.getElementById("filter-store");
    const regionSelect = document.getElementById("filter-region");

    storeSelect.innerHTML = '<option value="ALL">All Stores</option>';
    data.stores.forEach((s) => (storeSelect.innerHTML += `<option value="${s}">${s}</option>`));

    regionSelect.innerHTML = '<option value="ALL">All Regions</option>';
    data.regions.forEach((r) => (regionSelect.innerHTML += `<option value="${r}">${r}</option>`));
}

async function loadSmartInsights() {
    const res = await fetch(`${API_BASE}/api/insights${getFilterQuery()}`);
    const data = await res.json();
    const listEl = document.getElementById("insights-list");
    listEl.innerHTML = "";
    data.insights.forEach((text) => {
        listEl.innerHTML += `<li>${text}</li>`;
    });
}

async function loadKPIs() {
    const res = await fetch(`${API_BASE}/api/kpis${getFilterQuery()}`);
    const data = await res.json();

    document.getElementById("kpi-revenue").textContent = formatCurrency(data.total_revenue);
    document.getElementById("kpi-profit").textContent = formatCurrency(data.total_profit);
    document.getElementById("kpi-margin").textContent = `${data.overall_margin_pct}%`;
    document.getElementById("kpi-units").textContent = formatNumber(data.total_units_sold);
}

async function loadCategoryChart() {
    const res = await fetch(`${API_BASE}/api/categories${getFilterQuery()}`);
    const categories = await res.json();

    const ctx = document.getElementById("categoryChart").getContext("2d");
    if (categoryChartInstance) categoryChartInstance.destroy();

    categoryChartInstance = new Chart(ctx, {
        type: "bar",
        data: {
            labels: categories.map((c) => c.category),
            datasets: [
                {
                    label: "Total Revenue (₹)",
                    data: categories.map((c) => c.total_revenue),
                    backgroundColor: "rgba(37, 99, 235, 0.78)",
                    borderRadius: 6,
                },
                {
                    label: "Total Profit (₹)",
                    data: categories.map((c) => c.total_profit),
                    backgroundColor: "rgba(22, 163, 74, 0.82)",
                    borderRadius: 6,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });
}

async function loadExternalImpact() {
    const res = await fetch(`${API_BASE}/api/external-impact${getFilterQuery()}`);
    cachedExternalImpact = await res.json();
    renderImpactChart();
}

function renderImpactChart() {
    if (!cachedExternalImpact) return;
    const key = document.getElementById("impact-selector").value;
    const items = cachedExternalImpact[key] || [];

    const ctx = document.getElementById("impactChart").getContext("2d");
    if (impactChartInstance) impactChartInstance.destroy();

    impactChartInstance = new Chart(ctx, {
        type: "bar",
        data: {
            labels: items.map((i) => i.label),
            datasets: [
                {
                    label: "Avg Units Sold",
                    data: items.map((i) => i.avg_units),
                    backgroundColor: ["#3b82f6", "#10b981", "#f59e0b", "#8b5cf6"],
                    borderRadius: 6,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });
}

async function loadCompetitorGapChart() {
    const res = await fetch(`${API_BASE}/api/competitor-gap${getFilterQuery()}`);
    const items = await res.json();

    const ctx = document.getElementById("competitorGapChart").getContext("2d");
    if (competitorGapChartInstance) competitorGapChartInstance.destroy();

    competitorGapChartInstance = new Chart(ctx, {
        type: "bar",
        data: {
            labels: items.map((i) => i.product_id),
            datasets: [
                {
                    label: "Price Gap (Our Price - Competitor Price in ₹)",
                    data: items.map((i) => i.price_gap),
                    backgroundColor: items.map((i) => (i.price_gap > 0 ? "rgba(220, 38, 38, 0.78)" : "rgba(22, 163, 74, 0.78)")),
                    borderRadius: 4,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });
}

async function loadModelComparison() {
    const res = await fetch(`${API_BASE}/api/model-comparison`);
    const data = await res.json();

    document.getElementById("best-model-badge").textContent = `Best: ${data.best_model}`;
    const tbody = document.getElementById("model-comparison-body");
    tbody.innerHTML = "";

    data.models.forEach((m) => {
        const badge = m.is_best
            ? '<span class="badge badge-optimal">Active Best</span>'
            : '<span class="badge badge-c">Evaluated</span>';
        tbody.innerHTML += `
            <tr>
                <td><strong>${m.model}</strong></td>
                <td>${m.mae}</td>
                <td>${m.rmse}</td>
                <td>${m.r2}</td>
                <td>${badge}</td>
            </tr>
        `;
    });
}

async function loadProfitabilityTable() {
    const res = await fetch(`${API_BASE}/api/profitability${getFilterQuery()}`);
    const products = await res.json();

    const tbody = document.getElementById("profitability-table-body");
    tbody.innerHTML = "";

    const forecastSelect = document.getElementById("forecast-product");
    const simSelect = document.getElementById("sim-product");

    products.forEach((item) => {
        productMetaMap[item.product_id] = item;
        const abcClass = `badge-${item.abc_class.toLowerCase()}`;
        tbody.innerHTML += `
            <tr>
                <td><span class="product-link" onclick="openProductModal('${item.product_id}')">${item.product_id}</span></td>
                <td>${item.category}</td>
                <td>${formatCurrency(item.total_revenue)}</td>
                <td><strong>${formatCurrency(item.total_profit)}</strong></td>
                <td>${item.profit_margin_pct}%</td>
                <td>${item.profit_share_pct}%</td>
                <td><span class="badge ${abcClass}">Class ${item.abc_class}</span></td>
            </tr>
        `;
    });

    if (forecastSelect.options.length === 0 && products.length > 0) {
        const uniqueIds = [...new Set(products.map((p) => p.product_id))].sort();
        uniqueIds.forEach((pid) => {
            forecastSelect.innerHTML += `<option value="${pid}">${pid}</option>`;
            simSelect.innerHTML += `<option value="${pid}">${pid}</option>`;
        });
        syncSimulatorDefaults();
    }
}

function syncSimulatorDefaults() {
    const pid = document.getElementById("sim-product").value;
    const meta = productMetaMap[pid];
    if (meta) {
        document.getElementById("sim-price").value = meta.avg_price;
        document.getElementById("sim-comp-price").value = meta.avg_competitor_price;
    }
}

async function runSimulation() {
    const payload = {
        product_id: document.getElementById("sim-product").value || "P0001",
        price: parseFloat(document.getElementById("sim-price").value) || 50,
        discount: parseFloat(document.getElementById("sim-discount").value) || 0,
        competitor_price: parseFloat(document.getElementById("sim-comp-price").value) || 50,
        has_promotion: document.getElementById("sim-promo").checked ? 1 : 0,
    };

    const res = await fetch(`${API_BASE}/api/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    });
    const data = await res.json();

    document.getElementById("sim-res-units").textContent = `${formatNumber(data.predicted_daily_units)} units`;
    document.getElementById("sim-res-price").textContent = formatCurrency(data.effective_price);
    document.getElementById("sim-res-revenue").textContent = formatCurrency(data.expected_daily_revenue);

    const profitEl = document.getElementById("sim-res-profit");
    profitEl.textContent = `${formatCurrency(data.expected_daily_profit)} (${data.expected_margin_pct}%)`;
    profitEl.className = data.expected_daily_profit >= 0 ? "text-green" : "text-red";
}

async function loadStockOptimization() {
    const leadTime = document.getElementById("lead-time-input").value || 7;
    const store = document.getElementById("filter-store").value;
    const region = document.getElementById("filter-region").value;

    const params = new URLSearchParams({ lead_time_days: leadTime });
    if (store && store !== "ALL") params.append("store_id", store);
    if (region && region !== "ALL") params.append("region", region);

    const res = await fetch(`${API_BASE}/api/stock-optimization?${params.toString()}`);
    const stockData = await res.json();

    const tbody = document.getElementById("stock-table-body");
    tbody.innerHTML = "";

    stockData.forEach((item) => {
        let badgeClass = "badge-optimal";
        if (item.stock_status === "Reorder Now") badgeClass = "badge-reorder";
        else if (item.stock_status === "Overstocked") badgeClass = "badge-overstock";

        tbody.innerHTML += `
            <tr>
                <td><span class="product-link" onclick="openProductModal('${item.product_id}')">${item.product_id}</span></td>
                <td>${formatNumber(item.current_stock)}</td>
                <td>${item.avg_daily_demand}</td>
                <td>${formatNumber(item.safety_stock)}</td>
                <td>${formatNumber(item.reorder_point)}</td>
                <td><span class="badge ${badgeClass}">${item.stock_status}</span></td>
                <td><strong>${formatNumber(item.recommended_order_qty)}</strong></td>
            </tr>
        `;
    });
}

async function loadForecastChart() {
    const productId = document.getElementById("forecast-product").value || "P0001";
    const days = document.getElementById("forecast-days").value || 7;

    const res = await fetch(`${API_BASE}/api/forecast/${productId}?days=${days}`);
    const data = await res.json();

    const ctx = document.getElementById("forecastChart").getContext("2d");
    if (forecastChartInstance) forecastChartInstance.destroy();

    forecastChartInstance = new Chart(ctx, {
        type: "line",
        data: {
            labels: data.predictions.map((p) => p.date),
            datasets: [
                {
                    label: `Predicted Daily Demand (${productId})`,
                    data: data.predictions.map((p) => p.predicted_units),
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.14)",
                    fill: true,
                    tension: 0.3,
                    pointRadius: 4,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });
}

async function loadInvestmentAdvisor() {
    const budget = document.getElementById("investment-budget-input").value || 500000;
    const store = document.getElementById("filter-store").value;
    const region = document.getElementById("filter-region").value;

    const params = new URLSearchParams({ budget: budget });
    if (store && store !== "ALL") params.append("store_id", store);
    if (region && region !== "ALL") params.append("region", region);

    const res = await fetch(`${API_BASE}/api/investment-advisor?${params.toString()}`);
    const data = await res.json();

    const s = data.summary || {};
    document.getElementById("inv-invested").textContent = formatCurrency(s.total_invested || 0);
    document.getElementById("inv-profit").textContent = formatCurrency(s.expected_profit || 0);
    document.getElementById("inv-roi").textContent = `${s.expected_roi_pct || 0}%`;
    document.getElementById("inv-remaining").textContent = formatCurrency(s.remaining_budget || 0);

    const tbody = document.getElementById("investment-table-body");
    tbody.innerHTML = "";

    (data.allocations || []).forEach((item, index) => {
        const abcClass = `badge-${item.abc_class.toLowerCase()}`;
        const verdictBadge = item.verdict.includes("Urgent") ? "badge-reorder" : "badge-optimal";
        tbody.innerHTML += `
            <tr>
                <td><strong>#${index + 1}</strong></td>
                <td><span class="product-link" onclick="openProductModal('${item.product_id}')">${item.product_id}</span></td>
                <td>${item.category}</td>
                <td><span class="badge ${abcClass}">Class ${item.abc_class}</span></td>
                <td>${formatCurrency(item.unit_cost)}</td>
                <td><strong>${item.roi_pct}%</strong></td>
                <td>${formatNumber(item.units_to_buy)}</td>
                <td>${formatCurrency(item.capital_required)}</td>
                <td class="text-green"><strong>${formatCurrency(item.expected_profit)}</strong></td>
                <td><span class="badge ${verdictBadge}">${item.verdict}</span></td>
            </tr>
        `;
    });
}

window.openProductModal = async function (productId) {
    const res = await fetch(`${API_BASE}/api/product/${productId}`);
    if (!res.ok) return;
    const data = await res.json();

    document.getElementById("modal-title").textContent = `${data.product_id} — ${data.category} Deep-Dive`;
    document.getElementById("modal-our-price").textContent = formatCurrency(data.avg_price);
    document.getElementById("modal-comp-price").textContent = formatCurrency(data.avg_competitor_price);
    document.getElementById("modal-cost-price").textContent = formatCurrency(data.avg_cost_price);
    document.getElementById("modal-profit").textContent = formatCurrency(data.total_profit);

    const storeBody = document.getElementById("modal-store-body");
    storeBody.innerHTML = "";
    data.store_stock.forEach((s) => {
        storeBody.innerHTML += `<tr><td><strong>${s.store_id}</strong></td><td>${s.region}</td><td>${formatNumber(s.inventory_level)}</td></tr>`;
    });

    const ctx = document.getElementById("modalTrendChart").getContext("2d");
    if (modalTrendChartInstance) modalTrendChartInstance.destroy();
    modalTrendChartInstance = new Chart(ctx, {
        type: "line",
        data: {
            labels: data.monthly_trend.map((m) => m.month),
            datasets: [
                {
                    label: "Monthly Units Sold",
                    data: data.monthly_trend.map((m) => m.units_sold),
                    borderColor: "#16a34a",
                    backgroundColor: "rgba(22, 163, 74, 0.12)",
                    fill: true,
                    tension: 0.25,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    document.getElementById("product-modal").classList.remove("hidden");
};

document.getElementById("close-modal-btn").addEventListener("click", () => {
    document.getElementById("product-modal").classList.add("hidden");
});

function exportReorderCSV() {
    const leadTime = document.getElementById("lead-time-input").value || 7;
    const store = document.getElementById("filter-store").value;
    const region = document.getElementById("filter-region").value;
    const params = new URLSearchParams({ lead_time_days: leadTime });
    if (store && store !== "ALL") params.append("store_id", store);
    if (region && region !== "ALL") params.append("region", region);
    window.location.href = `${API_BASE}/api/export-reorder?${params.toString()}`;
}

async function handleCsvUpload(event) {
    const file = event.target.files[0];
    if (!file) return;
    const statusEl = document.getElementById("upload-status");
    statusEl.textContent = "Uploading CSV & retraining ML models... please wait.";

    const formData = new FormData();
    formData.append("file", file);
    try {
        const res = await fetch(`${API_BASE}/api/upload-csv`, { method: "POST", body: formData });
        const data = await res.json();
        statusEl.textContent = res.ok ? data.message : `Error: ${data.detail}`;
        if (res.ok) {
            await refreshAllData();
            await loadModelComparison();
        }
    } catch (err) {
        statusEl.textContent = "Upload failed. Check backend server.";
    }
    event.target.value = "";
}

async function refreshAllData() {
    await Promise.all([
        loadSmartInsights(),
        loadKPIs(),
        loadCategoryChart(),
        loadExternalImpact(),
        loadCompetitorGapChart(),
        loadProfitabilityTable(),
        loadStockOptimization(),
        loadInvestmentAdvisor(),
    ]);
    await loadForecastChart();
    await runSimulation();
}

async function initDashboard() {
    initTheme();
    const isOnline = await checkApiHealth();
    if (!isOnline) return;
    await loadFilters();
    await loadModelComparison();
    await refreshAllData();
}

document.getElementById("filter-store").addEventListener("change", refreshAllData);
document.getElementById("filter-region").addEventListener("change", refreshAllData);
document.getElementById("impact-selector").addEventListener("change", renderImpactChart);
document.getElementById("update-stock-btn").addEventListener("click", loadStockOptimization);
document.getElementById("export-csv-btn").addEventListener("click", exportReorderCSV);
document.getElementById("export-pdf-btn").addEventListener("click", () => window.print());
document.getElementById("forecast-product").addEventListener("change", loadForecastChart);
document.getElementById("forecast-days").addEventListener("change", loadForecastChart);
document.getElementById("sim-product").addEventListener("change", syncSimulatorDefaults);
document.getElementById("sim-discount").addEventListener("input", (e) => {
    document.getElementById("sim-discount-val").textContent = e.target.value;
});
document.getElementById("run-sim-btn").addEventListener("click", runSimulation);
document.getElementById("calculate-investment-btn").addEventListener("click", loadInvestmentAdvisor);
document.getElementById("csv-upload-input").addEventListener("change", handleCsvUpload);

initDashboard();