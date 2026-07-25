const API_BASE = "/api";

const els = {
  statWaiting: document.getElementById("stat-waiting"),
  statProcessed: document.getElementById("stat-processed"),
  clock: document.getElementById("server-clock"),
  banner: document.getElementById("banner"),
  nowCard: document.getElementById("now-card"),
  btnProcess: document.getElementById("btn-process"),
  addForm: document.getElementById("add-form"),
  jobName: document.getElementById("job-name"),
  jobPriority: document.getElementById("job-priority"),
  priorityReadout: document.getElementById("priority-readout"),
  formError: document.getElementById("form-error"),
  queueList: document.getElementById("queue-list"),
  historyList: document.getElementById("history-list"),
};

let dispatchedCount = 0;

// ---------- Helpers ----------

function urgencyColor(priority) {
  // 1-10 -> cold blue through amber to critical red
  if (priority <= 2) return "#3d8bfd";
  if (priority <= 4) return "#4fb0c9";
  if (priority <= 6) return "#ffb020";
  if (priority <= 8) return "#ff6b3d";
  return "#ff4d4d";
}

function formatTime(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function showBanner(message, kind) {
  els.banner.textContent = message;
  els.banner.className = `banner ${kind}`;
  els.banner.classList.remove("hidden");
  clearTimeout(showBanner._t);
  showBanner._t = setTimeout(() => els.banner.classList.add("hidden"), 3500);
}

async function api(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

// ---------- Rendering ----------

function renderNowCard(job) {
  if (!job) {
    els.nowCard.className = "now-card empty";
    els.nowCard.style.removeProperty("--urgency-color");
    els.nowCard.innerHTML = `<p class="now-empty-text">Queue is clear. No jobs waiting.</p>`;
    els.btnProcess.disabled = true;
    return;
  }
  const color = urgencyColor(job.priority);
  els.nowCard.className = "now-card";
  els.nowCard.style.setProperty("--urgency-color", color);
  els.nowCard.innerHTML = `
    <div class="now-ticket-id">TICKET #${String(job.id).padStart(4, "0")}</div>
    <div class="now-name">${escapeHtml(job.name)}</div>
    <div class="now-gauge-row">
      ${gaugeHtml(job.priority)}
    </div>
  `;
  els.btnProcess.disabled = false;
}

function gaugeHtml(priority) {
  const pct = (priority / 10) * 100;
  const color = urgencyColor(priority);
  return `
    <div class="gauge-track" style="flex:1">
      <div class="gauge-fill" style="width:${pct}%; background:${color};"></div>
    </div>
    <span class="gauge-num">${priority}</span>
  `;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function renderQueue(jobs) {
  els.statWaiting.textContent = jobs.length;

  if (jobs.length === 0) {
    els.queueList.innerHTML = `<p class="queue-empty">No jobs waiting yet. Add a ticket to get started.</p>`;
    renderNowCard(null);
    return;
  }

  renderNowCard(jobs[0]);

  els.queueList.innerHTML = jobs
    .map((job, i) => {
      const priorityOptions = Array.from({ length: 10 }, (_, n) => n + 1)
        .map((p) => `<option value="${p}" ${p === job.priority ? "selected" : ""}>${p}</option>`)
        .join("");
      return `
        <div class="ticket-row ${i === 0 ? "top" : ""}" data-id="${job.id}">
          <span class="ticket-id">#${String(job.id).padStart(4, "0")}</span>
          <span class="ticket-name" title="${escapeHtml(job.name)}">${escapeHtml(job.name)}</span>
          <span class="gauge-wrap">${gaugeHtml(job.priority)}</span>
          <select class="priority-select" data-id="${job.id}" aria-label="Change priority for ${escapeHtml(job.name)}">
            ${priorityOptions}
          </select>
          <span class="ticket-time">${formatTime(job.created_at)}</span>
        </div>
      `;
    })
    .join("");

  els.queueList.querySelectorAll(".priority-select").forEach((sel) => {
    sel.addEventListener("change", (e) => {
      const id = e.target.getAttribute("data-id");
      modifyPriority(id, parseInt(e.target.value, 10));
    });
  });
}

function renderHistory(jobs) {
  els.statProcessed.textContent = jobs.length;
  if (jobs.length === 0) {
    els.historyList.innerHTML = `<p class="queue-empty">Nothing dispatched yet.</p>`;
    return;
  }
  els.historyList.innerHTML = jobs
    .map(
      (job) => `
        <div class="history-row">
          <span class="ticket-id">#${String(job.id).padStart(4, "0")}</span>
          <span class="history-name" title="${escapeHtml(job.name)}">${escapeHtml(job.name)}</span>
          <span class="history-priority">P${job.priority}</span>
          <span class="history-time">${formatTime(job.processed_at)}</span>
        </div>
      `
    )
    .join("");
}

// ---------- Data loading ----------

async function refreshQueue() {
  try {
    const jobs = await api("/jobs");
    renderQueue(jobs);
  } catch (err) {
    showBanner(err.message, "error");
  }
}

async function refreshHistory() {
  try {
    const jobs = await api("/jobs/history?limit=20");
    renderHistory(jobs);
  } catch (err) {
    showBanner(err.message, "error");
  }
}

async function refreshAll() {
  await Promise.all([refreshQueue(), refreshHistory()]);
}

// ---------- Actions ----------

async function addJob(name, priority) {
  await api("/jobs", {
    method: "POST",
    body: JSON.stringify({ name, priority }),
  });
  showBanner(`Ticket added — ${name}`, "success");
  await refreshQueue();
}

async function processNextJob() {
  try {
    const job = await api("/jobs/process", { method: "POST" });
    showBanner(`Dispatched — ${job.name}`, "success");
    await refreshAll();
  } catch (err) {
    showBanner(err.message, "error");
  }
}

async function modifyPriority(id, priority) {
  try {
    await api(`/jobs/${id}/priority`, {
      method: "PATCH",
      body: JSON.stringify({ priority }),
    });
    await refreshQueue();
  } catch (err) {
    showBanner(err.message, "error");
  }
}

// ---------- Events ----------

els.jobPriority.addEventListener("input", () => {
  els.priorityReadout.textContent = els.jobPriority.value;
});

els.addForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  els.formError.classList.add("hidden");
  const name = els.jobName.value.trim();
  const priority = parseInt(els.jobPriority.value, 10);

  if (!name) {
    els.formError.textContent = "Enter a job name.";
    els.formError.classList.remove("hidden");
    return;
  }

  try {
    await addJob(name, priority);
    els.jobName.value = "";
    els.jobPriority.value = 5;
    els.priorityReadout.textContent = "5";
    els.jobName.focus();
  } catch (err) {
    els.formError.textContent = err.message;
    els.formError.classList.remove("hidden");
  }
});

els.btnProcess.addEventListener("click", processNextJob);

function tickClock() {
  els.clock.textContent = new Date().toLocaleTimeString();
}

// ---------- Init ----------

tickClock();
setInterval(tickClock, 1000);
refreshAll();
setInterval(refreshAll, 5000); // keep the board in sync if opened in multiple tabs