// The review page. Start a review, see what it's doing, then a ready check ("am I ready?") and a
// walk-through of each problem, one at a time, in the reviewer's voice. Plain JavaScript, no
// build step. Every piece of text from a review goes in via textContent, never as HTML.

const $ = (id) => document.getElementById(id);
const money = (n) => `$${Number(n).toFixed(2)}`;
const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];
const count = (n, one, many) => `${WORDS[n] || n} ${n === 1 ? one : many}`;
const lower = (s) => s.charAt(0).toLowerCase() + s.slice(1);

// The groups come from the server (review_agent/checklist.py), so the checklist matches the page.
let GROUPS = [];

const SURE = { high: "I'm sure about this", medium: "I'm fairly sure", low: "I'm not sure; worth a look" };
const ANSWER = { got: "Got it", later: "Later", nope: "Not a problem here" };

// What the reviewer says as it opens each note: the first one, then the rest.
const SAY = {
  fix: ["Let's start with the one that matters most.", "Next, also before your pull request."],
  worth: ["Nothing here has to wait for your pull request, but this one's worth fixing.",
    "This can wait until after your pull request, but it's worth fixing."],
  later: ["Just a small one.", "A small one, for when you have time."],
};

// What a stopped review says. Never "nothing to fix": an unfinished review isn't a result.
const STOPPED = {
  over_budget: (r, cap) =>
    `I reached your ${money(cap)} cap before finishing. An unfinished review isn't a result, so I'm not showing one. Try again with a higher cap.`,
  max_turns: () => "I ran out of steps before finishing, so I'm not showing a result.",
  invalid_output: (r) => `My answer didn't have the shape it must have, so I'm not showing it. (${r.error})`,
  error: (r) => `I couldn't run: ${r.error}`,
};

let config = { default_cap_usd: 0.5 };
// The open review. Answers are saved as you give them, when the server saves reviews.
let review = { notes: [], answers: new Map(), current: 0 };
// How many lines either side of the cited line, each time you ask for more.
const WIDER = [3, 12, 40, 200];
let shown = { token: 0, step: 0 };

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

function groupOf(finding) {
  return GROUPS.find((g) => g.severities.includes(finding.severity)) || GROUPS[2];
}

function short(path) {
  return path.replace(/\/+$/, "").split("/").pop();
}

function chip(text, cls = "") {
  return el("span", { class: `chip ${cls}` }, text);
}

function dot(key) {
  return el("span", { class: `dot g-${key}`, "aria-hidden": "true" });
}

// Show one view, and move focus to its heading for keyboard and screen-reader users.
function view(name, focusId) {
  for (const id of ["start", "progress", "trust", "working", "overview", "walk", "ready"]) $(id).hidden = id !== name;
  $("top-links").hidden = !["start", "progress", "trust", "ready"].includes(name);
  for (const [page, link] of [["progress", "progress-link"], ["trust", "trust-link"]]) {
    if (name === page) $(link).setAttribute("aria-current", "page");
    else $(link).removeAttribute("aria-current");
  }
  $("walk-bar").hidden = name !== "walk";
  $("steps-nav").hidden = name !== "walk";
  window.scrollTo(0, 0);
  if (focusId) $(focusId).focus();
}

