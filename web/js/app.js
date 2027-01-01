/* ============================================================
   AKILI — Command Center
   All data from GET /api/status; commands via POST /api/command.
   ============================================================ */

"use strict";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const AGENT_ICONS = {
  SHIELD: "i-shield", PULSE: "i-pulse", REACH: "i-reach",
  INTEL: "i-intel", AMPLIFY: "i-amplify", AKILI: "i-bolt",
};

/* ── Clock + greeting ─────────────────────────────────── */
function tick() {
  const now = new Date();
  const h = now.getHours();
  $("greet").textContent =
    h < 12 ? "Good morning," : h < 17 ? "Good afternoon," : "Good evening,";
  $("clock").textContent =
    now.toLocaleDateString("en-CA", { weekday: "long", year: "numeric", month: "long", day: "numeric" }) +
    "  ·  " +
    now.toLocaleTimeString("en-CA", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: true });
}
tick();
setInterval(tick, 1000);

/* ── Count-up ─────────────────────────────────────────── */
function countUp(el, target, dur = 700) {
  let start = null;
  function step(ts) {
    if (!start) start = ts;
    const p = Math.min((ts - start) / dur, 1);
    const ease = 1 - Math.pow(1 - p, 4);
    el.textContent = Math.round(ease * target);
    if (p < 1) requestAnimationFrame(step);
    else el.textContent = target;
  }
  requestAnimationFrame(step);
}

/* ── Rail scrollspy ───────────────────────────────────── */
const navBtns = [...document.querySelectorAll(".rail-nav")];
navBtns.forEach((b) =>
  b.addEventListener("click", () => {
    $(b.dataset.target)?.scrollIntoView({ behavior: "smooth", block: "start" });
  })
);
const spy = new IntersectionObserver(
  (entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      navBtns.forEach((b) => b.classList.toggle("on", b.dataset.target === e.target.id));
    });
  },
  { root: $("body"), threshold: 0.15 }
);
["sec-overview", "sec-agents", "sec-activity", "sec-platforms", "sec-repos", "sec-console"]
  .forEach((id) => { const el = $(id); if (el) spy.observe(el); });

/* ── Feed coloring ────────────────────────────────────── */
const SOURCE_COLORS = {
  SHIELD: "#E8A13D", PULSE: "#6B9BD1", REACH: "#4FA97E",
  INTEL: "#B97A22", AMPLIFY: "#D96A4E",
};
function srcColor(s) {
  const up = (s || "").toUpperCase();
  for (const k of Object.keys(SOURCE_COLORS)) if (up.includes(k)) return SOURCE_COLORS[k];
  return "var(--color-slate-deep)";
}

/* ── Agents ───────────────────────────────────────────── */
let agentsBuilt = false;
function buildAgents(agents) {
  const list = $("agentsList");
  list.innerHTML = agents.map((a) => `
    <div class="agent" data-agent="${esc(a.name)}">
      <div class="agent-icon"><svg><use href="#${AGENT_ICONS[a.name] || "i-bolt"}"/></svg></div>
      <div class="agent-body">
        <div class="agent-name">${esc(a.name)}</div>
        <div class="agent-desc">${esc(a.desc)}</div>
      </div>
      <div class="agent-right">
        <span class="agent-status"><i></i>${esc(a.status || "active")}</span>
        <span class="agent-chevron"><svg><use href="#i-chevron"/></svg></span>
      </div>
      <div class="agent-detail">
        <div class="agent-tasks">
          ${a.tasks.map((t) => `<div class="agent-task">${esc(t)}</div>`).join("")}
        </div>
        <div class="agent-detail-foot">
          <span class="agent-model">${esc(a.model || "")}</span>
          <button class="agent-run" data-cmd="${esc(a.command)}">Run — ${esc(a.command_label || "default task")}</button>
        </div>
      </div>
    </div>`).join("");

  list.querySelectorAll(".agent").forEach((card) =>
    card.addEventListener("click", (e) => {
      if (e.target.closest(".agent-run")) return;
      card.classList.toggle("open");
    })
  );
  list.querySelectorAll(".agent-run").forEach((btn) =>
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      $("cmdIn").value = btn.dataset.cmd;
      $("cmdIn").focus();
      $("sec-console").scrollIntoView({ behavior: "smooth" });
    })
  );
  agentsBuilt = true;
}

