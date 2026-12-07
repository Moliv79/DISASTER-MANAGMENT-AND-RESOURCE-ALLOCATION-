// ==========================================
// FIX FOR ISSUE #86: Leaflet Theme Switcher
// ==========================================
const LIGHT_TILE_URL = 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';
const DARK_TILE_URL = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png';
const MAP_ATTRIBUTION = '&copy; <a href="https://openstreetmap.org">OpenStreetMap</a> contributors &copy; <a href="https://carto.com">CARTO</a>';

let globalActiveMapLayer = null;
let mapDarkModeState = false;

// Intercept Leaflet to manage themes automatically
if (window.L && window.L.tileLayer) {
    const originalTileLayer = window.L.tileLayer;
    window.L.tileLayer = function (url, options) {
        const targetUrl = mapDarkModeState ? DARK_TILE_URL : LIGHT_TILE_URL;
        const layer = originalTileLayer(targetUrl, { ...options, attribution: MAP_ATTRIBUTION });
        globalActiveMapLayer = layer;
        return layer;
    };
    Object.assign(window.L.tileLayer, originalTileLayer);
}

function toggleMapTheme() {
    if (!globalActiveMapLayer || !window.L) return;

    const mapContainers = document.querySelectorAll('.leaflet-container');
    mapContainers.forEach(container => {
        const activeMapInstance = container._leaflet_map || null;
        if (activeMapInstance) {
            globalActiveMapLayer.remove();
            mapDarkModeState = !mapDarkModeState;
            const newUrl = mapDarkModeState ? DARK_TILE_URL : LIGHT_TILE_URL;
            globalActiveMapLayer = window.L.tileLayer(newUrl).addTo(activeMapInstance);
        }
    });

    if (mapContainers.length === 0) {
        mapDarkModeState = !mapDarkModeState;
    }
}

// CRITICAL FIX FOR ISSUE #84: Global Chart Tracker
// ==========================================
let climateChartInstance = null;

// Hook into Chart.js to intercept creation and destroy older leaking instances automatically
if (window.Chart) {
    const OriginalChart = window.Chart;
    window.Chart = function (ctx, config) {
        if (climateChartInstance !== null && typeof climateChartInstance.destroy === 'function') {
            try {
                climateChartInstance.destroy();
            } catch (e) {
                console.warn("Instance cleanup handled:", e);
            }
        }
        climateChartInstance = new OriginalChart(ctx, config);
        return climateChartInstance;
    };
    // Copy static properties over to the patched constructor
    Object.assign(window.Chart, OriginalChart);
}

// ==========================================
// Your Original Weather API Logic

// ==========================================
function resolveApiUrl(){
    // Prefer explicit backend URL injected by the HTML page.
    // Set window.__BACKEND_URL__ to your Flask/Gunicorn service base URL in production.
    if (window.__BACKEND_URL__ && typeof window.__BACKEND_URL__ === 'string' && window.__BACKEND_URL__.trim() !== '') {
        return window.__BACKEND_URL__.replace(/\/+$/, '') + '/weather';
    }

    // Local dev fallback.
    if (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost") {
        return "http://127.0.0.1:5000/weather";
    }


    // Production fallback: assume backend is reachable at same origin.
    // This is correct only when frontend and backend are served by the same host.
    return window.location.origin + "/weather";
}


const API_URL = resolveApiUrl();


async function getWeatherData() {
    const city = document.getElementById("city").value;
    const state = document.getElementById("state").value;
    const country = document.getElementById("country").value;
    const loading = document.getElementById("loading");
    const weatherCard = document.getElementById("weather-card");
    const alertBox = document.getElementById("alert-box");

    if (city.trim() === "" || state.trim() === "" || country.trim() === "") {
        alert("Please fill all fields.");
        return;
    }

    loading.classList.remove("hidden");
    weatherCard.classList.add("hidden");

    try {
        const response = await fetch(
            API_URL,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    city: city,
                    state: state,
                    country: country
                })
            }
        );

        if (!response.ok) {
            throw new Error(`Server error: ${response.status} ${response.statusText}`);
        }

        const data = await response.json();
        loading.classList.add("hidden");

        if (!data.success) {
            alert(data.message);
            return;
        }

        document.getElementById("location").innerText =
            `${data.location.city}, ${data.location.state}, ${data.location.country}`;

        document.getElementById("temperature").innerText = `${data.weather.temperature} °C`;
        document.getElementById("humidity").innerText = `${data.weather.humidity} %`;
        document.getElementById("rainfall").innerText = `${data.weather.rainfall} mm`;
        document.getElementById("wind").innerText = `${data.weather.wind_speed} km/h`;
        document.getElementById("flood-risk").innerText = data.risks.flood_risk;
        document.getElementById("heat-risk").innerText = data.risks.heat_risk;

        let alertsHTML = "";
        data.alerts.forEach(alertMessage => {
            alertsHTML += `
                <div class="notification">
                    ${alertMessage}
                </div>
            `;
        });

        alertBox.innerHTML = alertsHTML;
        alertBox.classList.remove("hidden");
        weatherCard.classList.remove("hidden");

    } catch (error) {
        console.error(error);
        loading.classList.add("hidden");
        alert("Backend server is not running.");
    }
}

