
const API_URL = "http://127.0.0.1:8000";

const token = sessionStorage.getItem("access_token");

if (!token) {
    window.location.href = "login.html";
}


// ======================================
// BUYER DISCOVERY STATE
// ======================================

let buyerDiscoveryLastResult = null;
let buyerDiscoveryRunning = false;
let buyerDiscoveryCompanies = [];
let buyerDiscoveryTotalCompanies = 0;


// ======================================
// MODULE CONFIGURATION
// ======================================

const modules = {

    "agent-monitoring": {
        title: "AI Agent Monitoring",
        description: "Monitor all AI agents, their execution status, progress and current tasks.",
        columns: ["Agent Name", "Status", "Current Task", "Last Activity"],
        fields: ["Buyer Discovery", "Lead Enrichment", "Lead Qualification", "Email & WhatsApp", "Automatic Follow-up", "AI Voice Calling", "AI Quotation", "Negotiation & Deal"]
    },

    "activities": {
        title: "Agent Activities",
        description: "View the complete activity history of AI agents.",
        columns: ["Agent", "Activity", "Related Record", "Status", "Date & Time"]
    },

    "buyer-discovery": {
        title: "Buyer Discovery",
        description: "Discover manufacturers, distributors, stockists and fabricators for your steel and automobile products.",
        columns: ["Company Name", "Industry", "Business Type", "City", "Potential", "Score", "Research Status"]
    },

    "companies": {
        title: "Company Management",
        description: "View and manage company records collected by AI agents.",
        columns: ["Company Name", "Industry", "Website", "Country", "City", "Source"]
    },

    "contacts": {
        title: "Contact Management",
        description: "Manage buyer contacts and their verified contact information.",
        columns: ["Contact Name", "Company", "Designation", "Email", "Mobile", "Verification"]
    },

    "leads": {
        title: "Lead Management",
        description: "Monitor qualified leads, buyer interest, product requirements and lead priority.",
        columns: ["Lead ID", "Company", "Contact", "Product", "Priority", "Lead Status"]
    },

    "email-campaigns": {
        title: "Email Campaigns",
        description: "Manage email campaigns and monitor delivery and buyer responses.",
        columns: ["Campaign", "Recipient", "Subject", "Status", "Sent Date"]
    },

    "whatsapp-campaigns": {
        title: "WhatsApp Campaigns",
        description: "Manage authorized WhatsApp communication and delivery reports.",
        columns: ["Campaign", "Recipient", "Message", "Status", "Sent Date"]
    },

    "followups": {
        title: "Follow-up Management",
        description: "Monitor scheduled follow-ups. Follow-ups must stop when a buyer replies or opts out.",
        columns: ["Lead", "Contact", "Channel", "Scheduled Date", "Status"]
    },

    "voice-calling": {
        title: "AI Voice Calling Center",
        description: "Review AI calls, call summaries, buyer requirements and available recordings.",
        columns: ["Lead", "Phone Number", "Language", "Call Status", "Duration", "Call Date"]
    },

    "quotations": {
        title: "Quotation Management",
        description: "Review AI-generated quotation documents and their current status.",
        columns: ["Quotation No.", "Company", "Date", "Total Amount", "Valid Until", "Status"]
    },

    "approvals": {
        title: "Approval Center",
        description: "Review and approve quotations, pricing and important commercial decisions.",
        columns: ["Quotation No.", "Company", "Amount", "Requested Date", "Approval Status"]
    },

    "deals": {
        title: "Deal Management",
        description: "Track negotiations, deal stages, expected revenue and closure.",
        columns: ["Deal Name", "Company", "Deal Stage", "Deal Value", "Expected Closing"]
    },

    "purchase-orders": {
        title: "Purchase Order Management",
        description: "Track purchase orders received from buyers.",
        columns: ["PO Number", "Company", "PO Date", "PO Amount", "Delivery Date", "Status"]
    },

    "reports": {
        title: "Reports & Analytics",
        description: "Analyze buyer discovery, lead conversion, communication, quotations and sales performance.",
        columns: ["Report", "Description", "Last Updated"]
    },

    "agent-management": {
        title: "AI Agent Management",
        description: "Configure AI agents, their instructions, permitted tasks and execution settings.",
        columns: ["Agent Name", "Configuration", "Execution Mode", "Status"]
    },

    "user-management": {
        title: "User Management",
        description: "Manage authorized system users and their access permissions.",
        columns: ["Name", "Username", "Email", "Role", "Account Status"]
    },

    "audit-logs": {
        title: "Audit Logs",
        description: "Review important system actions, approvals and changes.",
        columns: ["User", "Action", "Table", "Record ID", "Date & Time"]
    },

    "settings": {
        title: "System Settings",
        description: "Manage system configuration and integration settings.",
        columns: ["Integration", "Configuration Status", "Last Checked"]
    }

};