async function init() {
  config = await (await fetch("/api/config")).json();
  if (config.groups) GROUPS = config.groups;
  $("cap").value = config.default_cap_usd.toFixed(2);
  $("cap").min = config.min_cap_usd;
  $("cap").max = config.max_cap_usd;
  if (config.demo) {
    $("demo-badge").hidden = false;
    $("demo-note").hidden = config.public;
    $("path").value = config.suggested_path;
  }
  if (config.public) {
    // The hosted demo reviews only the sample, so the folder isn't something to type.
    $("public-note").hidden = false;
    $("path").readOnly = true;
    $("path").value = "the sample invoicing codebase";
    $("promises").hidden = true; // they describe running it yourself
    $("progress-lead").textContent =
      "What stopped coming up in someone's code, and what still does. In the demo, a made-up project's.";
  }
  $("ask").addEventListener("submit", start);
  let pause;
  $("path").addEventListener("input", () => {
    clearTimeout(pause);
    pause = setTimeout(() => inspectFolder(), 400);
  });
  $("base").addEventListener("change", () => inspectFolder($("base").value));
  if ($("path").value && !config.public) inspectFolder();
  for (const b of document.querySelectorAll(".again")) b.addEventListener("click", startAgain);
  $("begin").addEventListener("click", () => open(firstOpen()));
  $("to-overview").addEventListener("click", overview);
  $("back").addEventListener("click", overview);
  $("next").addEventListener("click", () => answer("got"));
  $("later").addEventListener("click", () => answer("later"));
  $("nope").addEventListener("click", () => answer("nope"));
  document.addEventListener("keydown", walkKeys);
  for (const b of document.querySelectorAll(".copy-md")) b.addEventListener("click", () => copyChecklist(b));
  for (const b of document.querySelectorAll(".save-md")) b.addEventListener("click", downloadChecklist);
  if (location.pathname === "/progress") {
    view("progress", "progress-title");
    refreshProgress();
  } else if (location.pathname === "/trust") {
    view("trust", "trust-title");
    refreshTrust();
  } else {
    view("start");
    refreshHistory();
  }
}

// Before a review: is this a git branch, and what does it change? Says so in plain words.
let inspected = 0;
async function inspectFolder(base = null) {
  const token = ++inspected;
  const path = $("path").value.trim();
  const note = (text) => {
    $("scope-pick").hidden = true;
    $("scope-note").textContent = text;
    $("scope-note").hidden = !text;
  };
  if (!path) return note("");
  const res = await fetch("/api/inspect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, base }),
  });
  const data = await res.json();
  if (token !== inspected) return; // the path changed while we asked
  if (!res.ok) return note(res.status === 400 && /branch/.test(data.detail) ? data.detail : "");
  if (!data.repo) return note("This folder isn't a git repository, so I'll look at all of it.");
  if (!data.base) return note("I couldn't find a main or master branch to compare with, so I'll look at the whole folder.");
  if (!data.count) return note(`No changes on ${data.branch} against ${data.base}, so I'll look at the whole folder.`);
  $("scope-branch").textContent = data.branch;
  $("base").replaceChildren(...data.bases.filter((b) => b !== data.branch || b === data.base)
    .map((b) => {
      const o = el("option", { value: b }, b);
      o.selected = b === data.base;
      return o;
    }));
  $("scope-count").textContent = `${data.count} ${data.count === 1 ? "file" : "files"}`;
  $("scope-note").hidden = true;
  $("scope-pick").hidden = false;
}

function startAgain() {
  $("context").replaceChildren();
  view("start", "path");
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
    body: JSON.stringify({
      path,
      cap_usd: cap,
      scope: !$("scope-pick").hidden && $("ask").elements.scope.value === "changes" ? "changes" : "folder",
      base: $("scope-pick").hidden ? null : $("base").value,
    }),
  });
  const data = await response.json();
  $("go").disabled = false;
  if (!response.ok) {
    $("path-error").textContent = typeof data.detail === "string" ? data.detail : "That didn't work. Check the folder and the cap.";
    return;
  }
  watch(data);
}

function where(job) {
  return job.branch
    ? [chip(`${job.branch.branch} → ${job.branch.base}`, "mono"), chip(`${job.branch.count} ${job.branch.count === 1 ? "file" : "files"}`)]
    : [chip(short(job.path), "mono")];
}

function watch(job) {
  $("context").replaceChildren(...where(job), chip(`stops at ${money(job.cap_usd)}`));
  $("working-title").textContent = job.branch ? "I'm reading your changes…" : "I'm reading your code…";
  const steps = $("steps");
  steps.replaceChildren(el("li", { class: "now" }, "Getting started"));
  view("working", "working-title");

  const source = new EventSource(`/api/reviews/${job.id}/events`);
  source.addEventListener("progress", (e) => {
    const { text } = JSON.parse(e.data);
    steps.querySelector(".now")?.classList.remove("now");
    steps.append(el("li", { class: "now" }, text.charAt(0).toUpperCase() + text.slice(1)));
  });
  source.addEventListener("done", (e) => {
    source.close();
    const done = JSON.parse(e.data);
    received(done.result, job, done.saved);
  });
}

