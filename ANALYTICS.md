# Visit statistics

The site counts visits with [Umami Cloud](https://umami.is): no cookies, nothing personal. It sends
only from the public site (`andferrario.github.io`), so a local copy counts nothing. The code is in
`frontend/public/assets/stats.js` (visits, home clicks, feedback) and `app.js` (everything else).

Event names and the fixed words in the details are in English; what the page shows (tournament
titles, categories, rounds, what was searched) stays as the page shows it, in Italian. Until
2026-12-23 the names were in Italian too: Umami keeps those events apart, under their old names
(last column).

Each event carries at most one detail, under the key `detail` (`dettaglio` until 2026-12-23),
because Umami bills every detail as one more event.

| Event | Sent when | Detail | Example detail | Old name |
|---|---|---|---|---|
| *(visit)* | a page opens: the home or a tournament | — | — | — |
| `open_tournament` | on the **home**, someone clicks a tournament in the list | the tournament's title | `Campionato Italiano Assoluto A1` | `Apri gara` |
| `open_section` | on a **tournament page**, a section is shown: the category list, one category, or the Cerca tab. Also when the page opens, for the section it opens on, and when going back | the section | `categories`, `search`, `-60 kg Seniores Maschile` | `Vista` |
| `search` | in Cerca, someone types at least 3 letters or picks a region or province, and stops for 1.5 s; the same search is counted once | the search | `"givanni"`, `Lombardia · Como` | `Cerca` |
| `play_video` | someone clicks a contest's video link: the video opens in the site's own player at the contest | the two athletes and the round, as the page shows them | `Natan GIVANNI vs Ismael MEHABRA · 1/16`, `… · Ripescaggio 1` | `Guarda` |
| `open_youtube` | in the site's player, someone clicks "Apri su YouTube" to watch on YouTube instead | the two athletes | `Natan GIVANNI vs Ismael MEHABRA` | `Apri su YouTube` |
| `share` | someone presses a share button (phone: share menu; computer: copy) | what was shared | `all categories`, `category -60 kg Seniores Maschile`, `athlete Natan GIVANNI`, `contest Natan GIVANNI vs Ismael MEHABRA · -60 kg Seniores Maschile`, `search "givanni" · 1 athletes` | `Condividi` |
| `feedback` | someone clicks the link to the feedback form (any page) | — | — | `Feedback` |

How they relate: a visit to the home followed by `open_tournament` is someone choosing a
tournament; on the tournament page, `open_section` and `search` are browsing, `play_video` is
watching a contest, and `open_youtube` means they left the site's player for YouTube. Links made with a share button carry
`utm_source=shared`, so visits from them appear in Umami under Growth → UTM, as source `shared`.
