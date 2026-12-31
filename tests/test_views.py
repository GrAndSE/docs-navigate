from docs_navigate import views


def page_html(docs, repo, path):
    return views.page_view(docs, docs.pages[repo, path])


def test_references_in_text_become_links(docs):
    html = views.render_markdown(docs, docs.pages["game", "architecture/overview.md"])
    assert '<a class="reference" href="/game/tasks/T-2.md" title="Second task (blocked)">T-2</a>' in html
    assert '<a class="reference" href="/engine/tasks/T-1.md" title="Engine task (in progress)">engine/T-1</a>' in html
    assert '<td><a class="reference" href="/game/questions/Q-1.md"' in html


def test_references_that_can_not_be_followed_are_not_links(docs):
    html = views.render_markdown(docs, docs.pages["game", "architecture/overview.md"])
    assert "Not opened: other/T-1." in html
    assert '<span class="missing" title="No such item">T-9</span>' in html
    assert "<code>T-1</code>" in html
    assert "tasks/T-1.md stays text" in html


def test_markdown_links_point_into_the_app(docs):
    html = views.render_markdown(docs, docs.pages["game", "architecture/overview.md"])
    assert '<a href="/game/architecture/combat.md#calls">combat</a>' in html
    assert '<a href="/game/decisions/D-1.md">D-1</a>' in html  # no link inside a link
    assert '<img src="/game/architecture/images/map.png" alt="map"' in html
    assert '<a href="https://example.com/T-1">site</a>' in html
    assert 'href="/game/architecture/gone.md" class="missing" title="No such file"' in html
    assert 'href="../../README.md" class="missing" title="Outside the docs folder"' in html


def test_html_in_a_file_is_shown_as_text(docs):
    assert "<script>" not in page_html(docs, "game", "architecture/overview.md")
    assert "&lt;b&gt;fjord&lt;/b&gt;" in page_html(docs, "game", "tasks/T-2.md")


def test_headings_get_anchors(docs):
    html = views.render_markdown(docs, docs.pages["game", "architecture/combat.md"])
    assert '<h1 id="combat">' in html and '<h2 id="calls">' in html and '<h2 id="calls-1">' in html


def test_page_shows_fields_backlinks_and_neighbours(docs):
    html = page_html(docs, "game", "tasks/T-2.md")
    assert '<span class="status status-blocked">blocked</span>' in html
    assert "<th>blocked by</th><td><a" in html and ">engine/T-1</a>" in html
    assert '<th>blocks</th><td><span class="empty">' in html
    assert "<th>number</th>" not in html
    assert html.index("</h1>") < html.index('<table class="fields">')
    assert "Referred to by" in html and 'href="/game/architecture/overview.md"' in html
    assert "← <span" in html and "T-10</span> Tenth task →" in html
    assert '<li class="current"><a href="/game/tasks/T-2.md">' in html
    assert "<title>T-2 Second task · game</title>" in html


def test_sidebar_lists_every_repository(docs):
    html = views.home_view(docs)
    assert '<h2><a href="/game/">game</a></h2>' in html and '<h2><a href="/engine/">engine</a></h2>' in html
    assert html.index('href="/game/tasks/T-2.md"') < html.index('href="/game/tasks/T-10.md"')
    assert '<span class="dot status-need-to-decide" title="need_to_decide"></span>' in html
    assert ">Overview</a>" in html  # a page that is not an item is listed by its title only


def test_folder_page_lists_items_and_filters_by_status(docs):
    html = views.folder_view(docs, "game", "tasks")
    assert "<th>Page</th><th>status</th><th>blocked by</th>" in html
    assert html.count("<tr><td>") == 3
    assert 'href="/game/tasks/?status=blocked"' in html
    only = views.folder_view(docs, "game", "tasks", "blocked")
    assert only.count("<tr><td>") == 1 and "Second task</a></td>" in only


def test_status_label_shows_spaces_for_underscores():
    assert views.status_badge("need_to_decide") == '<span class="status status-need-to-decide">need to decide</span>'
    assert views.status_badge("in review") == '<span class="status status-in-review">in review</span>'


def test_search_page_marks_the_words(docs):
    html = views.search_view(docs, "longship <b>")
    assert "1 pages for" in html
    assert "Sail the <mark>longship</mark> to the <mark>&lt;b&gt;</mark>fjord&lt;/b&gt;." in html
    assert 'value="longship &lt;b&gt;"' in html


def test_plain_takes_markdown_signs_out():
    assert views.plain("- **Trust** in [D-4](../decisions/D-4.md)") == "Trust in D-4"
    assert views.plain("| a | `b` |") == "a · b"
    assert views.plain("### Heading") == "Heading"