function received(r, job, saved = false, answers = {}) {
  // Notes are shown most urgent first; each keeps its place in the review, which answers are saved by.
  const findings = (r.findings || []).map((f, position) => ({ ...f, position }));
  const secs = (r.duration_ms / 1000).toFixed(0);
  $("context").replaceChildren(...where(job), chip(`${r.turns} steps · ${secs} s · ${money(r.cost_usd)}`));
  const day = job.reopened ? `On ${new Date(job.started_at).toLocaleDateString(undefined, { day: "numeric", month: "long" })}, reviewed` : "Reviewed";
  $("sign").textContent =
    `${day} by ${r.model || config.model} in ${secs} seconds, for ${money(r.cost_usd)} of your ${money(job.cap_usd)} cap.` +
    (r.refused_calls.length ? ` ${count(r.refused_calls.length, "step was", "steps were")} refused by the guard.` : "");
  review = {
    jobId: job.id,
    saved,
    ok: r.status === "ok",
    stopped: r.status === "ok" ? "" : (STOPPED[r.status] || STOPPED.error)(r, job.cap_usd),
    summary: r.summary || "",
    strengths: r.strengths || [],
    notes: r.status === "ok"
      ? GROUPS.flatMap((g) => findings.filter((f) => g.severities.includes(f.severity)))
      : [],
    answers: new Map(),
    current: 0,
  };
  // A reopened review brings back your answers, by each note's place in the review.
  for (const [position, kind] of Object.entries(answers)) {
    const i = review.notes.findIndex((f) => f.position === Number(position));
    if (i >= 0) review.answers.set(i, kind);
  }
  overview();
  refreshHistory();
}

// Open a saved review again, as you left it.
async function reopen(savedId) {
  const res = await fetch(`/api/history/${savedId}/open`, { method: "POST", headers: { "Content-Type": "application/json" } });
  if (!res.ok) return;
  const data = await res.json();
  received(data.result, { ...data.job, reopened: true }, true, data.answers);
}

// The review as a Markdown checklist: the same groups as the page, with your answers.
async function checklistText() {
  return (await fetch(`/api/reviews/${review.jobId}/checklist`)).text();
}

async function copyChecklist(button) {
  const text = await checklistText();
  const label = button.textContent;
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch {
    downloadChecklist();
    button.textContent = "Couldn't copy, so I saved a file";
  }
  setTimeout(() => (button.textContent = label), 2500);
}

