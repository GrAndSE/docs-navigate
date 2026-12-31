import re
from pathlib import Path

from docs_navigate import views
from docs_navigate.docs import Docs, Page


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
    assert "<dt>blocked by</dt><dd><a" in html and ">engine/T-1</a>" in html
    assert '<dt>blocks</dt><dd><span class="empty">' in html
    assert "<dt>number</dt>" not in html
    assert html.index("</h1>") < html.index('<dl class="fields">')
    assert "Referred to by" in html and 'href="/game/architecture/overview.md"' in html
    assert "← <span" in html and "T-10</span> Tenth task →" in html
    assert '<li class="current"><a href="/game/tasks/T-2.md">' in html
    assert "<title>T-2 Second task · game</title>" in html


def test_bar_above_the_page_leads_from_the_project_to_the_page(docs):
    html = page_html(docs, "game", "tasks/T-2.md").split("<main>")[1]
    assert html.startswith(
        '<header class="topbar"><nav class="crumbs"><a class="project" href="/game/">game</a>'
        '<span class="sep">/</span><a href="/game/tasks/">tasks</a><span class="sep">/</span><span>T-2.md</span>'
        '</nav></header><div class="page"><article><h1 id="second-task">Second task</h1>'
    )
    folder = views.folder_view(docs, "game", "tasks").split("<main>")[1]
    assert '<span class="sep">/</span><span>tasks</span></nav></header><div class="page"><h1>tasks</h1>' in folder
    project = views.folder_view(docs, "game", "").split("<main>")[1]
    assert project.startswith(
        '<header class="topbar"><nav class="crumbs"><a class="project" href="/game/">game</a></nav></header>'
        '<div class="page"><h1>game</h1>'
    )
    assert "<span>All projects</span>" in views.home_view(docs)


def test_sidebar_lists_every_repository(docs):
    html = views.home_view(docs)
    sidebar = html.split("<main>")[0]
    assert '<h2><a class="project" href="/game/">game</a></h2>' in sidebar
    assert '<h2><a class="project" href="/engine/">engine</a></h2>' in sidebar
    assert html.index('href="/game/tasks/T-2.md"') < html.index('href="/game/tasks/T-10.md"')
    assert '<span class="dot status-need-to-decide" title="need_to_decide"></span>' in html
    assert ">Overview</a>" in html  # a page that is not an item is listed by its title only


def test_folder_page_lists_items_and_filters_by_status(docs):
    html = views.folder_view(docs, "game", "tasks")
    assert "<th>Page</th><th>status</th><th>blocked by</th>" in html
    assert html.count("<tr><td>") == 3
    assert '<a class="chip status-blocked" href="/game/tasks/?status=blocked"><span class="dot"></span>blocked' in html
    assert '<a class="chip current" href="/game/tasks/">All <b>3</b></a>' in html
    only = views.folder_view(docs, "game", "tasks", "blocked")
    assert only.count("<tr><td>") == 1 and "Second task</a></td>" in only
    assert '<a class="chip status-blocked current"' in only and '<a class="chip" href="/game/tasks/">' in only


def test_folder_page_shows_the_page_that_introduces_it(docs):
    html = views.folder_view(docs, "game", "architecture")
    assert '<p class="intro-name"><a href="/game/architecture/overview.md">overview.md</a></p>' in html
    assert html.index('<table class="pages">') < html.index('<section class="intro">') < html.index('<h1 id="overview">')
    assert '<section class="intro">' not in views.folder_view(docs, "game", "tasks")
    assert "About the engine docs" in views.folder_view(docs, "engine", "")


def test_repository_page_shows_its_readme_with_links_into_the_docs(docs):
    html = views.folder_view(docs, "game", "")
    assert '<p class="intro-name">README.md</p>' in html and '<h1 id="the-game">The game</h1>' in html
    assert '<a href="/game/architecture/overview.md">overview</a>' in html
    assert '<a href="/game/tasks">the tasks</a>' in html
    assert '<a class="reference" href="/game/tasks/T-2.md"' in html
    assert 'href="scripts/check.py" class="missing" title="Outside the docs folder"' in html
    assert "Not shown" not in html


