const API_BASE = window.UAI_API_BASE || "http://localhost:8000";
const modal = document.querySelector("#onboarding-modal");
const modalNext = document.querySelector("#modal-next");
const modalTitle = document.querySelector("#modal-title");
const modalCopy = document.querySelector("#modal-copy");
const modalBody = document.querySelector("#modal-body");
const stepCount = document.querySelector(".step-count");
const progress = [...document.querySelectorAll(".modal-progress span")];
const reviewModal = document.querySelector("#trade-review-modal");
const toast = document.querySelector("#toast");
let currentStep = 1;
let toastTimer;
let currentProposal = null;

function money(value) {
  return `$${Number(value || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

const stepViews = [
  {
    title: "Connect your exchange",
    copy: "Keys stay on your machine. Start with read-only access; they are not sent to research or proposal endpoints.",
    html: `<label>Exchange<select id="exchange"><option>OK-EX</option><option>Binance</option><option>Kraken</option></select></label><label>API key<input id="api-key" type="text" placeholder="Stored locally only"></label><label>API secret<input id="api-secret" type="password" placeholder="Stored locally only"></label><label class="checkline"><input id="read-only" type="checkbox" checked> Read-only mode (recommended)</label>`
  },
  {
    title: "Choose your markets",
    copy: "This connected flow scans BTC-USDT only, matching your long-only futures strategy.",
    html: `<div class="pair-picker"><button class="pair-choice selected" data-pair="BTC-USDT">BTC / USDT <span>OK</span></button></div><p class="modal-note">The strategy is long-only and uses the weekly box with 4h confirmation.</p>`
  },
  {
    title: "Give Atlas a starting point",
    copy: "Describe your idea or upload supporting material. Atlas will scan historical candles and show a proposal before anything executes.",
    html: `<textarea id="strategy-text" class="strategy-text" placeholder="Long-only BTC weekly box breakout with bullish 4h confirmation, 3R–5R target, and strict account risk."></textarea><button class="upload-cta modal-upload">＋ Upload a notebook or strategy tool</button><div class="safe-note">✦ Atlas will create a proposal, not an order.</div>`
  }
];

function showToast(title, copy) {
  document.querySelector("#toast-title").textContent = title;
  document.querySelector("#toast-copy").textContent = copy;
  toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.add("hidden"), 4200);
}

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || body.reason || "Backend request failed.");
  return body;
}

async function loadPaperState() {
  try {
    const [accountResponse, positionsResponse] = await Promise.all([
      api("/api/paper/account"),
      api("/api/paper/positions")
    ]);
    document.querySelector("#portfolio-equity").firstChild.textContent = money(accountResponse.equity);
    document.querySelector("#available-balance").textContent = money(accountResponse.cash_balance);
    document.querySelector("#realized-pnl").textContent = `${accountResponse.realized_pnl >= 0 ? "+" : ""}${money(accountResponse.realized_pnl)}`;
    document.querySelector("#open-positions").textContent = accountResponse.open_positions;
    document.querySelector("#fees-paid").textContent = money(accountResponse.fees_paid);
    renderPositions(positionsResponse.positions || []);
  } catch (error) {
    showToast("Paper broker unavailable", "Start the FastAPI backend to load the persistent account.");
  }
}

function renderPositions(positions) {
  const table = document.querySelector("#positions-table");
  if (!table) return;
  const head = table.querySelector(".table-head");
  table.innerHTML = "";
  if (head) table.appendChild(head);
  if (!positions.length) {
    const empty = document.createElement("div");
    empty.className = "table-row";
    empty.innerHTML = "<span>No open paper positions</span><span>Scan for a setup to begin</span>";
    table.appendChild(empty);
    return;
  }
  positions.forEach(position => {
    const row = document.createElement("div");
    row.className = "table-row";
    const pnl = Number(position.unrealized_pnl || 0);
    row.innerHTML = `<span class="pair"><b class="coin btc">BTC</b><strong>${position.pair}</strong></span><span><b class="strategy-tag blue">Action Rider</b></span><span>${money(position.quantity * position.entry_price)}</span><span class="${pnl >= 0 ? "positive" : "negative"}">${pnl >= 0 ? "+" : ""}${money(pnl)}</span><span>${money(position.mark_price)}</span>`;
    table.appendChild(row);
  });
}

function openOnboarding() {
  currentStep = 1;
  renderStep();
  modal.classList.remove("hidden");
}

function renderStep() {
  const step = stepViews[currentStep - 1];
  modalTitle.textContent = step.title;
  modalCopy.textContent = step.copy;
  modalBody.innerHTML = step.html;
  stepCount.textContent = `Step ${currentStep} of 3`;
  progress.forEach((item, index) => item.classList.toggle("active", index < currentStep));
  modalNext.innerHTML = currentStep === 3 ? "Scan BTC setup <span>→</span>" : "Continue <span>→</span>";
  if (currentStep === 3) {
    document.querySelector(".modal-upload").addEventListener("click", () => document.querySelector("#file-input").click());
  }
}

async function scanForSetup() {
  modalNext.disabled = true;
  showToast("Atlas is scanning", "Fetching BTC candles and checking the weekly box breakout.");
  try {
    const response = await api("/api/paper/scan", {
      method: "POST",
      body: JSON.stringify({ symbol: "BTC-USDT", lookback_weeks: 12 })
    });
    modal.classList.add("hidden");
    if (response.status === "no_setup") {
      showToast("No trade proposal", response.reason);
      return;
    }
    openReview(response.proposal);
  } catch (error) {
    showToast("Backend unavailable", `${error.message} Start the API at http://localhost:8000.`);
  } finally {
    modalNext.disabled = false;
  }
}

