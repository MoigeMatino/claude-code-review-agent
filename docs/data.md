# What's saved, and how to look inside

The review page saves each finished review and your answers to one SQLite file on this computer.
Nothing is sent anywhere. Delete the file to forget everything.

| | Real reviews (`make serve`) | Demo (`make demo`) |
| --- | --- | --- |
| File | `~/.local/share/review-agent/reviews.db` | `~/.local/share/review-agent/demo.db` |
| Look inside | `make db` | `make demo-db` |

`--db PATH` saves somewhere else; `--no-save` saves nothing. The file can be read only by you.

## Look inside

`make demo-db` opens a SQL prompt. It's Python's own, so there is nothing to install. Paste a
question below, end it with `;`, press Enter. `.quit` leaves. If you prefer a window to a prompt,
[DB Browser for SQLite](https://sqlitebrowser.org/) opens the same file.

Try it: run `make demo`, review the invoicing folder, answer the three notes, then `make demo-db`.
For a longer history to ask about, `make demo-history` adds seven made-up reviews of a pretend
shop (folder `/sample/shop`) to the demo's file. Run it again to reset them. It never writes to
your real reviews.

## The tables

```
reviews    one row per finished review: when, which folder and branch, model, cost, cap, summary
findings   one row per note: file, line, severity, category, confidence, the words, the fix
strengths  what was done well, by review
answers    your latest answer to each note: got (Got it), later (Later), nope (Not a problem here)
```

The full definitions are in `review_agent/store.py`, or ask the file itself:

```sql
SELECT sql FROM sqlite_master WHERE type = 'table';
```

## Questions to ask it

**Every review, newest first**

```sql
SELECT id, started_at, folder, branch, status, round(cost_usd, 4) AS cost
FROM reviews ORDER BY id DESC;
```

**Each note and how you answered it**

```sql
SELECT r.id AS review, f.severity, f.category, f.title, coalesce(a.answer, '-') AS answer
FROM findings f
JOIN reviews r ON r.id = f.review_id
LEFT JOIN answers a ON a.finding_id = f.id
ORDER BY r.id, f.position;
```

**Where the reviewer is wrong: "Not a problem here" by kind of problem.** This one is about the
reviewer, not you. A high share means it raises false alarms of that kind.

```sql
SELECT f.category, count(*) AS notes,
       sum(a.answer = 'nope') AS not_a_problem,
       round(100.0 * sum(a.answer = 'nope') / count(a.answer)) AS pct_of_answered
FROM findings f LEFT JOIN answers a ON a.finding_id = f.id
GROUP BY f.category ORDER BY not_a_problem DESC;
```

**What keeps coming back, review after review.** The honest sign of learning is a kind of
problem that stops turning up in your code, not how many notes you clicked through.

```sql
SELECT f.category, count(DISTINCT f.review_id) AS in_reviews,
       min(r.started_at) AS first_seen, max(r.started_at) AS last_seen
FROM findings f JOIN reviews r ON r.id = f.review_id
WHERE r.status = 'ok'
GROUP BY f.category ORDER BY in_reviews DESC;
```

**What you're getting better at, as the "Your progress" page works it out.** For each kind of problem: in how many
of the earlier branch reviews it came up, and in how many of the last 3. False alarms left out.

```sql
WITH ranked AS (
  SELECT id, row_number() OVER (ORDER BY started_at DESC, id DESC) AS newest
  FROM reviews WHERE status = 'ok' AND files_changed > 0
), seen AS (
  SELECT DISTINCT r.id, r.newest, f.category
  FROM ranked r JOIN findings f ON f.review_id = r.id
  LEFT JOIN answers a ON a.finding_id = f.id
  WHERE a.answer IS NOT 'nope'
)
SELECT category,
       sum(newest > 3) AS in_earlier_reviews,
       sum(newest <= 3) AS in_last_3
FROM seen GROUP BY category ORDER BY in_last_3, in_earlier_reviews DESC;
```

**Notes per changed file, over time.** A smaller change has fewer notes, so compare like with
like: branch reviews only, divided by how many files changed.

```sql
SELECT r.id, r.started_at, r.branch, r.files_changed, count(f.id) AS notes,
       round(1.0 * count(f.id) / r.files_changed, 2) AS notes_per_file
FROM reviews r LEFT JOIN findings f ON f.review_id = r.id
WHERE r.status = 'ok' AND r.files_changed > 0
GROUP BY r.id ORDER BY r.id;
```

**What you put off: notes left for later, most urgent first**

```sql
SELECT r.started_at, f.severity, f.file || ':' || f.line AS place, f.title
FROM answers a JOIN findings f ON f.id = a.finding_id JOIN reviews r ON r.id = f.review_id
WHERE a.answer = 'later'
ORDER BY CASE f.severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END;
```

**What it costs**

```sql
SELECT count(*) AS reviews, round(sum(cost_usd), 4) AS total, round(avg(cost_usd), 4) AS average
FROM reviews;
```

## What these numbers can't tell you

- **"Got it" isn't "fixed".** It means you read the note. Whether you fixed it shows up only when
  the next review doesn't find it again.
- **Different projects aren't comparable.** Fewer notes on a simple project doesn't mean you
  improved.
- **The reviewer varies.** The same code can get slightly different notes on two runs. A trend
  needs several reviews, not two.
- **The demo always gives the same review,** so its numbers never change. It's there to practise
  the questions, not to read anything into them.