async function downloadChecklist() {
  const url = URL.createObjectURL(new Blob([await checklistText()], { type: "text/markdown" }));
  const a = el("a", { href: url, download: `review-${new Date().toISOString().slice(0, 10)}.md` });
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// The ready check: the answer to "am I ready?" first, then what's in the way.
function overview() {
  const fix = review.notes.filter((f) => groupOf(f).key === "fix").length;
  const rest = review.notes.length - fix;
  let verdict;
  let begin = "";
  if (!review.ok) verdict = "This review didn't finish";
  else if (fix) [verdict, begin] = [`Almost ready. ${count(fix, "thing", "things")} first.`, "Walk me through it →"];
  else if (rest) [verdict, begin] = ["Ready for your pull request.", `Look at the ${rest === 1 ? "one thing" : "rest"} →`];
  else verdict = "You're good to go.";

  $("verdict").textContent = verdict;
  $("letter").textContent = review.ok ? review.summary : review.stopped;
  if (begin && review.answers.size) {
    begin = review.answers.size === review.notes.length ? "Go through them again →" : "Carry on →";
  }
  $("begin").textContent = begin;
  $("begin").hidden = !begin;
  $("good").hidden = !review.strengths.length;
  $("good-list").replaceChildren(...review.strengths.map((s) => el("li", {}, s)));

  $("groups").replaceChildren(...GROUPS.map((g) => {
    const items = review.notes.map((f, i) => [f, i]).filter(([f]) => groupOf(f) === g);
    if (!items.length) return "";
    return el("section", { class: "group", "aria-labelledby": `group-${g.key}` },
      el("h2", { id: `group-${g.key}` }, g.title),
      el("p", { class: "group-note" }, g.note),
      ...items.map(([f, i]) => card(f, i, g)));
  }));
  view("overview", "verdict");
}

function card(f, i, g) {
  const given = review.answers.get(i);
  const chips = el("div", { class: "chips" }, chip(`${short(f.file)}:${f.line}`, "mono"),
    chip(SURE[f.confidence] || ""));
  if (given) chips.append(chip(ANSWER[given], `answer a-${given}`));
  return el("article", { class: `card item g-${g.key}${given ? " answered" : ""}` },
    el("span", { class: "bar", "aria-hidden": "true" }),
    el("div", { class: "body" }, el("h3", {}, f.title), el("p", {}, f.impact), chips),
    el("button", { type: "button", class: "plain go", onclick: () => open(i),
      "aria-label": `Walk me through it: ${f.title}` }, given ? "Look again →" : "Walk me through it →"));
}

function firstOpen() {
  const i = review.notes.findIndex((_, n) => !review.answers.has(n));
  return i < 0 ? 0 : i;
}

// The walk-through: one note, introduced by the reviewer.
function open(i) {
  review.current = i;
  const f = review.notes[i];
  const g = groupOf(f);
  $("say").textContent = SAY[g.key][i === 0 ? 0 : 1];
  $("note-chips").replaceChildren(el("span", { class: `chip group-chip g-${g.key}` }, dot(g.key), g.title),
    chip(SURE[f.confidence] || ""));
  $("note-title").textContent = f.title;
  $("impact").textContent = f.impact;
  $("why").textContent = f.explanation;
  $("fix").textContent = f.suggestion;
  const lesson = (config.lessons || {})[f.category];
  $("lesson").hidden = !lesson;
  if (lesson) {
    $("lesson-title").textContent = lesson.title;
    $("lesson-text").textContent = lesson.text;
    $("lesson-link").textContent = `${lesson.link_label} ↗`;
    $("lesson-link").href = lesson.link;
  }
  shown.step = 0;
  showCode(f);
  $("next").querySelector(".label").textContent = i === review.notes.length - 1 ? "Got it, finish" : "Got it, next";
  drawSteps();
  view("walk", "note-title");
}

// The code around the cited line, read from disk by the server; the "why" sits under the line.
async function showCode(f) {
  const token = ++shown.token;
  $("code").hidden = true;
  $("more").hidden = true;
  $("code-error").hidden = true;
  $("why-block").hidden = false;
  const span = f.fix_code ? f.fix_lines : 1;
  const query = new URLSearchParams({ file: f.file, line: f.line, around: WIDER[shown.step], span });
  let data;
  try {
    const res = await fetch(`/api/reviews/${review.jobId}/code?${query}`);
    data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "I couldn't load it.");
  } catch (err) {
    if (token !== shown.token) return;
    $("code-error").textContent = `I couldn't show the code (${f.file}, line ${f.line}): ${err.message}`;
    $("code-error").hidden = false;
    showFix(f, null);
    return;
  }
  if (token !== shown.token) return; // you've moved on to another note
  $("code-file").textContent = `${data.file}, line ${data.line}`;
  const last = data.line + data.span - 1;
  $("code-lines").replaceChildren(...data.lines.flatMap((text, k) => {
    const n = data.start + k;
    const hit = n >= data.line && n <= last;
    const row = el("div", { class: hit ? "cl hit" : "cl" },
      el("span", { class: "n", "aria-hidden": "true" }, String(n)), el("code", {}, text || " "));
    if (n !== last) return [row];
    return [row, el("div", { class: "bubble" }, el("span", { class: "sr" }, "Why it happens: "), f.explanation)];
  }));
  $("code").hidden = false;
  $("why-block").hidden = true;
  showFix(f, data.lines.slice(data.line - data.start, last - data.start + 1));
  const whole = data.start === 1 && data.end === data.total;
  $("more").hidden = whole || shown.step >= WIDER.length - 1;
  $("more").onclick = () => {
    shown.step += 1;
    showCode(f);
  };
}

