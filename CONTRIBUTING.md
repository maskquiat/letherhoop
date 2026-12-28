# How changes reach letherhoop.com

The live site is whatever is on the `main` branch. GitHub Pages publishes it a minute or two after each change.

## Two kinds of changes

| Kind | Examples | How it lands |
| --- | --- | --- |
| Site changes | Design, new pages or features, wording on the home page, scripts | A pull request. Nothing goes live until Ken or his wife clicks **Merge**. |
| Data updates | Approved listings in `programs.json`, dates in `data/events.json`, the rebuilt program pages, calendar and sitemap | Straight to `main`. Each change was already checked against its source or approved in the review queue. |

## Reviewing a pull request

1. Open the pull request on GitHub and read "What changed".
2. Look at the **Files changed** tab if you want the detail.
3. Click **Merge pull request**, then **Confirm merge**. The site updates in a minute or two.
4. If something looks wrong, leave a comment instead of merging. Nothing goes live.

## Rebuilding pages after a data change

```
python3 tools/build_site.py
```

This rewrites `programs/*.html`, `about.html`, `how-we-check.html`, `calendar.html`, `calendar/*.ics`, `events.json`, `sitemap.xml`, `robots.txt` and the home page counters from `programs.json` and `data/events.json`.

## Links between pages

Link to the clean address: `/`, `calendar`, `programs/<slug>`, never `index.html` or `calendar.html`. Both work for visitors, but Google treats them as two pages.