/* ── Status fetch ─────────────────────────────────────── */
async function fetchStatus() {
  let d;
  try {
    d = await fetch("/api/status").then((r) => r.json());
  } catch (e) {
    $("liveDot").classList.remove("pulse");
    $("liveDot").style.background = "var(--color-fail)";
    return;
  }
  $("liveDot").style.background = "var(--color-ok)";
  $("liveDot").classList.add("pulse");

  $("uptimeBadge").textContent = d.uptime || "—";
  $("tsNote").textContent = d.timestamp || "";
  $("ownerName").textContent = d.owner_first ? d.owner_first + "." : "operator.";
  $("location").textContent = d.location || "—";
  $("host").textContent = d.website_host || "—";

  /* metrics */
  countUp($("mAccounts"), d.account_count ?? 0);
  countUp($("mAgents"), d.agent_count ?? 0);
  $("mAgentsSub").textContent = (d.agents || []).map((a) => a.name).join(" · ") || "—";
  countUp($("mRepos"), d.repo_count ?? 0);
  $("mReposSub").textContent = (d.gh_org || "—") + " monitored";
  countUp($("mConnected"), d.integrations_connected ?? 0);
  $("mConnectedSub").textContent = `of ${d.integrations_total ?? 0} live`;
  $("integChip").textContent = `${d.integrations_connected ?? 0}/${d.integrations_total ?? 0} integrations`;
  $("integNote").textContent = `${d.integrations_connected ?? 0}/${d.integrations_total ?? 0} live`;
  $("agentsChip").textContent = `${d.agent_count ?? 0} agents active`;

  /* agents (build once) */
  if (!agentsBuilt && d.agents?.length) buildAgents(d.agents);

  /* feed */
  const feed = $("feed");
  if (d.activity?.length) {
    feed.innerHTML = [...d.activity].reverse().slice(0, 12).map((a) => `
      <div class="feed-row">
        <div class="feed-dot" style="background:${srcColor(a.source)}"></div>
        <div class="feed-text"><b>${esc(a.source)}</b> — ${esc(a.msg)}</div>
        <div class="feed-ts">${esc(a.ts)}</div>
      </div>`).join("");
  } else if (feed.dataset.had !== "1") {
    feed.innerHTML = '<div class="feed-empty">No activity yet — agents will report here.</div>';
  }
  feed.dataset.had = "1";

  /* integrations */
  if (d.integrations) {
    $("integGrid").innerHTML = Object.entries(d.integrations).map(([k, v]) => `
      <div class="integ" title="${esc(v.handle)}">
        <div class="integ-sym">${esc(v.mark || k.slice(0, 2).toUpperCase())}</div>
        <div class="integ-info">
          <div class="integ-name">${esc(v.label)}</div>
          <div class="integ-handle">${esc(v.handle)}</div>
        </div>
        <div class="integ-badge ${v.ok ? "badge-on" : "badge-off"}">${v.ok ? "LIVE" : "OFF"}</div>
      </div>`).join("");
  }

  /* repos */
  if (d.repos) {
    $("repoNote").textContent = `${d.repos.length} in ${d.gh_org || "org"}`;
    $("reposGrid").innerHTML = d.repos.map((r) => `
      <div class="repo" data-cmd="${esc(r)} repo status and recent commits">
        <span class="repo-name">${esc(r)}</span>
        <span class="repo-arrow">›</span>
      </div>`).join("");
    $("reposGrid").querySelectorAll(".repo").forEach((el) =>
      el.addEventListener("click", () => {
        $("cmdIn").value = el.dataset.cmd;
        $("cmdIn").focus();
      })
    );
  }

  /* streak */
  if (d.snapchat_streak) {
    $("streakVal").textContent = d.snapchat_streak.streak ?? 0;
    $("totalDays").textContent = d.snapchat_streak.total_days ?? 0;
    if (d.snapchat_streak.last_posted && d.snapchat_streak.last_posted !== "—")
      $("lastPosted").textContent = "Last posted: " + d.snapchat_streak.last_posted;
  }

  /* quick commands (build once) */
  if (d.quick_commands && !$("cmdChips").dataset.built) {
    $("cmdChips").innerHTML = d.quick_commands
      .map((c) => `<div class="cmd-chip" data-cmd="${esc(c.cmd)}">${esc(c.label)}</div>`)
      .join("");
    $("cmdChips").querySelectorAll(".cmd-chip").forEach((el) =>
      el.addEventListener("click", () => {
        $("cmdIn").value = el.dataset.cmd;
        $("cmdIn").focus();
      })
    );
    $("cmdChips").dataset.built = "1";
  }
}

