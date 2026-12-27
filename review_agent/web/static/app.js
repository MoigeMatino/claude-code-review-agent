// The review page: start a review, show what it's doing as it happens, then a checklist to
// work through, one note at a time. Plain JavaScript, no build step. Every piece of text from
// a review goes in via textContent, never as HTML.

const $ = (id) => document.getElementById(id);
const money = (n) => `$${Number(n).toFixed(2)}`;

const GROUPS = [
  { key: "fix", title: "Fix before the PR", severities: ["critical", "high"] },
  { key: "worth", title: "Worth fixing", severities: ["medium"] },
  { key: "later", title: "When you have time", severities: ["low"] },
];

const SURE = { high: "I'm sure", medium: "Fairly sure", low: "Not sure: worth a check" };

// What a stopped review says. Never "nothing to fix": an unfinished review isn't a result.
const STOPPED = {
  over_budget: (r, cap) =>
    `It reached your ${money(cap)} cap before finishing. An unfinished review isn't a result, so nothing is shown. Try again with a higher cap.`,
  max_turns: () => "It ran out of steps before finishing, so nothing is shown.",
  invalid_output: (r) => `Its answer didn't have the shape it must have, so it isn't shown. (${r.error})`,
  error: (r) => `It couldn't run: ${r.error}`,
};

let config = { default_cap_usd: 0.5 };
// The open review: its notes in checklist order, which one is showing, and which are ticked.
// Ticks live on this page only; saving answers comes later (#18).
let review = { notes: [], current: 0, done: new Set() };

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const child of children) node.append(child);
  return node;
}

function sentence(step) {
  // "read invoicing/store.py" -> "Read invoicing/store.py"
  return step.charAt(0).toUpperCase() + step.slice(1);
}

function groupOf(finding) {
  return GROUPS.find((g) => g.severities.includes(finding.severity)) || GROUPS[2];
}

// Which part of the page is showing: "start", "working" or "result".
function screen(name) {
  $("start").hidden = name !== "start";
  $("working").hidden = name !== "working";
  $("result").hidden = name !== "result";
  $("rail-start").hidden = name !== "start";
  $("rail-review").hidden = name === "start";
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
  $("again").addEventListener("click", () => {
    screen("start");
    refreshHistory();
    $("path").focus();
  });
  screen("start");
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
  $("go").disabled = false;
  if (!response.ok) {
    $("path-error").textContent = typeof data.detail === "string" ? data.detail : "That didn't work. Check the folder and the cap.";
    return;
  }
  watch(data);
}

function watch(job) {
  screen("working");
  $("project-name").textContent = short(job.path);
  $("project-path").textContent = job.path;
  $("project-meta").textContent = `stops at ${money(job.cap_usd)}`;
  for (const id of ["progress", "good"]) $(id).hidden = true;
  $("checklist").replaceChildren();
  $("again").hidden = true;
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
    show(JSON.parse(e.data).result, job);
  });
}

function show(r, job) {
  screen("result");
  $("again").hidden = false;
  const secs = (r.duration_ms / 1000).toFixed(0);
  $("project-meta").textContent = `${r.turns} steps · ${money(r.cost_usd)} of ${money(job.cap_usd)}`;
  $("sign").textContent =
    `${r.model || config.model} · ${secs} s` +
    (r.refused_calls.length ? ` · ${r.refused_calls.length} refused by the guard` : "");
  $("note").hidden = true;
  $("message").hidden = true;

  if (r.status !== "ok") {
    $("summary").textContent = "This review didn't finish.";
    message("Nothing to show", (STOPPED[r.status] || STOPPED.error)(r, job.cap_usd));
  } else {
    $("summary").textContent = r.summary;
    const good = r.strengths || [];
    $("good").hidden = !good.length;
    $("good-list").replaceChildren(...good.map((s) => el("li", {}, s)));
    review = {
      notes: GROUPS.flatMap((g) => r.findings.filter((f) => g.severities.includes(f.severity))),
      current: 0,
      done: new Set(),
    };
    if (review.notes.length) {
      drawChecklist();
      pick(0, false);
    } else {
      message("Nothing to fix", "Nothing here needs changing before your pull request.");
    }
  }
  $("result").focus();
}

function message(title, text) {
  $("message").replaceChildren(el("h1", {}, title), el("p", {}, text));
  $("message").hidden = false;
}

