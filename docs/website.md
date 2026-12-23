# The website

Static pages in Italian, built with [Astro](https://astro.build) from the data that `judoreplay export`
writes ([contract.md](contract.md)). Code and documents are in English.

## Pages

* **Home** (`frontend/src/pages/index.astro`): the list of tournaments.
* **A tournament** (`frontend/src/pages/[slug]/index.astro`), with two views:
  * **Categorie**: every category with its podium. Open one for the final ranking and the draw: pools,
    final block and repechage, with every contest and bye in its place.
  * **Cerca**: athletes by name or club, by region and province, each with their contests and medals.
    With nothing searched, every club by region and province.

A tournament page holds only its title, link preview and data. The code and styles all pages share are in
`frontend/public/assets/` (`app.js`, `site.css`), so a change of look touches those files, not every page.
The site's name, address, feedback form and statistics tag are in `frontend/src/site.ts`.

## Player

Every contest plays in one player on the page. Another contest of the same video only moves the playhead:
in the YouTube app, a second link to a video already open often kept the old position. The player is at
the bottom on phones and smaller screens, and at the right from 1400 px of width. A button carries on
watching on YouTube.

## Sharing

Every share button gives a summary line and a link to the same view of the site, so what is shared stays up
to date: the share menu on a phone, copied text on a computer.

* A category's address uses its name (`#category/57-kg-seniores-femminile`), so it keeps working when the
  list of categories changes. Older addresses with its position (`#category/3`) still open.
* `utm_source=shared` lets the statistics count visits from shared links ([analytics.md](analytics.md)).
* Link previews show `frontend/public/og.png`, drawn by `scripts/og_image.py`.

## Publishing

At every push to `main`, GitHub Actions (`.github/workflows/deploy.yml`) runs the tests, exports the data,
builds the site, checks it and puts it on GitHub Pages. Neither the exported data nor the built site is
kept in git: both are written again from `tournaments/` and `corrections/`, so every page can be rebuilt
even if the source drops an old tournament.