// ======================================
// HTML ESCAPING
// ======================================

function escapeHTML(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// ======================================
// COMPANY FIELD NORMALIZATION
// ======================================

function getCompanyBusinessType(company) {
    return company.business_type || company.company_type || "Unknown";
}

function getCompanyPotential(company) {
    return company.potential || company.potential_level || "Insufficient Data";
}

function getCompanyScore(company) {
    return company.score ?? company.potential_score ?? 0;
}


// ======================================
// MODULE VIEW RENDERING
// ======================================

function openModule(viewName) {

    const dashboardView = document.getElementById("dashboardView");
    const moduleView = document.getElementById("moduleView");
    const topbarTitle = document.getElementById("topbarTitle");

    document.querySelectorAll(".menu-item").forEach(item => {
        item.classList.remove("active");
    });

    const selectedMenu = document.querySelector(
        `.menu-item[data-view="${viewName}"]`
    );

    if (selectedMenu) {
        selectedMenu.classList.add("active");
    }

    if (viewName === "dashboard") {

        dashboardView.hidden = false;
        moduleView.hidden = true;

        topbarTitle.textContent = "Admin Dashboard";

        sessionStorage.setItem("dashboard_active_view", "dashboard");

        return;
    }

    const module = modules[viewName];

    if (!module) {
        return;
    }

    dashboardView.hidden = true;
    moduleView.hidden = false;

    topbarTitle.textContent = module.title;

    sessionStorage.setItem("dashboard_active_view", viewName);

    // Special Buyer Discovery Module
    if (viewName === "buyer-discovery") {

        renderBuyerDiscovery();

        return;
    }

    const tableHeaders = module.columns.map(column =>
        `<th>${escapeHTML(column)}</th>`
    ).join("");

    const emptyMessage = viewName === "agent-monitoring"
        ? "Agent records will appear here when the agent execution API is connected."
        : "Records will appear here after this module's backend API is connected.";

    moduleView.innerHTML = `
        <div class="module-header">
            <div>
                <h2>${escapeHTML(module.title)}</h2>
                <p>${escapeHTML(module.description)}</p>
            </div>
        </div>

        <div class="module-status">
            <strong>Backend Integration Pending</strong>
            <p>
                This module view is ready. Actual database records and
                management actions will be enabled after its API is implemented.
            </p>
        </div>

        <div class="panel module-table-panel">
            <h3>${escapeHTML(module.title)} Records</h3>

            <div class="table-wrapper">
                <table class="module-table">
                    <thead>
                        <tr>${tableHeaders}</tr>
                    </thead>

                    <tbody>
                        <tr>
                            <td colspan="${module.columns.length}" class="empty-records">
                                ${emptyMessage}
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
    `;
}




// ======================================
// LOAD ALL DISCOVERED COMPANIES
// ======================================

async function loadAllDiscoveredCompanies() {

    const tbody = document.getElementById(
        "allDiscoveredCompaniesBody"
    );

    if (tbody) {
        tbody.innerHTML = `
            <tr>
                <td colspan="8" class="empty-records">
                    Loading companies...
                </td>
            </tr>
        `;
    }

    try {

        const response = await fetch(
            `${API_URL}/agents/buyer-discovery/companies?skip=0&limit=500`,
            {
                method: "GET",
                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Accept": "application/json"
                }
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "Unable to load companies."
            );
        }

        if (result.status !== "success") {
            throw new Error("Invalid companies API response.");
        }

        // Supports both list and wrapped response formats
        const companyData = result.data;

        buyerDiscoveryCompanies = Array.isArray(companyData)
            ? companyData
            : Array.isArray(companyData?.companies)
                ? companyData.companies
                : [];

        buyerDiscoveryTotalCompanies = Number(
            result.total_companies ??
            companyData?.total_companies ??
            buyerDiscoveryCompanies.length
        );

        // Update results summary if it is already visible
        if (buyerDiscoveryLastResult) {
            displayBuyerDiscoveryResults(buyerDiscoveryLastResult);
        } else {
            renderAllDiscoveredCompanies();
        }

    } catch (error) {

        console.error("Load Companies Error:", error);

        const currentTbody = document.getElementById(
            "allDiscoveredCompaniesBody"
        );

        if (currentTbody) {
            currentTbody.innerHTML = `
                <tr>
                    <td colspan="8" class="empty-records">
                        Unable to load companies:
                        ${escapeHTML(error.message)}
                    </td>
                </tr>
            `;
        }

    }
}