// "Try this instead": the lines as they are now (when we have them), then the fix as code.
function showFix(f, before) {
  $("try").hidden = !f.fix_code;
  if (!f.fix_code) return;
  const last = f.line + f.fix_lines - 1;
  $("try-where").textContent = last === f.line ? `line ${f.line}` : `lines ${f.line}-${last}`;
  const row = (cls, mark, n, text) => el("div", { class: `cl ${cls}` },
    el("span", { class: "n" }, el("span", { class: "sr" }, mark === "−" ? "Remove: " : "Add: "),
      el("span", { "aria-hidden": "true" }, `${mark} ${n}`)),
    el("code", {}, text || " "));
  const removed = (before || []).map((text, k) => row("del", "−", f.line + k, text));
  const added = f.fix_code.split("\n").map((text) => row("add", "+", "", text));
  $("try-lines").replaceChildren(...removed, ...added);
}

function drawSteps() {
  const pills = review.notes.map((f, i) => {
    const g = groupOf(f);
    const here = i === review.current;
    const b = el("button", { type: "button", class: `pill${here ? " on" : ""}${review.answers.has(i) ? " done" : ""}`,
      title: f.title, onclick: () => open(i) }, dot(g.key), here ? f.title : String(i + 1));
    if (here) b.setAttribute("aria-current", "step");
    b.setAttribute("aria-label", `${i + 1}: ${f.title}${review.answers.has(i) ? ` (${ANSWER[review.answers.get(i)]})` : ""}`);
    return b;
  });
  pills.push(el("span", { class: "pill end" }, "Ready"));
  $("steps-nav").replaceChildren(...pills);
}

function answer(kind) {
  review.answers.set(review.current, kind);
  if (review.saved) save(review.jobId, review.notes[review.current].position, kind);
  const next = review.current + 1;
  if (next < review.notes.length) open(next);
  else finish();
}

// Single keys in the walk-through: G got it, L later, N not a problem here, Esc back to the
// overview. Never while typing, never with a modifier (those belong to the browser).
const KEYS = { g: "next", l: "later", n: "nope", escape: "back" };