// Map tile swapping is handled via the 'themechange' CustomEvent fired by theme.js.
// No extra click listener needed here — analysis.js registers the themechange listener.

// ==========================================
// Lifecycle Clean-up Hook for Route Changes
// ==========================================
window.addEventListener('beforeunload', () => {
    if (climateChartInstance !== null && typeof climateChartInstance.destroy === 'function') {
        climateChartInstance.destroy();
    }
});
function generateClimateInsight(localTrend, globalTrend, location) {
    const diff = localTrend - globalTrend;
    const percent = ((diff / globalTrend) * 100).toFixed(1);

    if (diff > 0) {
        return `🌍 ${location} is warming ${percent}% faster than global average.`;
    }
    else if (diff < 0) {
        return `❄️ ${location} is warming slower than global average.`;
    }
    else {
        return `🌿 ${location} matches global climate trends.`;
    }
}
function detectAnomalies(data, threshold = 2) {
    const mean = data.reduce((a, b) => a + b, 0) / data.length;

    const variance = data.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / data.length;

    const stdDev = Math.sqrt(variance);

    return data.map(value => {
        const zScore = (value - mean) / stdDev;

        return {
            value,
            isAnomaly: Math.abs(zScore) > threshold,
            zScore
        };
    });
}
window.onload = function () {
    const insightElement = document.getElementById("climate-insight");
    const anomalyElement = document.getElementById("anomaly-result");

    if (!insightElement || !anomalyElement) {
        return;
    }

    const climateInsightElement =
        document.getElementById("climate-insight");

    insightElement.innerText = insight;

    if (climateInsightElement) {
        const insight = generateClimateInsight(
            1.8,
            1.2,
            "Andhra Pradesh"
        );

        climateInsightElement.innerText = insight;
    }

    if (anomalyResultElement) {
        const tempData = [28, 29, 30, 45, 31, 29];

        const results = detectAnomalies(tempData);

        const anomalies = results.filter(
            r => r.isAnomaly
        );

    anomalyElement.innerHTML =
        anomalies.length === 0
            ? "✅ No unusual climate spikes detected"
            : anomalies.map(a =>
                `⚠️ Anomaly: ${a.value}°C (z=${a.zScore.toFixed(2)})`
            ).join("<br>");
};
};

// Scroll to Top Button
const scrollTopBtn = document.getElementById("scrollTopBtn");

if (scrollTopBtn) {
  window.addEventListener("scroll", () => {
    if (window.scrollY > 300) {
      scrollTopBtn.classList.add("show");
    } else {
      scrollTopBtn.classList.remove("show");
    }
  });

  scrollTopBtn.addEventListener("click", () => {
    window.scrollTo({
      top: 0,
      behavior: "smooth"
    });
  });
}


