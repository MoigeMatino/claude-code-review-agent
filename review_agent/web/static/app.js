// The review page: start a review, show what it's doing as it happens, then the result.
// Plain JavaScript, no build step. Every piece of text from a review goes in via textContent.

const $ = (id) => document.getElementById(id);
const money = (n) => `$${Number(n).toFixed(2)}`;

const GROUPS = [
  { key: "fix", title: "Fix before you open the PR", severities: ["critical", "high"] },
  { key: "worth", title: "Worth fixing", severities: ["medium"] },
  { key: "later", title: "When you have time", severities: ["low"] },
];

// What a stopped review says. Never "nothing to fix": an unfinished review isn't a result.
const STOPPED = {
  over_budget: (r, cap) =>
    `It reached your ${money(cap)} cap before finishing. An unfinished review isn't a result, so nothing is shown. Try again with a higher cap.`,
  max_turns: () => "It ran out of steps before finishing, so nothing is shown.",
  invalid_output: (r) => `Its answer didn't have the shape it must have, so it isn't shown. (${r.error})`,
  error: (r) => `It couldn't run: ${r.error}`,
};

let config = { default_cap_usd: 0.5 };

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const child of children) node.append(child);
  return node;
}

function sentence(step) {
  // "read invoicing/store.py" -> "Read invoicing/store.py"
  return step.charAt(0).toUpperCase() + step.slice(1);
}

async function init() {
  config = await (await fetch("/api/config")).json();
  $("cap").value = config.default_cap_usd.toFixed(2);
  $("cap").min = config.min_cap_usd;
  $("cap").max = config.max_cap_usd;
  if (config.demo) {
    $("demo-badge").hidden = false;
    $("demo-note").hidden = false;
    $("path").value = config.suggested_path;
  }
  $("ask").addEventListener("submit", start);
  refreshHistory();
}

async function start(event) {
  event.preventDefault();
  const path = $("path").value.trim();
  const cap = Number($("cap").value);
  $("path-error").textContent = "";
  if (!path) {
    $("path-error").textContent = "Which folder? Paste its path.";
    $("path").focus();
    return;
  }
  $("go").disabled = true;
  const response = await fetch("/api/reviews", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, cap_usd: cap }),
  });
  const data = await response.json();
  if (!response.ok) {
    $("path-error").textContent = typeof data.detail === "string" ? data.detail : "That didn't work. Check the folder and the cap.";
    $("go").disabled = false;
    return;
  }
  watch(data);
}

function watch(job) {
  $("result").hidden = true;
  $("working").hidden = false;
  $("working-path").textContent = job.path;
  const steps = $("steps");
  steps.replaceChildren(el("li", { class: "now" }, "Starting the review"));

  const source = new EventSource(`/api/reviews/${job.id}/events`);
  source.addEventListener("progress", (e) => {
    const { text } = JSON.parse(e.data);
    steps.querySelector(".now")?.classList.remove("now");
    steps.append(el("li", { class: "now" }, sentence(text)));
  });
  source.addEventListener("done", (e) => {
    source.close();
    steps.querySelector(".now")?.classList.remove("now");
    $("working").hidden = true;
    show(JSON.parse(e.data).result, job);
    $("go").disabled = false;
    refreshHistory();
  });
}

function show(r, job) {
  const box = $("result");
  const body = $("result-body");
  body.replaceChildren();
  box.classList.toggle("stopped", r.status !== "ok");

  if (r.status !== "ok") {
    $("result-title").textContent = "This review didn't finish";
    body.append(el("p", {}, (STOPPED[r.status] || STOPPED.error)(r, job.cap_usd)));
  } else {
    $("result-title").textContent = r.findings.length ? "Here's what I found" : "Nothing to fix";
    body.append(el("p", {}, r.summary));
    if (r.strengths.length) {
      body.append(el("h3", { class: "good-title" }, "What's good"),
        el("ul", { class: "strengths" }, ...r.strengths.map((s) => el("li", {}, s))));
    }
    for (const g of GROUPS) {
      const items = r.findings.filter((f) => g.severities.includes(f.severity));
      const section = el("section", { class: `group g-${g.key}` },
        el("h3", {}, el("span", { class: "dot", "aria-hidden": "true" }), `${g.title} (${items.length})`));
      if (!items.length) section.append(el("p", { class: "empty" }, "Nothing here."));
      else section.append(el("ul", {}, ...items.map((f) => el("li", {},
        el("strong", {}, f.title),
        el("span", { class: "where mono" }, `${f.file}, line ${f.line}`),
        el("p", {}, f.impact)))));
      body.append(section);
    }
  }
  const secs = (r.duration_ms / 1000).toFixed(0);
  $("result-sign").textContent =
    `${r.model || config.model} · ${r.turns} steps · ${secs} seconds · cost ${money(r.cost_usd)}` +
    (r.refused_calls.length ? ` · ${r.refused_calls.length} call(s) refused by the guard` : "");
  box.hidden = false;
  box.focus();
}

async function refreshHistory() {
  const jobs = await (await fetch("/api/reviews")).json();
  $("history").hidden = !jobs.length;
  $("history-list").replaceChildren(...jobs.map((j) => {
    let state = "running";
    if (j.status === "ok") state = j.findings ? `${j.findings} to look at` : "nothing to fix";
    else if (j.status !== "running") state = j.status === "over_budget" ? `stopped at the ${money(j.cap_usd)} cap` : "didn't finish";
    return el("li", {}, el("span", { class: "mono" }, j.path), el("span", {}, state));
  }));
}

init();
