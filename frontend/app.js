/* SentinelAI frontend — plain JS SPA (no React/build step, per the
   environment's offline constraints — see README "Why vanilla JS?").
   Talks to the backend purely over the REST API defined in backend/app.py. */

const API = "";
const main = document.getElementById("main");
const nav = document.getElementById("nav");
const toastEl = document.getElementById("toast");

let CACHE = { initiatives: null, teams: null, technologies: null };

function toast(msg) {
  toastEl.textContent = msg;
  toastEl.classList.remove("hidden");
  setTimeout(() => toastEl.classList.add("hidden"), 3200);
}

async function api(path, opts = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

function setActiveNav(view) {
  [...nav.querySelectorAll("button[data-view]")].forEach(b => {
    b.classList.toggle("active", b.dataset.view === view);
  });
}

// ------------------------------------------------------------- routing

const VIEWS = {
  dashboard: renderDashboard,
  initiatives: renderInitiatives,
  graph: renderGraph,
  conflicts: renderConflicts,
  sequence: renderSequence,
  "new-initiative": renderNewInitiativeForm,
};

function navigate(view, param) {
  setActiveNav(view === "initiative-detail" ? "initiatives" : view);
  main.innerHTML = `<div class="loading">Loading…</div>`;
  window.scrollTo(0, 0);
  if (view === "initiative-detail") return renderInitiativeDetail(param);
  return VIEWS[view]();
}

nav.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-view]");
  if (btn) navigate(btn.dataset.view);
});

// ------------------------------------------------------------- dashboard

async function renderDashboard() {
  const [dash, initiatives] = await Promise.all([api("/api/dashboard"), api("/api/initiatives")]);
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <h2 class="section-title">Transformation Landscape</h2>
      <p class="section-sub">NovaTech Services — AI backend: <strong>${dash.ai_backend}</strong></p>
      <div class="grid cols-4">
        <div class="card stat-card"><div class="stat-label">Total Initiatives</div><div class="stat-value">${dash.total_initiatives}</div></div>
        <div class="card stat-card risk-high"><div class="stat-label">High Risk</div><div class="stat-value">${dash.high_risk}</div></div>
        <div class="card stat-card"><div class="stat-label">Active Conflicts</div><div class="stat-value">${dash.active_conflicts}</div></div>
        <div class="card stat-card"><div class="stat-label">Bottlenecks</div><div class="stat-value">${dash.bottlenecks}</div></div>
      </div>
      <div class="card" style="margin-top:20px">
        <h3 style="margin-top:0">Initiatives</h3>
        <table id="dash-table"></table>
      </div>
    </div>
  `));
  renderInitiativeTable(document.getElementById("dash-table"), initiatives);
}

function riskBadgeForCriticality(c) {
  if (c >= 4) return "HIGH";
  if (c >= 3) return "MEDIUM";
  return "LOW";
}

function renderInitiativeTable(tableEl, initiatives) {
  tableEl.innerHTML = `
    <thead><tr><th>Name</th><th>Status</th><th>Priority</th><th>Owner</th><th>Timeline</th><th>Criticality</th></tr></thead>
    <tbody>
      ${initiatives.map(i => `
        <tr class="clickable" data-id="${i.id}">
          <td><strong>${i.name}</strong></td>
          <td><span class="badge status">${i.status}</span></td>
          <td>${i.priority}</td>
          <td>${i.owner || "—"}</td>
          <td>${i.start_date || "?"} → ${i.end_date || "?"}</td>
          <td><span class="badge ${riskBadgeForCriticality(i.business_criticality)}">${i.business_criticality}/5</span></td>
        </tr>
      `).join("")}
    </tbody>
  `;
  tableEl.querySelectorAll("tr.clickable").forEach(tr => {
    tr.addEventListener("click", () => navigate("initiative-detail", tr.dataset.id));
  });
}

// ------------------------------------------------------------- initiatives list

async function renderInitiatives() {
  const initiatives = await api("/api/initiatives");
  CACHE.initiatives = initiatives;
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
          <h2 class="section-title">Initiatives</h2>
          <p class="section-sub">Full transformation portfolio. Click a row to view dependencies, risk and conflicts.</p>
        </div>
        <button class="btn" id="add-initiative-btn">+ Add Initiative</button>
      </div>
      <div class="card"><table id="init-table"></table></div>
      <div id="add-initiative-panel"></div>
    </div>
  `));
  renderInitiativeTable(document.getElementById("init-table"), initiatives);
  document.getElementById("add-initiative-btn").addEventListener("click", showAddInitiativeForm);
}