async function loadDisasterDashboard() {
    const message = document.getElementById("dashboard-message");

    try {
        const response = await fetch(projectApi + "/api/dashboard");

        if (!response.ok) {
            throw new Error("API error: " + response.status);
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error("Dashboard data could not be loaded");
        }

        document.getElementById("active-incidents").textContent =
            data.active_incidents;

        document.getElementById("available-resources").textContent =
            data.available_resources;

        document.getElementById("available-teams").textContent =
            data.available_teams;

        const affected = document.getElementById("affected-locations");
        if (affected) {
            affected.textContent = data.affected_locations;
        }

        const tbody = document.getElementById("recent-incidents");
        tbody.replaceChildren();

        if (!data.recent_incidents || data.recent_incidents.length === 0) {
            tbody.innerHTML =
                '<tr><td colspan="5">No incidents recorded yet.</td></tr>';
        } else {
            data.recent_incidents.forEach(function (incident) {
                const row = document.createElement("tr");

                [
                    incident.disaster_type,
                    incident.location,
                    incident.severity,
                    incident.status
                ].forEach(function (value) {
                    const cell = document.createElement("td");
                    cell.textContent = value ?? "-";
                    row.appendChild(cell);
                });

                const actionCell = document.createElement("td");
                const button = document.createElement("button");

                button.type = "button";
                button.textContent =
                    String(incident.status).toLowerCase() === "active"
                        ? "Mark Resolved"
                        : "Mark Active";

                button.style.padding = "6px 9px";
                button.style.border = "1px solid #ccc";
                button.style.background = "#eee";
                button.style.cursor = "pointer";

                button.addEventListener("click", async function () {
                    await updateIncidentStatus(
                        incident.id,
                        String(incident.status).toLowerCase() === "active"
                            ? "Resolved"
                            : "Active"
                    );
                });

                actionCell.appendChild(button);
                row.appendChild(actionCell);
                tbody.appendChild(row);
            });
        }

        if (message) {
            message.textContent = "";
        }

        console.log("Dashboard loaded from database:", data);

    } catch (error) {
        console.error("Dashboard error:", error);

        document.getElementById("active-incidents").textContent = "--";
        document.getElementById("available-resources").textContent = "--";
        document.getElementById("available-teams").textContent = "--";

        if (message) {
            message.textContent =
                "Unable to load dashboard. Please start the backend server.";
        }
    }
}

async function updateIncidentStatus(incidentId, newStatus) {
    const message = document.getElementById("dashboard-message");

    try {
        const response = await fetch(
            projectApi + "/api/incidents/" +
            encodeURIComponent(incidentId) + "/status",
            {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ status: newStatus })
            }
        );

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Status update failed.");
        }

        if (message) {
            message.textContent = result.message;
        }

        await loadDisasterDashboard();

    } catch (error) {
        console.error("Status update error:", error);

        if (message) {
            message.textContent = "Could not update status: " + error.message;
        }
    }
}

document.addEventListener("DOMContentLoaded", function () {
    loadDisasterDashboard();

    // Refresh dashboard data every 5 seconds
    setInterval(loadDisasterDashboard, 5000);
});

const projectApi = "http://127.0.0.1:5001";

async function submitProjectForm(formId, messageId, endpoint, getData) {
    const form = document.getElementById(formId);
    const message = document.getElementById(messageId);

    if (!form || !message) return;

    form.addEventListener("submit", async function (event) {
        event.preventDefault();
        message.textContent = "Saving...";

        try {
            const response = await fetch(projectApi + endpoint, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(getData())
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(result.message || "Could not save the record.");
            }

            message.textContent = result.message || "Saved successfully.";
            form.reset();

            if (typeof loadDisasterDashboard === "function") {
                await loadDisasterDashboard();
            }
        } catch (error) {
            message.textContent =
                "Error: " + error.message +
                ". Check that the backend is running.";
        }
    });
}

submitProjectForm(
    "incident-form",
    "incident-form-message",
    "/api/incidents",
    function () {
        return {
            disaster_type: document.getElementById("new-disaster-type").value,
            location: document.getElementById("new-incident-location").value.trim(),
            severity: document.getElementById("new-incident-severity").value
        };
    }
);

submitProjectForm(
    "resource-form",
    "resource-form-message",
    "/api/resources",
    function () {
        return {
            resource_name: document.getElementById("new-resource-name").value.trim(),
            quantity: document.getElementById("new-resource-quantity").value,
            location: document.getElementById("new-resource-location").value.trim()
        };
    }
);

async function loadResources() {
    const tableBody = document.getElementById("resources-table-body");

    if (!tableBody) return;

    try {
        const response = await fetch("http://127.0.0.1:5001/api/resources");
        const data = await response.json();

        if (!response.ok || data.success !== true) {
            throw new Error(data.message || "Unable to load resources");
        }

        tableBody.innerHTML = "";

        data.resources.forEach(resource => {
            const row = document.createElement("tr");

            const name = document.createElement("td");
            name.textContent = resource.resource_name;

            const quantity = document.createElement("td");
            quantity.textContent = resource.quantity;

            const location = document.createElement("td");
            location.textContent = resource.location;

            [name, quantity, location].forEach(cell => {
                cell.style.padding = "12px";
                cell.style.borderBottom = "1px solid #ddd";
                row.appendChild(cell);
            });

            tableBody.appendChild(row);
        });

        if (data.resources.length === 0) {
            tableBody.innerHTML =
                '<tr><td colspan="3">No resources added yet.</td></tr>';
        }

    } catch (error) {
        console.error("Resource loading error:", error);
        tableBody.innerHTML =
            '<tr><td colspan="3">Could not load resources.</td></tr>';
    }
}

document.addEventListener("DOMContentLoaded", loadResources);
