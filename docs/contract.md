# Data contract

The Python package (`judoreplay`) gathers and corrects the data; the website only shows it.
They meet here: `judoreplay export` writes JSON files that the frontend reads when it builds
the site. Anything the website needs comes from these files, and nothing else.

```
data/
  index.json                  the tournaments and the site's totals
  tournaments/<slug>.json     everything one tournament page shows
```

Rules:

- **Data, not wording.** Keys and values are in English, as JudoManager names them
  (`"U21 - Male"`, `"quarter-final"`), dates are ISO (`2026-11-07`). Translating, formatting
  dates and choosing what to show are the frontend's job.
- **Corrections already applied.** Links and winners include the hand corrections
  (`corrections.json`); the frontend never needs to know about them.
- **`version`** is at the top of every file. It goes up when a field is renamed or removed,
  or changes meaning; adding a field does not change it.
- Keys are `snake_case`. A missing value is `null` (or `""` for text that JudoManager leaves
  empty, such as a club's province).
- Video links are short YouTube links already set to the right moment
  (`https://youtu.be/<id>?t=<seconds>`), or `null` when the contest was not filmed.

## `index.json`

```json
{
  "version": 2,
  "tournaments": [
    {"slug": "campionato_italiano_assoluto_a2_2026", "title": "Campionato Italiano Assoluto A2",
     "date_from": "2026-11-07", "date_to": "2026-11-08", "venue": "Pala Pellicone",
     "contests": 552, "categories": 14}
  ],
  "totals": {"tournaments": 5, "contests": 2158, "athletes": 1392}
}
```

`tournaments` is newest first. `totals.athletes` counts people: someone in two tournaments
counts once.

## `tournaments/<slug>.json`

| Field | |
|---|---|
| `version`, `slug`, `title`, `date_from`, `date_to`, `venue`, `contests` | as in the index; `contests` is a count |
| `athletes` | one [athlete](#athlete) per person and category, by family name |
| `regions` | [regions](#region) → provinces → clubs, with athletes and medals |
| `categories` | one [category](#category) per age group and weight, in JudoManager's order |

### Athlete

`name`, `club`, `province`, `region`, `age` (JudoManager's age group, e.g. `"Veterans M2"`),
`category` (the weight, e.g. `"-55 kg"`), `medal` (`"gold"`, `"silver"`, `"bronze"` or `null`)
and `bouts`, in the order they were fought:

| `bouts[]` | |
|---|---|
| `round` | JudoManager's name: `"1/16"`, `"quarter-final"`, `"rep-round 1"`, `"rep-final"`, `"semi-final"`, `"bronze"`, `"final"`, or `"round 2"` in a pool |
| `opponent` | `{name, club, province, region}` |
| `won` | `true`, `false`, or `null` when JudoManager has no result |
| `walkover` | `true` when the contest was not fought |
| `link` | video link or `null` |

### Region

`{name, athletes, medals: {gold, silver, bronze}, provinces: [...]}`; each province has the
same fields with `clubs` instead of `provinces`, and each club is `{name, athletes, medals}`.
Clubs outside Italy, or whose province is unknown, are under the region `"Other"`.

### Category

| Field | |
|---|---|
| `age`, `name` | age group and weight |
| `athletes` | how many took part |
| `ranking` | `[{place, name, club}]`, the official placings |
| `draw` | every contest and bye by fight number, to lay out the bracket and the pools |

A `draw` entry is `{fight, pool, round, white, blue, winner, walkover, link}`: `fight` is the
fight number, `pool` is `1`–`4` for the bracket's pools and `0` for the final block, `round` is
named as in `bouts`, each side is an athlete as `{name, club, province, region}`, and `winner` is
`"white"`, `"blue"` or `null`. A bye has `blue: null`.

## Versions

- **2** (2026-12-17): `categories[].rounds` and `final_link` removed (the site draws everything
  from `draw`); `bouts[].round` keeps JudoManager's names, as `draw` does.
- **1** (2026-12-17): first version.
