const modal = document.querySelector("#onboarding-modal");
const modalNext = document.querySelector("#modal-next");
const modalTitle = document.querySelector("#modal-title");
const modalCopy = document.querySelector("#modal-copy");
const modalBody = document.querySelector("#modal-body");
const stepCount = document.querySelector(".step-count");
const progress = [...document.querySelectorAll(".modal-progress span")];
const toast = document.querySelector("#toast");
let currentStep = 1;
let toastTimer;

const stepViews = [
  {
    title: "Connect your exchange",
    copy: "Your keys are stored locally and encrypted. Start with read-only access; trading permissions can be added later.",
    html: `<label>Exchange<select><option>Binance</option><option>Kraken</option><option>OKX</option><option>Coinbase Advanced</option></select></label><label>API key<input type="text" placeholder="Paste your API key"></label><label>API secret<input type="password" placeholder="Paste your API secret"></label><label class="checkline"><input type="checkbox" checked> Read-only mode (recommended)</label>`
  },
  {
    title: "Choose your markets",
    copy: "Select the pairs Atlas should monitor. You can change this later from Markets.",
    html: `<div class="pair-picker"><button class="pair-choice selected">₿ BTC / USDT <span>✓</span></button><button class="pair-choice selected">◆ ETH / USDT <span>✓</span></button><button class="pair-choice">S SOL / USDT <span>＋</span></button><button class="pair-choice">◎ BNB / USDT <span>＋</span></button></div><p class="modal-note">Start with 2–4 liquid pairs while you validate your strategy.</p>`
  },
  {
    title: "Give Atlas a starting point",
    copy: "Describe your idea, upload a notebook, or start from a proven template. Atlas will explain assumptions before it runs anything.",
    html: `<textarea class="strategy-text" placeholder="Example: Buy when RSI crosses below 30, sell when it crosses above 65. Keep each position under 10% of the portfolio."></textarea><button class="upload-cta modal-upload">＋ Upload a notebook or strategy tool</button><div class="safe-note">✦ Paper trading will be enabled by default.</div>`
  }
];

function showToast(title, copy) {
  document.querySelector("#toast-title").textContent = title;
  document.querySelector("#toast-copy").textContent = copy;
  toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.add("hidden"), 3600);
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
  modalNext.innerHTML = currentStep === 3 ? "Finish setup <span>✓</span>" : "Continue <span>→</span>";
  if (currentStep === 2) {
    document.querySelectorAll(".pair-choice").forEach(button => button.addEventListener("click", () => {
      button.classList.toggle("selected");
      button.querySelector("span").textContent = button.classList.contains("selected") ? "✓" : "＋";
    }));
  }
  if (currentStep === 3) document.querySelector(".modal-upload").addEventListener("click", () => document.querySelector("#file-input").click());
}

document.querySelector("#new-run").addEventListener("click", openOnboarding);
document.querySelector("#close-modal").addEventListener("click", () => modal.classList.add("hidden"));
modal.addEventListener("click", event => { if (event.target === modal) modal.classList.add("hidden"); });
modalNext.addEventListener("click", () => {
  if (currentStep < 3) {
    currentStep += 1;
    renderStep();
  } else {
    modal.classList.add("hidden");
    showToast("Setup complete", "Atlas is ready in paper mode. No live orders will be placed.");
  }
});

document.querySelector("#add-funds").addEventListener("click", () => showToast("Paper wallet", "Top-ups are simulated while paper mode is active."));
document.querySelector("#ask-agent").addEventListener("click", () => showToast("Atlas is listening", "Try asking about a pair, strategy risk, or your latest backtest."));
document.querySelector("#upload-strategy").addEventListener("click", () => document.querySelector("#file-input").click());
document.querySelector("#file-input").addEventListener("change", event => {
  const file = event.target.files[0];
  if (file) showToast("Strategy uploaded", `${file.name} is queued for Atlas to review.`);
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