// ======================================
// RENDER ALL DISCOVERED COMPANIES
// ======================================

function renderAllDiscoveredCompanies() {

    const tbody = document.getElementById(
        "allDiscoveredCompaniesBody"
    );

    const countElement = document.getElementById(
        "allDiscoveredCompaniesCount"
    );

    if (!tbody) {
        return;
    }

    if (countElement) {
        countElement.textContent = buyerDiscoveryTotalCompanies;
    }

    if (!buyerDiscoveryCompanies.length) {

        tbody.innerHTML = `
            <tr>
                <td colspan="8" class="empty-records">
                    No discovered companies found.
                </td>
            </tr>
        `;

        return;
    }

    tbody.innerHTML = buyerDiscoveryCompanies.map(company => `

        <tr>
            <td>
                <strong>
                    ${escapeHTML(company.company_name || "Unknown")}
                </strong>
                <small class="company-id">
                    ID: ${escapeHTML(company.company_id ?? "-")}
                </small>
            </td>

            <td>${escapeHTML(company.industry || "-")}</td>

            <td>${escapeHTML(getCompanyBusinessType(company))}</td>

            <td>${escapeHTML(company.city || "-")}</td>

            <td>${escapeHTML(company.address || "-")}</td>

            <td>${escapeHTML(getCompanyPotential(company))}</td>

            <td>${escapeHTML(getCompanyScore(company))}</td>

            <td>${escapeHTML(company.research_status || "Needs Research")}</td>
        </tr>

    `).join("");

}


// ======================================
// SEARCH DISCOVERED COMPANIES
// ======================================

// ======================================
// SEARCH DISCOVERED COMPANIES
// ======================================