def test_folder_page_filtered_by_status_shows_no_introduction(docs, repos):
    (repos["game"] / "tasks" / "README.md").write_text("# About the tasks\n", encoding="utf-8")
    fresh = type(docs)(repos)
    assert "About the tasks</h1>" in views.folder_view(fresh, "game", "tasks")
    assert "About the tasks</h1>" not in views.folder_view(fresh, "game", "tasks", "todo")


def test_headings_have_the_anchors_of_the_shown_page(docs):
    page = docs.pages["game", "architecture/combat.md"]
    assert views.headings(page) == [(1, "Combat", "combat"), (2, "Calls", "calls"), (2, "Calls", "calls-1")]


def test_worklog_entries_are_list_items_or_else_paragraphs():
    assert views.first_entries("# Day\n\n- one\n  more of one\n- two\n\ntext\n* three\n") == [
        "- one\n  more of one", "- two", "* three",
    ]
    assert views.first_entries("# Day\n\nFirst.\n\nSecond.\n") == ["- First.", "- Second."]


def test_project_page_shows_the_structure_of_the_architecture(docs):
    html = views.folder_view(docs, "game", "")
    assert '<h2><a href="/game/architecture/">Architecture</a> <span class="count">2</span></h2>' in html
    assert '<a href="/game/architecture/combat.md">Combat</a><span class="outline">' in html
    assert '<a href="/game/architecture/combat.md#calls">Calls</a> · <a href="/game/architecture/combat.md#calls-1">' in html


def test_project_page_shows_the_latest_days_of_the_worklog(docs, repos):
    worklog = views.folder_view(docs, "game", "").split("Worklog</a>")[1].split("</section>")[0]
    assert worklog.index('href="/game/worklog/2026-01-02.md"') < worklog.index('href="/game/worklog/2026-01-01.md"')
    assert '<li>Finished <a class="reference" href="/game/tasks/T-1.md"' in worklog
    assert "more →" not in worklog and "All 2 days" not in worklog

    lines = "".join(f"- Entry {number}.\n" for number in range(1, 8))
    for day in ("03", "04", "05"):
        (repos["game"] / "worklog" / f"2026-01-{day}.md").write_text(f"# 2026-01-{day}\n\n{lines}", encoding="utf-8")
    worklog = views.folder_view(type(docs)(repos), "game", "").split("Worklog</a>")[1].split("</section>")[0]
    assert "Entry 4." in worklog and "Entry 5." not in worklog
    assert '<a href="/game/worklog/2026-01-05.md">3 more →</a>' in worklog
    assert "2026-01-03" in worklog and "2026-01-02" not in worklog
    assert '<a href="/game/worklog/">All 5 days →</a>' in worklog


def test_project_page_lists_open_tasks_questions_and_decisions(docs):
    html = views.folder_view(docs, "game", "")
    tasks = html.split("Tasks</a>")[1].split("</section>")[0]
    assert "Second task" in tasks and "Tenth task" in tasks and "First task" not in tasks  # the first one is done
    assert tasks.index("Second task") < tasks.index("Tenth task")  # blocked comes before todo
    assert '<a href="/game/tasks/">All 3 tasks →</a>' in tasks
    questions = html.split("Questions to decide</a>")[1].split("</section>")[0]
    assert '<span class="count">1</span>' in questions and "Which sea?" in questions
    decisions = html.split("Latest decisions</a>")[1].split("</section>")[0]
    assert "Ships first" in decisions and '<span class="where">2026-01-02</span>' in decisions
    assert "Other folders" not in html and '<ul class="folders">' not in html


def test_project_page_lists_other_folders_and_has_blocks_only_for_what_exists(docs, repos):
    html = views.folder_view(docs, "engine", "")
    assert "Tasks</a>" in html and "Worklog</a>" not in html and "Architecture</a>" not in html
    (repos["engine"] / "notes").mkdir()
    (repos["engine"] / "notes" / "idea.md").write_text("# Idea\n", encoding="utf-8")
    html = views.folder_view(type(docs)(repos), "engine", "")
    assert '<h2>Other folders</h2><ul class="folders"><li><a class="folder" href="/engine/notes/">notes</a>' in html
    assert 'class="folder" href="/engine/tasks/"' not in html
    assert '<div class="cards">' not in views.folder_view(docs, "game", "tasks")