async function showAddInitiativeForm() {
  const [teams, techs, initiatives] = await Promise.all([
    api("/api/teams"), api("/api/technologies"), api("/api/initiatives")
  ]);
  const panel = document.getElementById("add-initiative-panel");
  panel.innerHTML = "";
  panel.appendChild(el(`
    <div class="card" style="margin-top:16px">
      <h3 style="margin-top:0">New Initiative (manual entry)</h3>
      <label>Name</label><input type="text" id="f-name" placeholder="e.g. Supply Chain Automation">
      <label>Description</label><textarea id="f-desc"></textarea>
      <div class="two-col">
        <div><label>Owner</label><input type="text" id="f-owner"></div>
        <div><label>Priority</label>
          <select id="f-priority"><option>High</option><option selected>Medium</option><option>Low</option></select>
        </div>
        <div><label>Start Date</label><input type="date" id="f-start"></div>
        <div><label>End Date</label><input type="date" id="f-end"></div>
        <div><label>Budget (USD)</label><input type="number" id="f-budget" value="0"></div>
        <div><label>Business Criticality (1-5)</label><input type="number" id="f-crit" min="1" max="5" value="3"></div>
      </div>
      <label>Requires Technologies</label>
      <div class="pill-row" id="f-techs">
        ${techs.map(t => `<label class="pill"><input type="checkbox" value="${t.name}" style="width:auto;display:inline;margin-right:5px">${t.name}</label>`).join("")}
      </div>
      <label>Depends on Initiatives</label>
      <div class="pill-row" id="f-deps">
        ${initiatives.map(i => `<label class="pill"><input type="checkbox" value="${i.name}" style="width:auto;display:inline;margin-right:5px">${i.name}</label>`).join("")}
      </div>
      <div style="margin-top:16px; display:flex; gap:10px;">
        <button class="btn" id="submit-initiative">Create Initiative</button>
        <button class="btn secondary" id="cancel-initiative">Cancel</button>
      </div>
    </div>
  `));

  document.getElementById("cancel-initiative").addEventListener("click", () => { panel.innerHTML = ""; });
  document.getElementById("submit-initiative").addEventListener("click", async () => {
    const name = document.getElementById("f-name").value.trim();
    if (!name) return toast("Name is required");
    const body = {
      name,
      description: document.getElementById("f-desc").value,
      owner: document.getElementById("f-owner").value,
      priority: document.getElementById("f-priority").value,
      start_date: document.getElementById("f-start").value || null,
      end_date: document.getElementById("f-end").value || null,
      budget: Number(document.getElementById("f-budget").value || 0),
      business_criticality: Number(document.getElementById("f-crit").value || 3),
      required_technologies: [...panel.querySelectorAll("#f-techs input:checked")].map(c => c.value),
      depends_on_initiatives: [...panel.querySelectorAll("#f-deps input:checked")].map(c => c.value),
    };
    try {
      await api("/api/initiatives", { method: "POST", body: JSON.stringify(body) });
      toast(`Initiative "${name}" created.`);
      navigate("initiatives");
    } catch (e) {
      toast("Error: " + e.message);
    }
  });
}

// ------------------------------------------------------------- initiative detail

