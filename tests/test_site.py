from judomanager_links.site import publish


def page(title, description):
    return f'<html><head><title>{title}</title><meta name="description" content="{description}"></head></html>'


def test_publish_copies_the_page_and_lists_tournaments_newest_first(tmp_path):
    site = tmp_path / "docs"
    for slug, title, description in [("a2", "A2", "2026-11-07 – 2026-11-08 · Rome"),
                                      ("a1", "A1", "2026-12-12 · Milan")]:
        src = tmp_path / slug / "index.html"
        src.parent.mkdir()
        src.write_text(page(title, description), encoding="utf-8")
        publish(src, slug, site)

    assert (site / "a1" / "index.html").read_text(encoding="utf-8") == page("A1", "2026-12-12 · Milan")
    index = (site / "index.html").read_text(encoding="utf-8")
    assert index.index('href="a1/"') < index.index('href="a2/"')
    assert "2026-11-07 – 2026-11-08 · Rome" in index
