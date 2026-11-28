# make.fun news-image-20261128

[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/tngrha/makefun-news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/tngrha/makefun-news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)


One 1024x1024 broadsheet image summing up the world's news of
**Saturday 28 November 2026** — 52 verified stories, a pinned world map,
a UTC timeline strip, a day-in-numbers strip and a date check.

## Run

```sh
python3 main.py            # writes /output/entry.png
```

Pure Python 3 standard library, no network, no fonts on disk. The program
draws the page with a hand-built vector serif into a raw RGB buffer and
encodes it as PNG. Two runs are byte-identical (deterministic).

## The image

- Masthead: "Saturday 28 November 2026" — 52 stories, 7 regions, 16 fields.
- 4 hero stories + 12 illustrated panels, each with a named source and a
  CLAIM / CONFIRMED / REPORTED verification tag.
- World map with 16 numbered pins matching the panels.
- "The day in UTC" timeline (6 timed events), day-in-numbers strip.
- 36 one-line briefs with named sources.
- Date-check box: 6 stories deliberately left out as older (or not-yet) news,
  each with its real date.
- Footer defines CLAIM and REPORTED and lists the sources.

## Stories

All 52 stories were collected live from reputable sources (AP, Reuters,
BBC, Al Jazeera, Guardian, CNBC, AFP, UN News, Phys.org and others) for
events that happened or were first reported on 28 November 2026.

## License

MIT. See LICENSE.