async function renderInitiativeDetail(id) {
  const [detail, analysis] = await Promise.all([
    api(`/api/initiatives/${id}`),
    api(`/api/initiatives/${id}/analysis`),
  ]);
  main.innerHTML = "";
  const dep = analysis.dependency_report;

  main.appendChild(el(`
    <div>
      <span class="back-link" id="back-link">← Back to initiatives</span>
      <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:12px;">
        <div>
          <h2 class="section-title">${detail.name}</h2>
          <p class="section-sub">${detail.description || "No description provided."}</p>
        </div>
        <div style="text-align:right">
          <span class="badge ${analysis.risk_level}" style="font-size:14px;padding:6px 14px;">${analysis.risk_level} · ${analysis.risk_score}/100</span>
        </div>
      </div>

      <div class="grid cols-3" style="margin-bottom:16px">
        <div class="card"><div class="stat-label">Owner</div><div style="margin-top:6px">${detail.owner || "—"}</div></div>
        <div class="card"><div class="stat-label">Status / Priority</div><div style="margin-top:6px">${detail.status} · ${detail.priority}</div></div>
        <div class="card"><div class="stat-label">Timeline</div><div style="margin-top:6px">${detail.start_date || "?"} → ${detail.end_date || "?"}</div></div>
      </div>

      <div class="card" style="margin-bottom:16px">
        <span class="ai-tag">AI Explanation · ${analysis.ai_backend}</span>
        <div class="explanation-box">${analysis.explanation}</div>
      </div>

      <div class="two-col">
        <div class="card">
          <h3 style="margin-top:0">Direct Dependencies (${dep.direct.length})</h3>
          <ul class="subtle-list">
            ${dep.direct.map(d => `<li><strong>${d.label}</strong> <span class="evidence-chip">${d.type}</span> <span class="evidence-chip">${d.dependency_type}</span> <span class="evidence-chip">criticality ${d.criticality}</span><br><span style="color:var(--muted)">${d.reason || ""}</span></li>`).join("") || "<li>None recorded.</li>"}
          </ul>
        </div>
        <div class="card">
          <h3 style="margin-top:0">Indirect Dependencies (${dep.indirect.length})</h3>
          <ul class="subtle-list">
            ${dep.indirect.map(d => `<li><strong>${d.label}</strong> <span class="evidence-chip">${d.hops} hop(s)</span><br><span style="color:var(--muted)">${d.path.join(" → ")}</span></li>`).join("") || "<li>None.</li>"}
          </ul>
        </div>
      </div>

      <div class="two-col" style="margin-top:16px">
        <div class="card">
          <h3 style="margin-top:0">Resource Conflicts</h3>
          ${analysis.resource_conflicts.length ? `<ul class="subtle-list">${analysis.resource_conflicts.map(c => `<li><span class="badge ${c.severity}">${c.severity}</span> <strong>${c.team}</strong> at ${c.total_allocation_pct}% of capacity</li>`).join("")}</ul>` : `<p style="color:var(--muted)">No resource conflicts on this initiative's teams.</p>`}
        </div>
        <div class="card">
          <h3 style="margin-top:0">Timeline Conflicts</h3>
          ${analysis.timeline_conflicts.length ? `<ul class="subtle-list">${analysis.timeline_conflicts.map(c => `<li>${c.initiative_a} ↔ ${c.initiative_b} (${c.shared_team_count} shared team${c.shared_team_count > 1 ? "s" : ""})</li>`).join("")}</ul>` : `<p style="color:var(--muted)">No overlapping-timeline conflicts.</p>`}
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <h3 style="margin-top:0">Risk Score Breakdown</h3>
        <table>
          <thead><tr><th>Factor</th><th>Value</th><th>Points</th></tr></thead>
          <tbody>
            ${Object.entries(analysis.factors).map(([k, v]) => `<tr><td>${k.replace(/_/g, " ")}</td><td>${v.value}</td><td>${v.points}</td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `));
  document.getElementById("back-link").addEventListener("click", () => navigate("initiatives"));
}

// ------------------------------------------------------------- graph view

async function renderGraph() {
  const graph = await api("/api/graph");
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <h2 class="section-title">Dependency Graph</h2>
      <p class="section-sub">Every node is either an initiative (blue) or a technology/service (purple). An arrow A → B means A depends on B.</p>
      <div class="card"><div id="graph-holder"></div></div>
    </div>
  `));
  drawGraph(document.getElementById("graph-holder"), graph);
}

function drawGraph(container, graph) {
  const width = container.clientWidth || 1000;
  const height = 560;

  // layered layout by longest-path depth (topological levels)
  const adj = {};
  graph.nodes.forEach(n => adj[n.id] = []);
  graph.edges.forEach(e => { if (adj[e.source]) adj[e.source].push(e.target); });

  const depth = {};
  function computeDepth(id, seen) {
    if (depth[id] !== undefined) return depth[id];
    if (seen.has(id)) return 0;
    seen.add(id);
    const targets = adj[id] || [];
    const d = targets.length ? 1 + Math.max(...targets.map(t => computeDepth(t, seen))) : 0;
    depth[id] = d;
    return d;
  }
  graph.nodes.forEach(n => computeDepth(n.id, new Set()));

  const maxDepth = Math.max(...Object.values(depth), 0);
  const levels = {};
  graph.nodes.forEach(n => {
    const d = maxDepth - depth[n.id]; // invert so prerequisites (depth high) appear left
    levels[d] = levels[d] || [];
    levels[d].push(n);
  });

  const positions = {};
  const levelCount = Object.keys(levels).length || 1;
  const colWidth = width / (levelCount + 1);
  Object.keys(levels).sort((a, b) => a - b).forEach((lvl, colIdx) => {
    const nodesAtLevel = levels[lvl];
    const rowHeight = height / (nodesAtLevel.length + 1);
    nodesAtLevel.forEach((n, rowIdx) => {
      positions[n.id] = { x: colWidth * (colIdx + 1), y: rowHeight * (rowIdx + 1) };
    });
  });

  const edgeLines = graph.edges.map(e => {
    const s = positions[e.source], t = positions[e.target];
    if (!s || !t) return "";
    return `<line x1="${s.x}" y1="${s.y}" x2="${t.x}" y2="${t.y}" stroke="#3a4a6b" stroke-width="1.2" marker-end="url(#arrow)"/>`;
  }).join("");

  const nodeCircles = graph.nodes.map(n => {
    const p = positions[n.id];
    if (!p) return "";
    const color = n.type === "initiative" ? "#4f8cff" : "#7c5cff";
    const label = n.label.length > 22 ? n.label.slice(0, 20) + "…" : n.label;
    return `
      <g>
        <circle cx="${p.x}" cy="${p.y}" r="7" fill="${color}"><title>${n.label}</title></circle>
        <text x="${p.x + 10}" y="${p.y + 4}">${label}</text>
      </g>`;
  }).join("");

  container.innerHTML = `
    <svg class="graph-svg" viewBox="0 0 ${width} ${height}">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L0,6 L6,3 z" fill="#3a4a6b"/>
        </marker>
      </defs>
      ${edgeLines}
      ${nodeCircles}
    </svg>
    <div class="pill-row" style="margin-top:10px">
      <span class="pill"><span style="color:#4f8cff">●</span> Initiative</span>
      <span class="pill"><span style="color:#7c5cff">●</span> Technology / Service</span>
    </div>
  `;
}

// ------------------------------------------------------------- conflicts & bottlenecks

async function renderConflicts() {
  const [conflicts, bottlenecks] = await Promise.all([
    api("/api/analysis/conflicts"), api("/api/analysis/bottlenecks")
  ]);
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <h2 class="section-title">Conflicts &amp; Bottlenecks</h2>
      <p class="section-sub">Deterministically computed from team allocations, initiative timelines and the dependency graph.</p>

      <div class="card" style="margin-bottom:16px">
        <h3 style="margin-top:0">Resource Conflicts (team over-allocation)</h3>
        <table>
          <thead><tr><th>Team</th><th>Total Allocation</th><th>Severity</th><th>Contributing Initiatives</th></tr></thead>
          <tbody>
            ${conflicts.resource_conflicts.map(c => `
              <tr>
                <td><strong>${c.team}</strong></td>
                <td>${c.total_allocation_pct}% / ${c.capacity}%</td>
                <td><span class="badge ${c.severity}">${c.severity}</span></td>
                <td>${c.contributing_initiatives.map(i => `${i.name} (${i.allocation}%)`).join(", ")}</td>
              </tr>`).join("") || `<tr><td colspan="4">No resource conflicts.</td></tr>`}
          </tbody>
        </table>
      </div>

      <div class="card" style="margin-bottom:16px">
        <h3 style="margin-top:0">Timeline Conflicts</h3>
        <table>
          <thead><tr><th>Initiative A</th><th>Initiative B</th><th>Shared Teams</th></tr></thead>
          <tbody>
            ${conflicts.timeline_conflicts.map(c => `<tr><td>${c.initiative_a}</td><td>${c.initiative_b}</td><td>${c.shared_team_count}</td></tr>`).join("") || `<tr><td colspan="3">No timeline conflicts.</td></tr>`}
          </tbody>
        </table>
      </div>

      <div class="card">
        <h3 style="margin-top:0">Transformation Bottlenecks</h3>
        <p class="section-sub" style="margin-bottom:10px">Nodes that ${'>'}= 3 other initiatives depend on — a delay here cascades widely.</p>
        <table>
          <thead><tr><th>Node</th><th>Type</th><th>Dependent Count</th><th>Dependents</th></tr></thead>
          <tbody>
            ${bottlenecks.map(b => `<tr><td><strong>${b.label}</strong></td><td>${b.type}</td><td>${b.dependent_count}</td><td>${b.dependents.join(", ")}</td></tr>`).join("") || `<tr><td colspan="4">No bottlenecks detected.</td></tr>`}
          </tbody>
        </table>
      </div>
    </div>
  `));
}