function openReview(proposal) {
  currentProposal = proposal;
  const money = value => Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 });
  document.querySelector("#review-pair").textContent = proposal.pair;
  document.querySelector("#review-rr").textContent = `${Number(proposal.risk_r).toFixed(2)}R`;
  document.querySelector("#review-entry").textContent = money(proposal.entry);
  document.querySelector("#review-stop").textContent = money(proposal.stop);
  document.querySelector("#review-target").textContent = money(proposal.target);
  document.querySelector("#review-win-rate").textContent = `${Number(proposal.win_rate_pct).toFixed(1)}%`;
  document.querySelector("#review-trades").textContent = proposal.backtest_trades;
  document.querySelector("#review-apr").textContent = proposal.apr_estimate_pct == null ? "Not enough data" : `${Number(proposal.apr_estimate_pct).toFixed(1)}% est.`;
  document.querySelector("#review-explanation").textContent = proposal.explanation;
  document.querySelector("#review-confirmation").value = "";
  document.querySelector("#review-status").textContent = `Expires ${new Date(proposal.expires_at).toLocaleTimeString()}`;
  reviewModal.classList.remove("hidden");
}

document.querySelector("#new-run").addEventListener("click", openOnboarding);
document.querySelector("#close-modal").addEventListener("click", () => modal.classList.add("hidden"));
document.querySelector("#close-review").addEventListener("click", () => reviewModal.classList.add("hidden"));
modal.addEventListener("click", event => { if (event.target === modal) modal.classList.add("hidden"); });
reviewModal.addEventListener("click", event => { if (event.target === reviewModal) reviewModal.classList.add("hidden"); });

modalNext.addEventListener("click", () => {
  if (currentStep < 3) {
    currentStep += 1;
    renderStep();
  } else {
    scanForSetup();
  }
});

document.querySelector("#confirm-review").addEventListener("click", async () => {
  if (!currentProposal) return;
  const phrase = document.querySelector("#review-confirmation").value.trim();
  if (phrase !== currentProposal.confirmation_phrase) {
    document.querySelector("#review-status").textContent = "Exact phrase does not match";
    showToast("Confirmation not accepted", "Type the exact phrase shown in the proposal.");
    return;
  }
  const button = document.querySelector("#confirm-review");
  button.disabled = true;
  try {
    await api(`/api/paper/proposals/${currentProposal.id}/confirm`, {
      method: "POST",
      body: JSON.stringify({ confirmation_phrase: phrase })
    });
    const executed = await api(`/api/paper/proposals/${currentProposal.id}/execute`, { method: "POST" });
    reviewModal.classList.add("hidden");
    showToast("Paper trade executed", executed.message);
    await loadPaperState();
  } catch (error) {
    showToast("Trade not executed", error.message);
  } finally {
    button.disabled = false;
  }
});

document.querySelector("#add-funds").addEventListener("click", () => showToast("Paper wallet", "Top-ups are simulated while paper mode is active."));
document.querySelector("#ask-agent").addEventListener("click", async () => {
  const prompt = window.prompt("Ask Atlas about your BTC setup:");
  if (!prompt) return;
  try {
    const response = await api("/api/agent/ask", { method: "POST", body: JSON.stringify({ prompt }) });
    showToast("Atlas replied", response.answer.slice(0, 180));
  } catch (error) {
    showToast("Atlas unavailable", error.message);
  }
});
document.querySelector("#upload-strategy").addEventListener("click", () => document.querySelector("#file-input").click());
document.querySelector("#file-input").addEventListener("change", event => {
  const file = event.target.files[0];
  if (file) showToast("Strategy uploaded", `${file.name} is ready to be connected to the research pipeline.`);
});

const titles = { overview: "Good morning, Alex", strategies: "Strategy lab", markets: "Markets", activity: "Activity" };
function setView(view) {
  document.querySelectorAll(".nav-item").forEach(item => item.classList.toggle("active", item.dataset.view === view));
  document.querySelector("#page-title").innerHTML = `${titles[view]} <span class="wave">✦</span>`;
  if (view !== "overview") showToast(`${titles[view]} opened`, "This view is ready for the next product slice.");
}
document.querySelectorAll(".nav-item").forEach(item => item.addEventListener("click", () => setView(item.dataset.view)));
document.querySelectorAll("[data-view-link]").forEach(item => item.addEventListener("click", () => setView(item.dataset.viewLink)));
document.querySelectorAll(".range-tabs button").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".range-tabs button").forEach(item => item.classList.remove("selected"));
  button.classList.add("selected");
  showToast("Range updated", `Showing portfolio performance for ${button.textContent}.`);
}));

loadPaperState();