function searchDiscoveredCompanies() {

    const searchInput = document.getElementById(
        "companySearchInput"
    );

    const tbody = document.getElementById(
        "allDiscoveredCompaniesBody"
    );

    if (!searchInput || !tbody) {
        return;
    }

    const searchTerm = searchInput.value.trim().toLowerCase();

    const filteredCompanies = buyerDiscoveryCompanies.filter(company => {

        const searchableText = [

            company.company_name,
            company.industry,
            getCompanyBusinessType(company),
            company.city,
            company.address,
            getCompanyPotential(company),
            company.research_status

        ].join(" ").toLowerCase();

        return searchableText.includes(searchTerm);

    });

    if (!filteredCompanies.length) {

        tbody.innerHTML = `
            <tr>
                <td colspan="8" class="empty-records">
                    No matching companies found.
                </td>
            </tr>
        `;

        return;
    }

    tbody.innerHTML = filteredCompanies.map(company => `

        <tr>
            <td>
                <strong>${escapeHTML(company.company_name || "Unknown")}</strong>
                <small class="company-id">
                    ID: ${escapeHTML(company.company_id ?? "-")}
                </small>
            </td>

            <td>${escapeHTML(company.industry || "-")}</td>
            <td>${escapeHTML(getCompanyBusinessType(company))}</td>
            <td>${escapeHTML(company.city || "-")}</td>
            <td>${escapeHTML(company.address || "-")}</td>
            <td>${escapeHTML(getCompanyPotential(company))}</td>
            <td>${escapeHTML(getCompanyScore(company))}</td>
            <td>${escapeHTML(company.research_status || "Needs Research")}</td>
        </tr>

    `).join("");

}



// ======================================
// BUYER DISCOVERY FRONTEND
// ======================================

function renderBuyerDiscovery() {

    const moduleView = document.getElementById("moduleView");

    moduleView.innerHTML = `
        <div class="module-header">
            <div>
                <h2>Buyer Discovery Agent</h2>
                <p>
                    Discover potential B2B customers for steel manufacturing
                    and automobile components.
                </p>
            </div>
        </div>

        <div class="panel" style="margin-bottom:20px;">

            <h3>Discovery Configuration</h3>

            <p>
                Enter a location and search radius to discover potential
                manufacturers, distributors, stockists and fabricators.
            </p>

            <div style="
                display:grid;
                grid-template-columns:repeat(auto-fit,minmax(220px,1fr));
                gap:18px;
                margin-top:20px;
            ">

                <div>
                    <label for="discoveryLocation">
                        Search Location
                    </label>

                    <input
                        type="text"
                        id="discoveryLocation"
                        value="Pune, Maharashtra, India"
                        placeholder="Enter city or location"
                        style="
                            width:100%;
                            padding:12px;
                            margin-top:8px;
                            border:1px solid #ddd;
                            border-radius:6px;
                        "
                    >
                </div>

                <div>
                    <label for="discoveryRadius">
                        Search Radius (KM)
                    </label>

                    <input
                        type="number"
                        id="discoveryRadius"
                        value="10"
                        min="1"
                        max="50"
                        style="
                            width:100%;
                            padding:12px;
                            margin-top:8px;
                            border:1px solid #ddd;
                            border-radius:6px;
                        "
                    >
                </div>

            </div>

            <button
                id="runDiscoveryBtn"
                style="
                    margin-top:22px;
                    padding:12px 22px;
                    border:none;
                    border-radius:6px;
                    background:#ff0066;
                    color:white;
                    font-weight:600;
                    cursor:pointer;
                "
            >
                Run Buyer Discovery
            </button>

            <div
                id="discoveryMessage"
                style="margin-top:15px;"
                aria-live="polite"
            ></div>

        </div>

        <div id="discoveryResults">

            <div class="panel module-table-panel">

                <h3>
                    All Discovered Companies
                    (<span id="allDiscoveredCompaniesCount">0</span>)
                </h3>

                <input
                    type="text"
                    id="companySearchInput"
                    placeholder="Search companies..."
                    oninput="searchDiscoveredCompanies()"
                    style="padding:10px;margin:12px 0;"
                >

                <div class="table-wrapper">

                    <table class="module-table">

                        <thead>
                            <tr>
                                <th>Company Name</th>
                                <th>Industry</th>
                                <th>Business Type</th>
                                <th>City</th>
                                <th>Address</th>
                                <th>Potential</th>
                                <th>Score</th>
                                <th>Research Status</th>
                            </tr>
                        </thead>

                        <tbody id="allDiscoveredCompaniesBody">
                            <tr>
                                <td colspan="8" class="empty-records">
                                    Loading companies...
                                </td>
                            </tr>
                        </tbody>

                    </table>

                </div>

            </div>

        </div>
    `;

    document.getElementById("runDiscoveryBtn").addEventListener(
        "click",
        runBuyerDiscovery
    );

    // if (buyerDiscoveryLastResult) {
    //     displayBuyerDiscoveryResults(buyerDiscoveryLastResult);
    // }
    if (buyerDiscoveryLastResult) {
    displayBuyerDiscoveryResults(buyerDiscoveryLastResult);
    }
    loadAllDiscoveredCompanies();

}