// ------------------------------------------------------------- sequencing

async function renderSequence() {
  const sequence = await api("/api/analysis/sequence");
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <h2 class="section-title">Recommended Sequencing</h2>
      <p class="section-sub">Topological order over the dependency graph — prerequisites first, tie-broken by priority and business criticality.</p>
      <div class="card">
        <ol style="padding-left:20px; line-height:2.1">
          ${sequence.map(s => `<li><strong>${s.label}</strong> <span class="evidence-chip">${s.priority}</span> <span class="evidence-chip">criticality ${s.business_criticality}</span></li>`).join("")}
        </ol>
      </div>
    </div>
  `));
}

// ------------------------------------------------------------- new initiative / surprise record

async function renderNewInitiativeForm() {
  main.innerHTML = "";
  main.appendChild(el(`
    <div>
      <h2 class="section-title">Analyse a New Initiative</h2>
      <p class="section-sub">This is the "Surprise Record" test: describe any new initiative — real or invented — and SentinelAI will dynamically
      infer its dependencies, conflicts, bottlenecks, risk and recommended sequencing against the live NovaTech landscape. Nothing below is hard-coded to a demo script.</p>
      <div class="card">
        <label>Initiative Name</label>
        <input type="text" id="n-name" placeholder="e.g. Real-Time Fraud Detection Platform">
        <label>Description (the more detail, the better the inference)</label>
        <textarea id="n-desc" placeholder="e.g. Real-time fraud detection using transaction data, integrated with our APIs and requiring strong security and compliance controls."></textarea>
        <div class="two-col">
          <div><label>Start Date</label><input type="date" id="n-start"></div>
          <div><label>End Date</label><input type="date" id="n-end"></div>
          <div><label>Business Criticality (1-5)</label><input type="number" id="n-crit" min="1" max="5" value="4"></div>
          <div><label style="margin-top:14px"><input type="checkbox" id="n-persist" style="width:auto;display:inline;margin-right:6px">Save to portfolio if analysis looks good</label></div>
        </div>
        <button class="btn" id="n-submit" style="margin-top:16px">Analyse Impact</button>
      </div>
      <div id="n-result"></div>
    </div>
  `));

  document.getElementById("n-submit").addEventListener("click", async () => {
    const name = document.getElementById("n-name").value.trim();
    if (!name) return toast("Name is required");
    const btn = document.getElementById("n-submit");
    btn.disabled = true; btn.textContent = "Analysing…";
    try {
      const body = {
        name,
        description: document.getElementById("n-desc").value,
        start_date: document.getElementById("n-start").value || null,
        end_date: document.getElementById("n-end").value || null,
        business_criticality: Number(document.getElementById("n-crit").value || 3),
        persist: document.getElementById("n-persist").checked,
      };
      const result = await api("/api/ai/analyse-initiative", { method: "POST", body: JSON.stringify(body) });
      renderNewInitiativeResult(result);
      if (result.persisted_initiative_id) toast(`Saved as initiative #${result.persisted_initiative_id}.`);
    } catch (e) {
      toast("Error: " + e.message);
    } finally {
      btn.disabled = false; btn.textContent = "Analyse Impact";
    }
  });
}

