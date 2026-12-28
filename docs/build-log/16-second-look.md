# 16: The name: second look

Date: 2026-12-28. Closes #46.

## In plain words

The tool is now called "second look". The old name, "review agent", described how it's built.
The new one says what it's for: a careful second pair of eyes before you open a pull request. The
name came from the tool's own trust page, which ended with "a second look from a person still
matters". That line now says "a person's review still matters", so the name and the advice don't
collide.

## What was done

- The page's top bar ("second", then "look" in teal) and the browser tab say "second look". So do
  the README, the explainer and the server's own name.
- The trust page's closing line is reworded, as above.
- **Unchanged on purpose:** the commands (`review-agent`, `review-agent-serve`, `make demo`), the
  Python package `review_agent`, the data folder `~/.local/share/review-agent` and the GitHub
  repository `claude-code-review-agent`. Renaming those would break links from the site and the
  articles, and anyone's saved history, for no gain to a user.
- One test: the page is called "second look", and the advice about people doesn't borrow the
  product's name. 246 tests in all.
- The main screenshots are retaken with the new name.

## What I learned

- **Name the job, not the machine.** "Agent" is how it works; "second look" is the reason you'd
  open it.
- **A name can come from the product's own voice.** It was already in the trust page's last
  line, written for a different reason.
- **Rename the surface, keep the plumbing.** A visible name can change in an afternoon. Command
  and repository names are promises to everyone who already uses them.

## Questions you could be asked

**Why not rename the repository too?**
Links from the portfolio site and the articles point at it. GitHub redirects old links, but the
gain is cosmetic and the risk isn't. The README says the old name is still the repository's.

**Doesn't "second look" undersell it?**
It's meant to. The trust page says it can miss things and be wrong; the name sets the same
expectation: a careful second look, not the final word.
