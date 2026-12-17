# Visit statistics

The site counts visits with [Umami Cloud](https://umami.is): no cookies, nothing personal. It sends
only from the public site (`andferrario.github.io`), so a local copy counts nothing. The code is in
`frontend/public/assets/stats.js` (visits, home clicks, feedback) and `app.js` (everything else).

Each event carries at most one detail, under the key `dettaglio`, because Umami bills every detail
as one more event.

| Event | Sent when | Detail | Example detail |
|---|---|---|---|
| *(visit)* | a page opens: the home or a tournament | — | — |
| `Apri gara` | on the **home**, someone clicks a tournament in the list | the tournament's title | `Campionato Italiano Assoluto A1` |
| `Vista` | on a **tournament page**, a view is shown: the category list, one category, or the Cerca tab. Also when the page opens, for the view it opens on, and when going back | the view | `Categorie`, `Cerca`, `-60 kg Seniores Maschile` |
| `Cerca` | in Cerca, someone types at least 3 letters or picks a region or province, and stops for 1.5 s; the same search is counted once | the search | `"givanni"`, `Lombardia · Como` |
| `Guarda` | someone clicks a contest's video link: the video opens in the site's own player at the contest | the two athletes and the round, as the page shows them | `Natan GIVANNI vs Ismael MEHABRA · 1/16`, `… · Ripescaggio 1` |
| `Apri su YouTube` | in the site's player, someone clicks "Apri su YouTube" to watch on YouTube instead | the two athletes | `Natan GIVANNI vs Ismael MEHABRA` |
| `Condividi` | someone presses a share button (phone: share menu; computer: copy) | what was shared | `tutte le categorie`, `categoria -60 kg Seniores Maschile`, `atleta Natan GIVANNI`, `ricerca "givanni" · 1 atleti` |
| `Feedback` | someone clicks the link to the feedback form (any page) | — | — |

How they relate: a visit to the home followed by `Apri gara` is someone choosing a tournament; on
the tournament page, `Vista` and `Cerca` are browsing, `Guarda` is watching a contest, and `Apri su
YouTube` means they left the site's player for YouTube. Links made with a share button carry
`utm_source=shared`, so visits from them appear in Umami under Growth → UTM, as source `shared`.