function renderNewInitiativeResult(r) {
  const holder = document.getElementById("n-result");
  const techEntries = Object.entries(r.matched_technologies);
  const teamEntries = Object.entries(r.matched_teams);
  holder.innerHTML = "";
  holder.appendChild(el(`
    <div class="card" style="margin-top:18px">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <h3 style="margin:0">${r.name}</h3>
        <span class="badge ${r.risk_level}" style="font-size:14px;padding:6px 14px;">${r.risk_level} · ${r.risk_score}/100</span>
      </div>
      <span class="ai-tag">AI Explanation · ${r.ai_backend}</span>
      <div class="explanation-box">${r.explanation}</div>

      <div class="two-col" style="margin-top:16px">
        <div>
          <h4>Inferred Dependencies</h4>
          ${techEntries.length ? `<ul class="subtle-list">${techEntries.map(([t, kws]) => `<li><strong>${t}</strong><br><span style="color:var(--muted)">matched on: ${kws.join(", ")}</span></li>`).join("")}</ul>` : `<p style="color:var(--muted)">None inferred from the description — try adding more detail.</p>`}
        </div>
        <div>
          <h4>Inferred Team Requirements</h4>
          ${teamEntries.length ? `<ul class="subtle-list">${teamEntries.map(([t, kws]) => `<li><strong>${t}</strong><br><span style="color:var(--muted)">matched on: ${kws.join(", ")}</span></li>`).join("")}</ul>` : `<p style="color:var(--muted)">None inferred.</p>`}
        </div>
      </div>

      <div class="two-col" style="margin-top:16px">
        <div>
          <h4>Impacted Existing Initiatives</h4>
          ${r.dependent_initiatives.length ? `<div class="pill-row">${r.dependent_initiatives.map(i => `<span class="pill">${i}</span>`).join("")}</div>` : `<p style="color:var(--muted)">None.</p>`}
        </div>
        <div>
          <h4>Bottlenecks Touched</h4>
          ${r.bottlenecks_touched.length ? `<div class="pill-row">${r.bottlenecks_touched.map(i => `<span class="pill">${i}</span>`).join("")}</div>` : `<p style="color:var(--muted)">None.</p>`}
        </div>
      </div>

      <div style="margin-top:16px">
        <h4>Resource Conflicts If Added</h4>
        ${r.resource_conflicts.length ? `<ul class="subtle-list">${r.resource_conflicts.map(c => `<li><span class="badge ${c.severity}">${c.severity}</span> <strong>${c.team}</strong> would reach ${c.total_allocation_pct}% allocation</li>`).join("")}</ul>` : `<p style="color:var(--muted)">No team is pushed over capacity.</p>`}
      </div>

      ${r.recommended_sequence_note ? `<div class="explanation-box" style="margin-top:16px">${r.recommended_sequence_note}</div>` : ""}
    </div>
  `));
}

// ------------------------------------------------------------- boot

navigate("dashboard");