function drawChecklist() {
  const fixCount = review.notes.filter((f) => groupOf(f).key === "fix").length;
  const fixDone = review.notes.filter((f, i) => groupOf(f).key === "fix" && review.done.has(i)).length;
  $("progress").hidden = false;
  $("progress-text").textContent = fixCount
    ? `Before your pull request: ${fixDone} of ${fixCount} done`
    : "Nothing to fix before your pull request";
  $("progress-bar").style.width = fixCount ? `${(100 * fixDone) / fixCount}%` : "100%";

  $("checklist").replaceChildren(...GROUPS.map((g) => {
    const items = review.notes.map((f, i) => [f, i]).filter(([f]) => groupOf(f) === g);
    const list = items.length
      ? el("ul", {}, ...items.map(([f, i]) => {
          const box = el("input", { type: "checkbox", "aria-label": `Done: ${f.title}` });
          box.checked = review.done.has(i);
          box.addEventListener("change", () => tick(i, box.checked));
          const button = el("button", { type: "button", class: "pick", onclick: () => pick(i) },
            el("span", {}, f.title), el("span", { class: "where" }, `${short(f.file)}:${f.line}`));
          if (i === review.current) button.setAttribute("aria-current", "true");
          return el("li", { class: review.done.has(i) ? "done" : "" }, box, button);
        }))
      : el("p", { class: "empty" }, "Nothing this time.");
    return el("section", { class: `group g-${g.key}` }, el("h2", { class: "label" }, g.title), list);
  }));
}

function short(path) {
  return path.split("/").pop();
}

function tick(i, on) {
  if (on) review.done.add(i);
  else review.done.delete(i);
  drawChecklist();
  if (i === review.current) pick(i, false);
}

function nextOpen(after) {
  const n = review.notes.length;
  for (let step = 1; step <= n; step++) {
    const i = (after + step) % n;
    if (!review.done.has(i)) return i;
  }
  return -1;
}

function pick(i, moveFocus = true) {
  review.current = i;
  const f = review.notes[i];
  const g = groupOf(f);
  const inGroup = review.notes.filter((x) => groupOf(x) === g);
  const position = inGroup.indexOf(f) + 1;
  const isDone = review.done.has(i);
  const next = nextOpen(i);

  const title = el("h1", { tabindex: "-1" }, f.title);
  const actions = el("div", { class: "actions" });
  if (!isDone) {
    actions.append(el("button", { type: "button", class: "primary", onclick: () => {
      tick(i, true);
      const n = nextOpen(i);
      if (n >= 0) pick(n);
    } }, next >= 0 && next !== i ? "Done, next" : "Done"));
  }
  if (next >= 0 && next !== i) {
    actions.append(el("button", { type: "button", class: "secondary", onclick: () => pick(next) }, "Skip for now"));
  }
  actions.append(el("span", { class: "meta" },
    next < 0 ? "Everything is ticked. Run it again to check your fixes." : "Ticks stay on this page for now."));

  $("note").className = `note g-${g.key}`;
  $("note").replaceChildren(
    el("p", { class: "eyebrow" }, `${g.title} · ${position} of ${inGroup.length} · ${SURE[f.confidence] || ""}`),
    title,
    el("div", { class: "happen" }, el("span", { class: "label" }, "What could happen"), el("p", {}, f.impact)),
    el("div", { class: "row" }, el("div", { class: "k" }, "Why"), el("p", {}, f.explanation)),
    el("div", { class: "row" }, el("div", { class: "k" }, "How to fix it"), el("p", { class: "fix" }, f.suggestion)),
    el("div", { class: "row" }, el("div", { class: "k" }, "Where"), el("p", { class: "mono" }, `${f.file}, line ${f.line}`)),
    actions,
  );
  $("note").hidden = false;
  drawChecklist();
  if (moveFocus) title.focus();
}

async function refreshHistory() {
  const jobs = await (await fetch("/api/reviews")).json();
  $("history").hidden = !jobs.length;
  $("history-list").replaceChildren(...jobs.map((j) => {
    let state = "running";
    if (j.status === "ok") state = j.findings ? `${j.findings} to look at` : "nothing to fix";
    else if (j.status !== "running") state = j.status === "over_budget" ? `stopped at the ${money(j.cap_usd)} cap` : "didn't finish";
    return el("li", {}, el("span", { class: "mono" }, short(j.path)), el("span", { class: "meta" }, state));
  }));
}

init();
