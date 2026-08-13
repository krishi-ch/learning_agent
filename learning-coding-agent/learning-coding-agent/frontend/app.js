const API = "";

const chatWindow = document.getElementById("chat-window");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const clarifyingBox = document.getElementById("clarifying-box");
const resetBtn = document.getElementById("reset-btn");

// ---- Tabs -----------------------------------------------------------
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "dashboard") loadProfile();
    if (btn.dataset.tab === "history") loadHistory();
  });
});

// ---- Chat -------------------------------------------------------------
function addMessage(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  chatWindow.appendChild(div);
  chatWindow.scrollTop = chatWindow.scrollHeight;
  return div;
}

function addAssistantMessage(response, preferencesUsed) {
  const div = document.createElement("div");
  div.className = "msg assistant";
  div.textContent = response;

  if (preferencesUsed && preferencesUsed.length) {
    const chips = document.createElement("div");
    chips.className = "msg-prefs";
    preferencesUsed.forEach((p) => {
      const chip = document.createElement("span");
      chip.className = "pref-chip";
      chip.textContent = `${p.category}: ${p.value} (${Math.round(p.confidence * 100)}%)`;
      chips.appendChild(chip);
    });
    div.appendChild(chips);
  }

  const row = document.createElement("div");
  row.className = "feedback-row";
  const acceptBtn = document.createElement("button");
  acceptBtn.textContent = "👍 Accept";
  const rejectBtn = document.createElement("button");
  rejectBtn.textContent = "👎 Reject";

  const sendFeedback = async (action) => {
    acceptBtn.classList.add("used");
    rejectBtn.classList.add("used");
    await fetch(`${API}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, preferences_used: preferencesUsed || [] }),
    });
    addMessage("system", `Feedback recorded: ${action}`);
  };

  acceptBtn.addEventListener("click", () => sendFeedback("accept"));
  rejectBtn.addEventListener("click", () => sendFeedback("reject"));
  row.appendChild(acceptBtn);
  row.appendChild(rejectBtn);
  div.appendChild(row);

  chatWindow.appendChild(div);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;
  addMessage("user", message);
  chatInput.value = "";
  clarifyingBox.classList.add("hidden");

  const typing = addMessage("system", "thinking...");

  try {
    const res = await fetch(`${API}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await res.json();
    typing.remove();
    addAssistantMessage(data.response, data.preferences_used);

    if (data.clarifying_question) {
      clarifyingBox.textContent = `🤔 ${data.clarifying_question.question}`;
      clarifyingBox.classList.remove("hidden");
    }
  } catch (err) {
    typing.remove();
    addMessage("system", "Error reaching the agent. Is the backend running?");
    console.error(err);
  }
});

resetBtn.addEventListener("click", async () => {
  if (!confirm("This will erase the learned developer profile. Continue?")) return;
  await fetch(`${API}/profile/reset`, { method: "POST" });
  chatWindow.innerHTML = "";
  addMessage("system", "Profile reset. Starting fresh.");
});

// ---- Dashboard --------------------------------------------------------
async function loadProfile() {
  const container = document.getElementById("profile-bars");
  container.innerHTML = "<div class='empty-state'>Loading...</div>";
  const res = await fetch(`${API}/profile`);
  const profile = await res.json();

  if (!Object.keys(profile).length) {
    container.innerHTML = "<div class='empty-state'>No learned preferences yet. Chat with the agent and give it feedback to start building a profile.</div>";
    return;
  }

  container.innerHTML = "";
  for (const [category, values] of Object.entries(profile)) {
    const catDiv = document.createElement("div");
    catDiv.className = "profile-category";
    const title = document.createElement("div");
    title.className = "profile-category-title";
    title.textContent = category;
    catDiv.appendChild(title);

    const sorted = Object.entries(values).sort((a, b) => b[1] - a[1]);
    for (const [value, confidence] of sorted) {
      const row = document.createElement("div");
      row.className = "tape-row";
      const pct = Math.round(confidence * 100);
      const color = confidence >= 0.5 ? "var(--positive)" : "var(--negative)";
      row.innerHTML = `
        <div class="tape-label">${value}</div>
        <div class="tape-track"><div class="tape-fill" style="width:${pct}%;background:${color}"></div></div>
        <div class="tape-pct">${pct}%</div>
      `;
      catDiv.appendChild(row);
    }
    container.appendChild(catDiv);
  }
}

// ---- History ------------------------------------------------------------
async function loadHistory() {
  const tbody = document.querySelector("#history-table tbody");
  tbody.innerHTML = "<tr><td colspan='6' class='empty-state'>Loading...</td></tr>";
  const res = await fetch(`${API}/learning-history?limit=50`);
  const events = await res.json();

  if (!events.length) {
    tbody.innerHTML = "<tr><td colspan='6' class='empty-state'>No learning events yet.</td></tr>";
    return;
  }

  tbody.innerHTML = "";
  events.forEach((e) => {
    const tr = document.createElement("tr");
    const deltaClass = e.delta >= 0 ? "delta-pos" : "delta-neg";
    const time = new Date(e.timestamp).toLocaleTimeString();
    tr.innerHTML = `
      <td>${time}</td>
      <td>${e.category}</td>
      <td>${e.value}</td>
      <td>${e.old_confidence.toFixed(2)}</td>
      <td class="${deltaClass}">${e.new_confidence.toFixed(2)}</td>
      <td>${e.feedback_type}</td>
    `;
    tbody.appendChild(tr);
  });
}

addMessage("system", "Fresh agent -- ask it to build something, then tell it your preferences.");
