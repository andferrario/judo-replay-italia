from judo_replay_italia.site import publish


def page(title, description, dates):
    return (f'<html><head><title>{title} · Judo Replay Italia</title><meta name="description" content="{description}">'
            f'<meta name="jm-dates" content="{dates}"><meta name="jm-counts" content="14 300"></head>'
            '<script>\nconst DATA = {"athletes": [{"name": "Maria ROSSI", "club": "GDF"}]};\n</script></html>')


def test_publish_writes_the_page_and_lists_tournaments_newest_first(tmp_path):
    site = tmp_path / "docs"
    for slug, title, description, dates in [("a2", "A2", "7–8 novembre 2026 · Rome", "2026-11-07 2026-11-08"),
                                            ("a1", "A1", "12 dicembre 2026 · Milan", "2026-12-12 2026-12-12")]:
        publish(page(title, description, dates), slug, site)

    assert (site / "a1" / "index.html").read_text(encoding="utf-8") == page("A1", "12 dicembre 2026 · Milan", "2026-12-12 2026-12-12")
    index = (site / "index.html").read_text(encoding="utf-8")
    assert index.index('href="a1/"') < index.index('href="a2/"')
    assert "7–8 novembre 2026 · Rome" in index
    assert "7<small>NOV</small>" in index
    assert "<b>A1</b>" in index and "14 categorie · 300 incontri" in index
    assert "<b>600</b><span>incontri</span>" in index and "Gare 2026" in index
    assert "https://tally.so/r/rDKOgM?gara=Home" in index
    assert (site / "og.png").exists() and 'og:image" content="https://' in index
    assert 'data-domains="andferrario.github.io"' in index and '<script src="assets/stats.js"></script>' in index
    assert (site / "assets" / "app.js").exists() and (site / "assets" / "site.css").exists()
    assert (site / "assets" / "favicon.svg").exists() and 'href="assets/favicon.svg"' in index
    assert "<b>1</b><span>atleti</span>" in index  # the same athlete in both counts once