function walkKeys(event) {
  if ($("walk").hidden || event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
  if (event.target.closest("input, select, textarea, [contenteditable]")) return;
  const id = KEYS[event.key.toLowerCase()];
  if (!id) return;
  event.preventDefault();
  $(id).click();
}

// Saving never holds you up: the walk-through moves on, and a failure is only logged.
async function save(jobId, position, kind) {
  try {
    const res = await fetch(`/api/reviews/${jobId}/answers/${position}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer: kind }),
    });
    if (!res.ok) console.warn("Answer not saved:", (await res.json()).detail);
  } catch (err) {
    console.warn("Answer not saved:", err);
  }
}

// The end: what's done, what's left, in plain words.
function finish() {
  const fixIdx = review.notes.map((f, i) => [f, i]).filter(([f]) => groupOf(f).key === "fix").map(([, i]) => i);
  const waiting = fixIdx.filter((i) => review.answers.get(i) === "later").length;
  const by = (kind) => [...review.answers.values()].filter((a) => a === kind).length;
  $("tick").textContent = waiting ? "…" : "✓";
  $("tick").classList.toggle("waiting", waiting > 0);
  $("ready-title").textContent = waiting
    ? `${count(waiting, "thing is", "things are")} still waiting before your pull request.`
    : "That's everything before your pull request.";
  const parts = [];
  if (by("got")) parts.push(`You'll fix ${lower(count(by("got"), "thing", "things"))}.`);
  if (by("later")) parts.push(`${count(by("later"), "thing is", "things are")} left for later.`);
  if (by("nope")) parts.push(`You marked ${lower(count(by("nope"), "note", "notes"))} as not a problem here.`);
  parts.push("When you've made your changes, run me again to check them.");
  $("ready-text").textContent = parts.join(" ");
  view("ready", "ready-title");
}

// What you're getting better at: kinds of problem that came up before and haven't since. Quiet
// until there are enough reviews of your changes to compare. No scores, ranks or streaks.
const KIND = {
  security: "Security",
  correctness: "Edge cases and logic",
  reliability: "When things go wrong",
  performance: "Speed",
  maintainability: "Code that's easy to change",
};

async function refreshProgress() {
  const p = await (await fetch("/api/progress")).json();
  const found = p.enough && (p.better.length || p.again.length);
  $("progress-empty").hidden = found;
  $("better").hidden = $("again").hidden = true;
  $("progress-note").hidden = !found;
  if (!p.enough) {
    $("progress-empty").textContent =
      `Nothing to show yet. Once you've had ${p.needed} reviews of branch changes, I'll compare your latest ones with the ones before and tell you what stopped coming up. So far: ${p.reviews}.`;
  } else if (!found) {
    $("progress-empty").textContent =
      `Nothing has clearly stopped or kept coming up in your last ${p.recent} reviews. That's normal; I'll keep looking.`;
  }
  if (!found) return;
  const item = (category, said) => {
    const lesson = (config.lessons || {})[category];
    const li = el("li", {}, el("strong", {}, KIND[category] || category), el("span", { class: "muted" }, said));
    if (lesson) {
      const a = el("a", { href: lesson.link, target: "_blank", rel: "noopener noreferrer" }, `${lesson.title} ↗`);
      li.append(a);
    }
    return li;
  };
  const times = (n) => (n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);
  $("better").hidden = !p.better.length;
  $("better-list").replaceChildren(...p.better.map((t) =>
    item(t.category, `Came up ${times(t.earlier)} in your earlier reviews, and not in your last ${p.recent}.`)));
  $("again").hidden = !p.again.length;
  $("again-list").replaceChildren(...p.again.map((t) =>
    item(t.category, `In ${t.recent} of your last ${p.recent} reviews. The idea behind it might help:`)));
  $("progress-note").textContent = config.public
    ? `From ${p.reviews} made-up reviews of a pretend project, so you can see how this page reads. Run second look yourself to see your own.`
    : config.demo
    ? `From ${p.reviews} reviews of branch changes in the demo's file, made up by make demo-history. Your real reviews are kept apart.`
    : `From your ${p.reviews} reviews of branch changes, on this computer. Notes you said weren't a problem don't count.`;
}

// How far to trust me: what the benchmark found, in plain words first, then the exact numbers.
// Every figure is a run's own number or the lowest and highest of the runs; nothing is averaged.
const dateOf = (iso) => new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
const span = (ns) => {
  const lo = Math.min(...ns), hi = Math.max(...ns);
  if (lo === hi) return `${lo}`;
  return hi - lo === 1 ? `${lo} or ${hi}` : `${lo} to ${hi}`;
};
const timesRun = (n) => (n === 1 ? "once" : n === 2 ? "twice" : `${WORDS[n]?.toLowerCase() || n} times`);

function point(lead, why) {
  return el("li", {}, el("strong", {}, lead), el("span", {}, why));
}

function results(m) {
  const r = m.latest;
  const missed = r.caught.map((c) => r.planted - c);
  const most = Math.max(...r.false_alarms);
  const unfinished = r.unfinished.reduce((a, b) => a + b, 0);
  const several = r.runs > 1;
  const card = el("div", { class: "card trust-card" },
    el("h2", { class: "headline" }, `I caught ${span(r.caught)} of the ${r.planted} bugs planted in my test code.`),
    el("p", { class: "muted-line" },
      `Tested with ${m.model} on ${dateOf(r.started)}. ` +
      (several ? `I was run ${timesRun(r.runs)}, because I don't answer exactly the same way each time, so you see the lowest and highest.` : "I was run once.")));

  const points = [
    point(`I missed ${span(missed)}.`,
      "So when I say your code looks fine, that's a good sign, not a guarantee."),
    point(`I named the kind of problem right ${span(r.labelled_right)} times.`,
      "Finding a bug isn't enough: calling it a security hole rather than a small slip is what tells you how urgent it is."),
    point(most === 0 ? "On code with nothing wrong, I raised no false alarms." : `On code with nothing wrong, I raised at most ${most === 1 ? "one false alarm" : `${most} false alarms`}.`,
      "A false alarm is a warning about code that's fine. Each one costs you time, and too many teach you to ignore me."),
    point(`${span(r.unmatched)} other things I flagged haven't been checked by a person yet.`,
      "They may be real problems the test didn't plant, or my mistakes. Until someone checks, they count as neither."),
  ];
  if (unfinished) {
    points.push(point(`${unfinished === 1 ? "One review" : `${unfinished} reviews`} didn't finish.`,
      "An unfinished review shows nothing rather than a half answer, so its bugs count as missed. My real catch rate may be a little higher than above."));
  }
  points.push(point(`A review costs about $${r.cost_per_review_usd.toFixed(2)}.`,
    `That's the test's total of $${r.cost_usd.toFixed(2)} for ${r.reviews} reviews, divided evenly.`));
  card.append(el("ul", { class: "points" }, ...points));

  if (m.earlier.length) {
    card.append(el("p", { class: "earlier-line" }, "Earlier: " + m.earlier.map((e) =>
      `on ${dateOf(e.started)} I caught ${span(e.caught)} of ${e.planted}`).join("; ") + "."));
  }

  // The exact numbers, run by run, as the report file has them.
  const head = ["Run", "Caught", "Named right", "False alarms", "Not yet checked", "Didn't finish"];
  const table = el("table", { class: "runs" },
    el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { scope: "col" }, h)))),
    el("tbody", {}, ...r.caught.map((_, i) => el("tr", {},
      el("th", { scope: "row" }, `${i + 1}`),
      el("td", {}, `${r.caught[i]} of ${r.planted}`),
      el("td", {}, `${r.labelled_right[i]}`),
      el("td", {}, `${r.false_alarms[i]}`),
      el("td", {}, `${r.unmatched[i]}`),
      el("td", {}, `${r.unfinished[i]}`)))));
  card.append(el("details", { class: "exact" },
    el("summary", {}, "The exact numbers, run by run"),
    el("div", { class: "table-wrap" }, table),
    el("p", { class: "muted-line" }, `From ${r.file}.`)));
  return card;
}