/* ── Command ──────────────────────────────────────────── */
const SECRET_KEY = "akili_api_secret";

function showResp(html) {
  const r = $("resp");
  r.innerHTML = html;
  r.classList.add("show");
}

async function fire() {
  const input = $("cmdIn");
  const cmd = input.value.trim();
  if (!cmd) return;

  const fireBtn = $("cmdFire");
  fireBtn.disabled = true;
  showResp(`<div class="resp-loading"><div class="spinner"></div><span>Dispatching…</span></div>`);

  const secret = localStorage.getItem(SECRET_KEY) || "";
  try {
    const res = await fetch("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: cmd, secret }),
    });
    const data = await res.json();

    if (res.status === 401) {
      $("secretRow").classList.add("show");
      $("secretIn").focus();
      showResp(`<div class="resp-head"><span class="resp-agent resp-agent--fail">AUTH</span></div>
        <div class="resp-body">Command needs AKILI_API_SECRET — enter it below (stored in this browser only).</div>`);
    } else if (res.status === 503) {
      showResp(`<div class="resp-head"><span class="resp-agent resp-agent--fail">CONFIG</span></div>
        <div class="resp-body">${esc(data.error || "AKILI_API_SECRET is not configured on the server.")}</div>`);
    } else if (!res.ok) {
      showResp(`<div class="resp-head"><span class="resp-agent resp-agent--fail">ERROR</span></div>
        <div class="resp-body">${esc(data.error || res.statusText)}</div>`);
    } else {
      showResp(`<div class="resp-head"><span class="resp-agent">${esc(data.agent)}</span></div>
        <div class="resp-body">${esc(data.response)}</div>`);
      input.value = "";

      /* echo into the feed */
      const feed = $("feed");
      const row = document.createElement("div");
      row.className = "feed-row";
      row.innerHTML = `
        <div class="feed-dot" style="background:var(--color-signal)"></div>
        <div class="feed-text"><b>YOU</b> — ${esc(cmd.slice(0, 80))}</div>
        <div class="feed-ts">now</div>`;
      feed.prepend(row);
      while (feed.children.length > 14) feed.removeChild(feed.lastChild);
    }
  } catch (e) {
    showResp(`<div class="resp-head"><span class="resp-agent resp-agent--fail">OFFLINE</span></div>
      <div class="resp-body">Could not reach /api/command — is the web server running?</div>`);
  } finally {
    fireBtn.disabled = false;
  }
}

$("cmdFire").addEventListener("click", fire);
$("cmdIn").addEventListener("keydown", (e) => { if (e.key === "Enter") fire(); });
$("secretSave").addEventListener("click", () => {
  const v = $("secretIn").value.trim();
  if (v) {
    localStorage.setItem(SECRET_KEY, v);
    $("secretRow").classList.remove("show");
    $("secretIn").value = "";
    $("cmdIn").focus();
  }
});
$("healthBtn").addEventListener("click", () => {
  $("cmdIn").value = "health check all platforms";
  $("sec-console").scrollIntoView({ behavior: "smooth" });
  fire();
});

/* ── Init ─────────────────────────────────────────────── */
fetchStatus();
setInterval(fetchStatus, 15000);