// ======================================
// RUN BUYER DISCOVERY API
// ======================================

async function runBuyerDiscovery() {

    if (buyerDiscoveryRunning) {
        return;
    }

    const location = document.getElementById("discoveryLocation").value.trim();

    const radius = Number(
        document.getElementById("discoveryRadius").value
    );

    const button = document.getElementById("runDiscoveryBtn");
    const message = document.getElementById("discoveryMessage");

    if (location.length < 2) {

        message.innerHTML = `
            <p style="color:#dc2626;">
                Please enter a valid search location.
            </p>
        `;

        return;
    }

    if (!Number.isInteger(radius) || radius < 1 || radius > 50) {

        message.innerHTML = `
            <p style="color:#dc2626;">
                Radius must be between 1 and 50 KM.
            </p>
        `;

        return;
    }

    buyerDiscoveryRunning = true;

    button.disabled = true;
    button.textContent = "Discovery Running...";

    message.innerHTML = `
        <p style="color:#2563eb;">
            Buyer Discovery Agent is running. Please wait...
        </p>
    `;

    try {

        const response = await fetch(
            `${API_URL}/agents/buyer-discovery/run`,
            {
                method: "POST",

                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },

                body: JSON.stringify({
                    location: location,
                    radius_km: radius
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {

            const errorMessage =
                result.detail || "Buyer Discovery execution failed.";

            throw new Error(errorMessage);
        }

        if (
            result.status !== "success" ||
            !result.data ||
            result.data.status !== "success"
        ) {
            throw new Error("Invalid Buyer Discovery API response.");
        }

        buyerDiscoveryLastResult = result.data;

        message.innerHTML = `
            <p style="color:#15803d;font-weight:600;">
                Buyer Discovery completed successfully.
            </p>
            <p style="color:#666;">
                Task ID: ${escapeHTML(result.task_id)}
            </p>
        `;
        await loadAllDiscoveredCompanies();

        displayBuyerDiscoveryResults(result.data);

        await loadDashboardStats();

    } catch (error) {

        console.error("Buyer Discovery Error:", error);

        message.innerHTML = `
            <p style="color:#dc2626;font-weight:600;">
                Discovery Failed
            </p>
            <p style="color:#dc2626;">
                ${escapeHTML(error.message)}
            </p>
        `;

    } finally {

        buyerDiscoveryRunning = false;

        button.disabled = false;
        button.textContent = "Run Buyer Discovery";

    }

}



// ======================================
// DISPLAY BUYER DISCOVERY RESULTS
// ======================================


function displayBuyerDiscoveryResults(data) {

    const resultsContainer = document.getElementById(
        "discoveryResults"
    );

    if (!resultsContainer) {
        return;
    }

    // Business classification from actual database records
    const businessCounts = {};

    buyerDiscoveryCompanies.forEach(company => {

        // const type = company.business_type || "Unknown";
        const type = getCompanyBusinessType(company);
        businessCounts[type] = (businessCounts[type] || 0) + 1;

    });

    const summaryCards = [

        {
            title: "Total Results Found (Latest Search)",
            value: data.total_results_found ?? 0
        },

        {
            title: "Companies Saved (Latest Search)",
            value: data.companies_saved ?? 0
        },

        {
            title: "Total Companies in Database",
            value: buyerDiscoveryTotalCompanies
        },

        {
            title: "Duplicates Skipped",
            value: data.duplicates_skipped ?? 0
        },

        {
            title: "Irrelevant Filtered",
            value: data.irrelevant_records_filtered ?? 0
        },

        {
            title: "Records Skipped",
            value: data.records_skipped ?? 0
        }

    ];

    const summaryHTML = summaryCards.map(card => `
        <div class="stat-card">
            <p>${escapeHTML(card.title)}</p>
            <h2>${escapeHTML(card.value)}</h2>
        </div>
    `).join("");

    const businessHTML = Object.entries(businessCounts).map(
        ([type, count]) => `
            <div class="activity">
                <p>${escapeHTML(type)}</p>
                <span>${escapeHTML(count)}</span>
            </div>
        `
    ).join("");

    const pendingResearch = buyerDiscoveryCompanies.filter(
        company => company.research_status === "Needs Research"
    ).length;

    resultsContainer.innerHTML = `

        <div class="stats-grid" style="margin-bottom:20px;">
            ${summaryHTML}
        </div>

        <div class="bottom-grid">

            <div class="panel">

                <h3>Business Classification</h3>

                ${businessHTML || `
                    <p class="empty-records">
                        No business classifications available.
                    </p>
                `}

                <div class="activity">
                    <p>Total Companies</p>
                    <span>${buyerDiscoveryTotalCompanies}</span>
                </div>

                <div class="activity">
                    <p>Pending Research</p>
                    <span>${pendingResearch}</span>
                </div>

            </div>

            <div class="panel">

                <h3>Discovery Information</h3>

                <div class="activity">
                    <p>Location</p>
                    <span>${escapeHTML(data.location || "-")}</span>
                </div>

                <div class="activity">
                    <p>Radius</p>
                    <span>${escapeHTML(data.radius_km ?? "-")} KM</span>
                </div>

                <div class="activity">
                    <p>Active Products Used</p>
                    <span>${escapeHTML(data.active_products_used ?? "-")}</span>
                </div>

                <div class="activity">
                    <p>Target Industries</p>
                    <span>${escapeHTML((data.target_industries || []).length)}</span>
                </div>

            </div>

        </div>

        <div class="panel module-table-panel">

            <div style="
                display:flex;
                justify-content:space-between;
                align-items:center;
                flex-wrap:wrap;
                gap:12px;
            ">

                <h3>
                    All Discovered Companies
                    (<span id="allDiscoveredCompaniesCount">
                        ${buyerDiscoveryTotalCompanies}
                    </span>)
                </h3>

                <input
                    type="text"
                    id="companySearchInput"
                    placeholder="Search companies..."
                    oninput="searchDiscoveredCompanies()"
                    style="
                        padding:10px;
                        border:1px solid #ddd;
                        border-radius:6px;
                        max-width:260px;
                    "
                >

            </div>

            <p>
                All companies saved in the database by Buyer Discovery Agent.
            </p>

            <div class="table-wrapper">

                <table class="module-table">

                    <thead>
                        <tr>
                            <th>Company Name</th>
                            <th>Industry</th>
                            <th>Business Type</th>
                            <th>City</th>
                            <th>Address</th>
                            <th>Potential</th>
                            <th>Score</th>
                            <th>Research Status</th>
                        </tr>
                    </thead>

                    <tbody id="allDiscoveredCompaniesBody">

                        <tr>
                            <td colspan="8" class="empty-records">
                                Loading companies...
                            </td>
                        </tr>

                    </tbody>

                </table>

            </div>

        </div>

        <div class="panel" style="margin-top:20px;">

            <h3>Important Information</h3>

            <p>
                Discovery results are preliminary business records.
                Company activities, products, contact details and buying
                potential must be independently researched before outreach.
            </p>

        </div>

    `;

    renderAllDiscoveredCompanies();

}


// ======================================
// SIDEBAR NAVIGATION
// ======================================

document.querySelectorAll(".menu-item").forEach(item => {

    item.addEventListener("click", function(event) {

        event.preventDefault();

        openModule(this.dataset.view);

    });

});


// ======================================
// AUTHENTICATION CHECK
// ======================================

async function loadDashboard() {

    try {

        const response = await fetch(`${API_URL}/auth/me`, {

            method: "GET",

            headers: {
                "Authorization": `Bearer ${token}`,
                "Accept": "application/json"
            }

        });

        if (!response.ok) {
            throw new Error("Session expired");
        }

        const user = await response.json();

        if (user.role !== "Admin") {
            throw new Error("Admin access required");
        }

        document.getElementById("userName").textContent =
            user.full_name;

        document.getElementById("welcomeName").textContent =
            user.full_name;

        document.getElementById("userRole").textContent =
            user.role;

        document.querySelector(".avatar").textContent =
            user.full_name.charAt(0).toUpperCase();

        await loadDashboardStats();

        const savedView = sessionStorage.getItem("dashboard_active_view");

        openModule(
            savedView && (savedView === "dashboard" || modules[savedView])
                ? savedView
                : "dashboard"
        );

    } catch (error) {

        console.error("Authentication Error:", error);

        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user");
        sessionStorage.removeItem("dashboard_active_view");

        window.location.href = "login.html";

    }

}


// ======================================
// DASHBOARD STATISTICS API
// ======================================

async function loadDashboardStats() {

    try {

        const response = await fetch(`${API_URL}/dashboard/stats`, {

            method: "GET",

            headers: {
                "Authorization": `Bearer ${token}`,
                "Accept": "application/json"
            }

        });

        if (!response.ok) {
            throw new Error("Unable to load dashboard statistics");
        }

        const result = await response.json();

        if (result.status !== "success") {
            throw new Error("Invalid dashboard response");
        }

        const stats = result.data;

        const values = [
            stats.total_companies,
            stats.total_qualified_leads,
            stats.interested_buyers,
            stats.emails_sent,
            stats.whatsapp_sent,
            `${stats.response_rate}%`,
            stats.calls_completed,
            stats.quotations_generated,
            stats.quotations_pending,
            stats.deals_in_negotiation,
            stats.closed_deals,
            `₹${Number(stats.expected_revenue).toLocaleString("en-IN")}`
        ];

        // const statCards = document.querySelectorAll(".stat-card h2");
        const statCards = document.querySelectorAll(
            "#dashboardView .stats-grid .stat-card h2"
        );

        statCards.forEach((card, index) => {

            if (values[index] !== undefined) {
                card.textContent = values[index];
            }

        });

        const taskValues = [
            stats.agent_tasks.total,
            stats.agent_tasks.completed,
            stats.agent_tasks.running,
            stats.agent_tasks.failed
        ];

        const panels = document.querySelectorAll(".panel");

        const taskPanel = Array.from(panels).find(panel =>
            panel.querySelector("h3")?.textContent.trim() ===
            "Agent Execution Summary"
        );

        if (taskPanel) {

            const taskItems = taskPanel.querySelectorAll(".activity span");

            taskItems.forEach((item, index) => {

                if (taskValues[index] !== undefined) {
                    item.textContent = taskValues[index];
                }

            });

        }

    } catch (error) {

        console.error("Dashboard Stats Error:", error);

    }

}


// ======================================
// LOGOUT
// ======================================

document.getElementById("logoutBtn").addEventListener("click", function() {

    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user");
    sessionStorage.removeItem("dashboard_active_view");

    window.location.href = "login.html";

});


// ======================================
// LOAD APPLICATION
// ======================================

if (token) {
    loadDashboard();
}