async function refreshTrust() {
  const t = await (await fetch("/api/trust")).json();
  const b = t.benchmark;
  $("test-what").textContent =
    `Someone wrote ${b.codebases.length + b.clean.length} small programs and hid ${b.bugs} bugs in ${b.codebases.length} of them on purpose, writing down where each one is. I review them without seeing that list. Then a script compares what I found with it: a finding counts as a catch if it points at the right file, within 3 lines of the bug. One program has nothing wrong with it, so anything I flag there is a false alarm.`;
  const body = [];
  if (!t.measured) {
    body.push(el("div", { class: "card trust-card" },
      el("h2", { class: "headline" }, "Not measured yet."),
      el("p", {}, "The test is ready, but I haven't been run against it, because each run costs money. Until I am, there's no number to give you, and I won't make one up.")));
  }
  for (const m of t.models) body.push(results(m));
  if (t.unreadable.length) {
    body.push(el("p", { class: "muted-line" }, `Couldn't read ${t.unreadable.join(", ")}, so ${t.unreadable.length === 1 ? "it isn't" : "they aren't"} counted here.`));
  }
  $("trust-body").replaceChildren(...body);
}

// Your recent reviews, saved on this computer; open any of them again. A stopped review says so.
async function refreshHistory() {
  const jobs = await (await fetch("/api/history")).json();
  const saved = jobs.some((j) => j.saved_id);
  $("history").hidden = !jobs.length;
  $("history-title").textContent = config.public
    ? "Made-up past reviews you can open"
    : saved ? "Your recent reviews" : "Earlier this session";
  $("history-list").replaceChildren(...jobs.map((j) => {
    let state = "still running";
    if (j.status === "ok") state = j.findings ? `${count(j.findings, "thing", "things")} to look at` : "good to go";
    else if (j.status === "over_budget") state = j.cap_usd ? `stopped at your ${money(j.cap_usd)} cap, not finished` : "stopped at your cap, not finished";
    else if (j.status !== "running") state = "didn't finish";
    const name = j.branch ? `${short(j.path)} · ${j.branch.branch}` : short(j.path);
    const day = j.started_at ? new Date(j.started_at).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "";
    const label = el("span", { class: "mono" }, name);
    const what = el("span", { class: "muted" }, [day, lower(state)].filter(Boolean).join(" · "));
    if (!j.saved_id) return el("li", {}, label, what);
    const open = el("button", { type: "button", class: "open-saved" }, label,
      el("span", { class: "open-side" }, what, el("span", { class: "open-go", "aria-hidden": "true" }, "Open →")));
    open.setAttribute("aria-label", `Open the review of ${name}, ${what.textContent}`);
    open.addEventListener("click", () => reopen(j.saved_id));
    return el("li", {}, open);
  }));
}

init();