def test_first_paragraph_skips_headings_lists_tables_and_code():
    def first(text):
        return views.first_paragraph(Page("repo", "page.md", text))

    assert first("# Title\n\n## Part\n\nA **bold** start\nover two lines.\n\nSecond.\n") == "A bold start over two lines."
    assert first("# Title\n\n- item\n\n| a |\n\n```\ncode\n```\n\n> quote\n\n1. one\n\nText at last.\n") == "Text at last."
    assert first("# Title\n\n- only a list\n") == ""


def test_long_text_is_cut_at_a_word():
    assert views.shorten("one two three four", 12) == "one two…"
    assert views.shorten("short", 12) == "short"
    assert views.count(1, "open task") == "<b>1</b> open task" and views.count(0, "decision") == "<b>0</b> decisions"


def test_overview_shows_a_brief_of_every_project(docs):
    html = views.home_view(docs).split("<main>")[1]
    game, engine = html.split('<section class="card">')[1:]
    assert '<h2><a class="project" href="/game/">game</a></h2>' in game
    assert '<p class="about">The rules are in combat and decided in D-1. Open work: T-2 and engine/T-1.' in game
    assert '<li><a href="/game/tasks/"><b>2</b> open tasks</a></li>' in game
    assert '<li><a href="/game/questions/"><b>1</b> question to decide</a></li>' in game
    assert '<li><a href="/game/decisions/"><b>1</b> decision</a></li>' in game
    assert '<li><a href="/game/architecture/"><b>2</b> architecture pages</a></li>' in game
    assert '<span>Latest work</span> <a href="/game/worklog/2026-01-02.md">2026-01-02</a> Finished T-1 and wrote D-1.' in game
    assert '<p class="about">The first task is T-1.</p>' in engine  # no architecture, so from the page about the docs
    assert "<b>1</b> open task</a>" in engine and "Latest work" not in engine and "decision" not in engine


def test_overview_lists_the_folders_of_a_project_without_the_known_ones(tmp_path):
    (tmp_path / "notes" / "ideas").mkdir(parents=True)
    (tmp_path / "notes" / "ideas" / "one.md").write_text("# One\n", encoding="utf-8")
    html = views.home_view(Docs({"notes": tmp_path / "notes"}))
    assert '<a class="folder" href="/notes/ideas/">ideas</a>' in html


def test_pages_have_the_theme_switch_and_the_buttons_to_the_top(docs):
    html = page_html(docs, "game", "tasks/T-1.md")
    head = html.split("</head>")[0]
    assert head.index('<script src="/_static/theme.js"></script>') < head.index('<link rel="stylesheet"')
    assert '<button type="button" id="theme" class="icon-button" hidden ' in html
    assert '<button type="button" id="nav-top" class="icon-button" hidden ' in html.split("<main>")[0]
    assert html.split("<main>")[1].count('<p class="to-top" hidden><button type="button">') == 1
    assert "<script>" not in html and " style=" not in html and "onclick" not in html


def test_dark_colours_are_the_same_for_the_system_and_for_the_switch():
    css = (Path(views.__file__).parent / "static" / "style.css").read_text(encoding="utf-8")
    system = re.search(r':root:not\(\[data-theme="light"\]\) \{(.*?)\}', css, re.S)[1]
    switch = re.search(r':root\[data-theme="dark"\] \{(.*?)\}', css, re.S)[1]
    colours = [line.strip() for line in switch.splitlines() if line.strip().startswith("--")]
    assert colours and colours == [line.strip() for line in system.splitlines() if line.strip()]
    light = re.search(r":root \{(.*?)\}", css, re.S)[1]
    names = [line.split(":")[0].strip() for line in light.splitlines() if line.strip().startswith("--")]
    assert names == [colour.split(":")[0] for colour in colours]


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
