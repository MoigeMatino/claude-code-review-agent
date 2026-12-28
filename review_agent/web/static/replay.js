// The public demo with no server (#50). The hosted page loads this before app.js; it answers the
// page's calls from recording.json, which `make recording` made by asking the real server, in its
// public demo mode, every question the page can ask. The local server never loads this file.
(() => {
  const realFetch = window.fetch.bind(window);
  const recording = realFetch("/static/recording.json").then((r) => r.json());
  const STEP_MS = 900; // the demo's own pause per step
  const jobs = new Map(); // a job id the page holds → "review", or a made-up review's saved id
  let nextId = 0;

  const json = (body, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const missing = () => json({ detail: "That isn't part of this demo." }, 404);
  const newJob = (key) => {
    jobs.set(++nextId, key);
    return nextId;
  };

  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.href);
    if (!url.pathname.startsWith("/api/")) return realFetch(input, init);
    const rec = await recording;
    const method = (init.method || "GET").toUpperCase();
    const path = url.pathname;
    const fixed = { "/api/config": rec.config, "/api/history": rec.history, "/api/progress": rec.progress, "/api/trust": rec.trust };
    if (method === "GET" && path in fixed) return json(fixed[path]);
    if (path === "/api/inspect") return json({ repo: false });
    if (path === "/api/reviews" && method === "POST") return json({ ...rec.review.job, id: newJob("review") }, 201);
    let m = path.match(/^\/api\/history\/(\d+)\/open$/);
    if (m) {
      const saved = rec.saved[m[1]];
      if (!saved) return json({ detail: "There's no saved review with that number." }, 404);
      return json({ ...saved, job: { ...saved.job, id: newJob(m[1]) } });
    }
    m = path.match(/^\/api\/reviews\/(\d+)\/(checklist|code|answers\/\d+)$/);
    const key = m && jobs.get(Number(m[1]));
    if (!key) return missing();
    if (m[2] === "checklist")
      return new Response(rec.checklists[key], { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
    if (m[2].startsWith("answers")) return json({ saved: false }); // nothing a visitor does is kept
    const q = url.searchParams;
    const hit = rec.code[key]?.[["file", "line", "around", "span"].map((k) => q.get(k)).join("|")];
    return hit ? json(hit.body, hit.status) : missing();
  };

  // The review's steps, one at a time, as the server streams them.
  window.EventSource = class {
    constructor() {
      this.listeners = {};
      recording.then(async (rec) => {
        for (const event of rec.review.events) {
          await new Promise((done) => setTimeout(done, STEP_MS));
          if (this.closed) return;
          for (const listener of this.listeners[event.type] || []) listener({ data: JSON.stringify(event) });
        }
      });
    }
    addEventListener(type, listener) {
      (this.listeners[type] ||= []).push(listener);
    }
    close() {
      this.closed = true;
    }
  };
})();
