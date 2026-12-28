# 20: A one-minute video

Date: 2026-12-28. Closes #23.

## In plain words

There's now a one-minute video of second look, for the README and the portfolio site, because
most people will watch a minute before they click anything. A script makes it: a browser walks
through the live demo while its screen is recorded, then ffmpeg turns that into a small video.
Change the page, run `make video`, and the video is up to date.

## The plan

1. Drive a headless browser through the public demo, recording its screen.
2. Show where each click lands, so a viewer can follow.
3. Join the frames into an MP4 small enough for a web page, plus a poster image.
4. Decide, with the owner, whether a scripted demo is honest enough to show.

## What was done

- **`scripts/record-video.mjs`** (`make video`): Chrome, controlled over its DevTools protocol
  with Node's own WebSocket, so nothing to install from npm. It records the page's screencast
  while it walks through: the start page, the seven steps, "Almost ready. Two things first.", the
  first note with its code and fix, "the idea behind it", all three answers, the ready screen, the
  progress page and the trust page.
- **A visible pointer** glides to each button and pulses before the click. It's drawn by the
  recorder only; the site never has it.
- **Timing from the frames.** Chrome sends a frame only when the screen changes, so each frame is
  held until the next one, using Chrome's own timestamps. ffmpeg's concat format takes those
  durations directly, then the video is resampled to 30 frames a second, H.264, with
  `+faststart` so it starts playing before it's fully downloaded. 60 seconds, 1.1 MB.
- **A poster** taken mid-recording with the pointer hidden: the ready check. It's what the README
  and the site show before the video plays.
- **README:** the poster links to the video, with a caption saying it's the scripted demo. The
  status box, still dated 24 December and "milestone 1", now says what's true: built and tested,
  not yet measured.

## A change after the first version

The owner wanted the demo on the repository as well as on the site. GitHub doesn't play an MP4
from the repository inside a README, only a GIF, so `make video` now also writes a 2.4 MB GIF
(960 px, 8 frames a second, one 96-colour palette, text still readable). It sits at the top of the
README, under the status, with links to the live demo and the full video. The README also gets a
**Contents** list, and a test (`tests/test_readme.py`) fails if a section is missing from it or a
link doesn't match GitHub's anchor. From now on, every README gets one.

## A rule changed, on purpose

Issue #23 said "real runs only: no fake Claude in a demo". The live demo is scripted, and live
runs wait on billing. The owner chose to use this video now, clearly labelled: the "Demo: no
Claude, no cost" badge is on screen the whole time and the caption says so. The rule is now
"real runs, or a demo labelled as one" (decision 025). It gets re-recorded from a real run once
billing works.

## What I learned

- **The last frame needs care.** Chrome sends no frames while the screen is still, so the first
  cut held the trust page for one second, not five. The last frame now lasts until recording
  stops.
- **Show the click.** Without a pointer, screens just change, and a viewer can't tell why.
- **The poster is the thumbnail.** The first poster had the pointer sitting on the text; most
  people see the poster and never press play.

## Questions you could be asked

**Why script the video instead of screen-recording by hand?**
So it can be redone in a minute after any change, the same way each time. A hand recording goes
stale the first time the page changes.

**Isn't showing a scripted demo misleading?**
Only if it pretends otherwise. The badge is in every frame, the caption says "scripted Claude",
and the trust page in the video says the real reviewer isn't measured yet.
