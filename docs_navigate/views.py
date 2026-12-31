"""Turn the docs into HTML pages."""
import posixpath
import re
from html import escape
from urllib.parse import quote, urlencode, urlsplit

from markdown_it import MarkdownIt
from markdown_it.token import Token

from docs_navigate.docs import REFERENCE, Page, is_relative, link_path, natural, url

# Raw HTML in a Markdown file is shown as text, so a file can't run scripts.
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
# A folder in the sidebar is open if it has the current page or at most this many entries.
OPEN_FOLDER_SIZE = 15
# The page of a project shows this many days of the worklog, and this many entries of each.
WORKLOG_DAYS, WORKLOG_ENTRIES = 3, 4
# It lists this many open tasks and open questions, and this many of the latest decisions.
LISTED_ITEMS, LISTED_DECISIONS = 8, 5
# Open tasks are listed in this order of status. Tasks with a FINISHED status are left out.
TASK_ORDER = ["in progress", "in review", "blocked", "need to decide", "todo", "on hold"]
FINISHED = ["done"]
# A question with this status waits for a decision. need_to_decide counts too.
UNDECIDED = "need to decide"
# The overview of all projects cuts the brief of a project and its latest work to this many letters.
BRIEF_LENGTH = 280
THEME_ICON = (
    '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">'
    '<circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" stroke-width="1.5"/>'
    '<path d="M8 1.75a6.25 6.25 0 0 1 0 12.5z" fill="currentColor"/></svg>'
)


def slug(text):
    """Turn "Need to decide" into "need-to-decide", for anchors and CSS classes."""
    return re.sub(r"[\s_]+", "-", re.sub(r"[^\w\s-]", "", text.lower()).strip())


def status_badge(status):
    """Return the label for a status. need_to_decide is shown as "need to decide"."""
    return f'<span class="status status-{slug(status)}">{escape(status.replace("_", " "))}</span>'


def page_label(page):
    """Return the name of a page for lists: the title, with the number of an item in front."""
    if page.title == page.stem or not REFERENCE.fullmatch(page.stem):
        return escape(page.title)
    return f'<span class="number">{escape(page.stem)}</span> {escape(page.title)}'


def reference_link(page, text):
    """Return the link for a reference such as T-1. page is None if no such item exists."""
    if page is None:
        return f'<span class="missing" title="No such item">{escape(text)}</span>'
    title = page.title + (f" ({page.status})" if page.status else "")
    return f'<a class="reference" href="{escape(page.url)}" title="{escape(title)}">{escape(text)}</a>'


def link_references(docs, repo, text):
    """Escape text and turn the references in it, such as T-1 or engine/T-1, into links."""
    out, end = [], 0
    for match in REFERENCE.finditer(text):
        if match[1] and match[1] not in docs.repos:
            continue  # the name in front is not an opened repository
        out.append(escape(text[end:match.start()]))
        out.append(reference_link(docs.find(repo, match[1], match[2]), match[0]))
        end = match.end()
    return "".join(out) + escape(text[end:])


def set_link(docs, page, token, name):
    """Point a relative link or image of page to its address in the app."""
    href = token.attrGet(name) or ""
    path = link_path(page, href)
    if path is None:
        if is_relative(href):
            token.attrJoin("class", "missing")
            token.attrSet("title", "Outside the docs folder")
        return
    fragment = urlsplit(href).fragment
    token.attrSet(name, url(page.repo, path) + (f"#{fragment}" if fragment else ""))
    if not (docs.repos[page.repo] / path).exists():
        token.attrJoin("class", "missing")
        token.attrSet("title", "No such file")


def link_children(docs, page, children):
    """Fix the links in one run of text and link the references outside links and code."""
    out, depth = [], 0
    for child in children:
        if child.type == "link_open":
            depth += 1
            set_link(docs, page, child, "href")
        elif child.type == "link_close":
            depth -= 1
        elif child.type == "image":
            set_link(docs, page, child, "src")
        elif child.type == "text" and not depth and REFERENCE.search(child.content):
            content = link_references(docs, page.repo, child.content)
            child = Token("html_inline", "", 0)
            child.content = content
        out.append(child)
    return out


def set_anchors(tokens):
    """Give every heading in tokens an anchor, and return them as (level, text, anchor)."""
    found, used = [], {}
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            text = tokens[index + 1].content
            anchor = slug(text) or "section"
            used[anchor] = used.get(anchor, -1) + 1
            anchor = f"{anchor}-{used[anchor]}" if used[anchor] else anchor
            token.attrSet("id", anchor)
            found.append((int(token.tag[1]), text, anchor))
    return found


def headings(page):
    """Return the headings of page as (level, text, anchor), with the anchors they have when shown."""
    return set_anchors(MARKDOWN.parse(page.body))


def render_markdown(docs, page):
    """Return the text of page as HTML."""
    tokens = MARKDOWN.parse(page.body)
    set_anchors(tokens)
    for token in tokens:
        if token.type == "inline":
            token.children = link_children(docs, page, token.children or [])
    return MARKDOWN.renderer.render(tokens, MARKDOWN.options, {})


def field_value(docs, page, field):
    """Return one field of page as HTML: a badge for the status, links for references."""
    value = page.fields[field]
    if field == "status":
        return status_badge(value)
    if re.fullmatch(r"\[.*\]", value):
        value = value[1:-1].strip()
    return link_references(docs, page.repo, value) or '<span class="empty">–</span>'


def bar(crumbs):
    """Return the bar at the top of a page, which says where the page is."""
    return f'<header class="topbar"><nav class="crumbs">{crumbs}</nav></header>'


def crumbs(repo, path):
    """Return the bar that leads from the project to path: the project, its folders, the page."""
    parts = path.split("/") if path else []
    out = [f'<a class="project" href="{escape(url(repo))}">{escape(repo)}</a>']
    for index, part in enumerate(parts):
        if index == len(parts) - 1:
            out.append(f"<span>{escape(part)}</span>")
        else:
            address = url(repo, "/".join(parts[:index + 1])) + "/"
            out.append(f'<a href="{escape(address)}">{escape(part)}</a>')
    return bar('<span class="sep">/</span>'.join(out))


def status_counts(pages):
    """Return {status: number of pages}, in the order the statuses first appear."""
    counts = {}
    for page in pages:
        if page.status:
            counts[page.status] = counts.get(page.status, 0) + 1
    return counts


def status_chips(address, pages, chosen=None, with_all=False):
    """Return the links that show a folder filtered by one status."""
    counts = status_counts(pages)
    if not counts:
        return ""
    chips = []
    if with_all:
        current = "" if chosen else " current"
        chips.append(f'<a class="chip{current}" href="{escape(address)}">All <b>{len(pages)}</b></a>')
    for status, count in counts.items():
        current = " current" if status == chosen else ""
        target = f"{address}?{urlencode({'status': status})}"
        chips.append(
            f'<a class="chip status-{slug(status)}{current}" href="{escape(target)}">'
            f'<span class="dot"></span>{escape(status.replace("_", " "))} <b>{count}</b></a>'
        )
    return f'<p class="chips">{"".join(chips)}</p>'


def tree(docs, repo, folder, current):
    """Return the nested list of the folders and pages in folder, for the sidebar."""
    folders, pages = docs.children(repo, folder)
    out = ["<ul>"]
    for page in pages:
        here = ' class="current"' if page.key == current else ""
        dot = ""
        if page.status:
            dot = f'<span class="dot status-{slug(page.status)}" title="{escape(page.status)}"></span>'
        out.append(f'<li{here}><a href="{escape(page.url)}">{dot}{page_label(page)}</a></li>')
    for name in folders:
        path = f"{folder}/{name}" if folder else name
        count = len(docs.below(repo, path))
        has_current = current is not None and current[0] == repo and current[1].startswith(path + "/")
        is_open = " open" if has_current or count <= OPEN_FOLDER_SIZE else ""
        out.append(
            f"<li><details{is_open}><summary>"
            f'<a href="{escape(url(repo, path))}/">{escape(name)}</a> <span class="count">{count}</span>'
            f"</summary>{tree(docs, repo, path, current)}</details></li>"
        )
    out.append("</ul>")
    return "".join(out)


def layout(docs, title, top, content, current=None, query=""):
    """Return a whole page: the sidebar with every project, and next to it the bar top and content."""
    repos = "".join(
        f'<section><h2><a class="project" href="{escape(url(repo))}">{escape(repo)}</a></h2>'
        f'{tree(docs, repo, "", current)}</section>'
        for repo in docs.repos
    )
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title>"
        '<script src="/_static/theme.js"></script>'
        '<link rel="stylesheet" href="/_static/style.css"></head><body>'
        '<nav class="sidebar"><div class="sidebar-top"><a class="brand" href="/">Docs</a>'
        '<button type="button" id="theme" class="icon-button" hidden '
        f'title="Switch between the light and the dark theme">{THEME_ICON}</button></div>'
        '<form action="/search" role="search">'
        f'<input type="search" name="q" placeholder="Search" aria-label="Search" value="{escape(query)}">'
        f'</form><p class="label">Projects</p><div id="tree">{repos}</div>'
        '<button type="button" id="nav-top" class="icon-button" hidden '
        'title="To the top of the navigation">↑</button></nav>'
        f'<main>{top}<div class="page">{content}'
        '<p class="to-top" hidden><button type="button">↑ To top</button></p></div></main>'
        '<script src="/_static/app.js"></script></body></html>\n'
    )


def page_view(docs, page):
    """Return the page that shows one Markdown file."""
    rows = "".join(
        f"<dt>{escape(field)}</dt><dd>{field_value(docs, page, field)}</dd>"
        for field in page.fields if field != "number"
    )
    fields = f'<dl class="fields">{rows}</dl>' if rows else ""
    body = render_markdown(docs, page)
    if body.startswith("<h1"):  # the fields go under the title
        title, end, rest = body.partition("</h1>")
        body = title + end + fields + rest
    else:
        body = fields + body
    out = [f"<article>{body}</article>"]

    backlinks = docs.backlinks(page)
    if backlinks:
        items = "".join(
            f'<li><a href="{escape(other.url)}">{page_label(other)}</a> '
            f'<span class="where">{escape(other.repo)}/{escape(other.folder)}</span></li>'
            for other in backlinks
        )
        out.append(f'<section class="backlinks"><h2>Referred to by</h2><ul>{items}</ul></section>')

    pages = docs.children(page.repo, page.folder)[1]
    index = pages.index(page)
    before = after = "<span></span>"
    if index:
        before = f'<a href="{escape(pages[index - 1].url)}">← {page_label(pages[index - 1])}</a>'
    if index + 1 < len(pages):
        after = f'<a href="{escape(pages[index + 1].url)}">{page_label(pages[index + 1])} →</a>'
    if len(pages) > 1:
        out.append(f'<nav class="neighbours">{before}{after}</nav>')
    title = f"{page.stem} {page.title}" if REFERENCE.fullmatch(page.stem) else page.title
    return layout(docs, f"{title} · {page.repo}", crumbs(page.repo, page.path), "".join(out), current=page.key)


def folder_list(docs, repo, folder, skip=()):
    """Return the list of the folders inside folder, with what is in each. Those in skip are left out."""
    items = []
    for name in docs.children(repo, folder)[0]:
        if name in skip:
            continue
        path = f"{folder}/{name}" if folder else name
        pages = docs.below(repo, path)
        address = url(repo, path) + "/"
        items.append(
            f'<li><a class="folder" href="{escape(address)}">{escape(name)}</a> '
            f'<span class="count">{len(pages)}</span>{status_chips(address, pages)}</li>'
        )
    return f'<ul class="folders">{"".join(items)}</ul>' if items else ""


def card(title, address, count, body, more=""):
    """Return one block of the page of a project.

    more is the text of a link to the whole folder, for a block that doesn't list everything.
    """
    if more:
        more = f'<p class="more"><a href="{escape(address)}">{escape(more)} →</a></p>'
    return (
        f'<section class="card"><h2><a href="{escape(address)}">{escape(title)}</a> '
        f'<span class="count">{count}</span></h2>{body}{more}</section>'
    )


def item_list(rows, empty):
    """Return a list of (text on the left, text on the right) rows, or empty if there are none."""
    if not rows:
        return f'<p class="empty">{escape(empty)}</p>'
    items = "".join(f"<li><span>{left}</span>{right}</li>" for left, right in rows)
    return f'<ul class="items">{items}</ul>'


def page_link(page):
    return f'<a href="{escape(page.url)}">{page_label(page)}</a>'


def architecture_card(docs, repo, pages):
    """Return the block with the structure of the architecture: every page with its sections."""
    items = []
    for page in pages:
        sections = " · ".join(
            f'<a href="{escape(page.url)}#{escape(anchor)}">{escape(plain(text))}</a>'
            for level, text, anchor in headings(page) if level == 2
        )
        items.append(f'<li>{page_link(page)}<span class="outline">{sections}</span></li>')
    body = f'<ul class="structure">{"".join(items)}</ul>'
    return card("Architecture", url(repo, "architecture") + "/", len(pages), body)


def first_entries(body):
    """Return the entries of a worklog page: its list items, or else its paragraphs."""
    items, paragraphs, current = [], [], None
    for line in body.splitlines():
        if re.match(r"[-*+] ", line):
            current = [line]
            items.append(current)
        elif current is not None and line.startswith((" ", "\t")):
            current.append(line)
        elif line.strip():
            current = None
            if not line.startswith("#"):
                paragraphs.append(f"- {line.strip()}")
    return ["\n".join(item) for item in items] or paragraphs


def worklog_card(docs, repo, pages):
    """Return the block with the latest days of the worklog and their first entries."""
    out = []
    for page in pages[:WORKLOG_DAYS]:
        entries = first_entries(page.body)
        shown = Page(repo, page.path, "\n".join(entries[:WORKLOG_ENTRIES]))
        more = len(entries) - WORKLOG_ENTRIES
        more = f'<p class="more"><a href="{escape(page.url)}">{more} more →</a></p>' if more > 0 else ""
        out.append(f"<h3>{page_link(page)}</h3>{render_markdown(docs, shown)}{more}")
    more = f"All {len(pages)} days" if len(pages) > WORKLOG_DAYS else ""
    return card("Worklog", url(repo, "worklog") + "/", len(pages), "".join(out), more)


def tasks_card(docs, repo, pages):
    """Return the block with the tasks that are not finished, those in work first."""
    def order(page):
        return TASK_ORDER.index(page.status) if page.status in TASK_ORDER else len(TASK_ORDER)

    address = url(repo, "tasks") + "/"
    open_tasks = sorted((page for page in pages if page.status not in FINISHED), key=order)
    rows = [(page_link(page), status_badge(page.status) if page.status else "") for page in open_tasks[:LISTED_ITEMS]]
    body = status_chips(address, pages) + item_list(rows, "No open tasks.")
    more = f"All {len(pages)} tasks" if len(pages) > len(rows) else ""
    return card("Tasks", address, len(pages), body, more)


def questions_card(docs, repo, pages):
    """Return the block with the questions that wait for a decision."""
    address = url(repo, "questions") + "/"
    undecided = [page for page in pages if (page.status or "").replace("_", " ") == UNDECIDED]
    rows = [(page_link(page), "") for page in undecided[:LISTED_ITEMS]]
    body = item_list(rows, "Nothing waits for a decision.")
    more = f"All {len(pages)} questions" if len(pages) > len(rows) else ""
    return card("Questions to decide", address, len(undecided), body, more)


def decisions_card(docs, repo, pages):
    """Return the block with the latest decisions, by their date and then their number."""
    latest = sorted(pages, key=lambda page: (page.fields.get("date", ""), natural(page.stem)), reverse=True)
    rows = [
        (page_link(page), f'<span class="where">{escape(page.fields.get("date", ""))}</span>')
        for page in latest[:LISTED_DECISIONS]
    ]
    more = f"All {len(pages)} decisions" if len(pages) > len(rows) else ""
    return card("Latest decisions", url(repo, "decisions") + "/", len(pages), item_list(rows, ""), more)


CARDS = {
    "architecture": architecture_card, "worklog": worklog_card, "tasks": tasks_card,
    "questions": questions_card, "decisions": decisions_card,
}


def project_cards(docs, repo):
    """Return the blocks of the page of a project, one for each of the known folders it has."""
    cards = []
    for name, make in CARDS.items():
        pages = docs.children(repo, name)[1]
        if pages:
            cards.append(make(docs, repo, pages))
    return f'<div class="cards">{"".join(cards)}</div>' if cards else ""


def folder_view(docs, repo, folder, status=None):
    """Return the page that lists one folder, or only its pages with the given status.

    The page of a project, which lists the docs folder itself, starts with its blocks.
    """
    out = [f'<h1>{escape(folder.split("/")[-1] or repo)}</h1>']
    cards = "" if folder or status else project_cards(docs, repo)
    if cards:
        others = folder_list(docs, repo, folder, skip=CARDS)
        out += [cards, f"<h2>Other folders</h2>{others}" if others else ""]
    else:
        out.append(folder_list(docs, repo, folder))
    pages = docs.children(repo, folder)[1]
    address = url(repo, folder) + ("/" if folder else "")
    out.append(status_chips(address, pages, chosen=status, with_all=True))
    shown = [page for page in pages if not status or page.status == status]
    fields = []
    for page in shown:
        fields += [field for field in page.fields if field not in fields and field != "number"]
    if shown:
        head = "".join(f"<th>{escape(field)}</th>" for field in fields)
        rows = "".join(
            f'<tr><td><a href="{escape(page.url)}">{page_label(page)}</a></td>'
            + "".join(f"<td>{field_value(docs, page, field) if field in page.fields else ''}</td>" for field in fields)
            + "</tr>"
            for page in shown
        )
        out.append(f'<table class="pages"><thead><tr><th>Page</th>{head}</tr></thead><tbody>{rows}</tbody></table>')
    elif not docs.children(repo, folder)[0]:
        out.append('<p class="empty">No Markdown files here.</p>')
    intro = None if status else docs.intro(repo, folder)
    if intro:
        name = escape(posixpath.basename(intro.path))
        if not intro.docs_folder:
            name = f'<a href="{escape(intro.url)}">{name}</a>'
        out.append(
            f'<section class="intro"><p class="intro-name">{name}</p>'
            f"<article>{render_markdown(docs, intro)}</article></section>"
        )
    title = f"{folder} · {repo}" if folder else repo
    return layout(docs, title, crumbs(repo, folder), "".join(out), current=(repo, folder + "/"))


def first_paragraph(page):
    """Return the first paragraph of page as plain text, or "" if it has none."""
    lines, in_code = [], False
    for line in page.body.splitlines():
        line = line.strip()
        if line.startswith(("```", "~~~")):
            in_code = not in_code
        text = line and not in_code and not re.match(r"#|\||>|```|~~~|([-*+]|\d+\.) ", line)
        if text:
            lines.append(line)
        elif lines:
            break
    return plain(" ".join(lines))


def shorten(text, length=BRIEF_LENGTH):
    """Cut text at the end of a word, so that it has at most length letters."""
    return text if len(text) <= length else text[:length].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def count(number, word):
    """Return "1 task" or "3 tasks"."""
    return f"<b>{number}</b> {word if number == 1 else word + 's'}"


def project_brief(docs, repo):
    """Return the block that tells in short what a project is and where it stands."""
    out = [f'<h2><a class="project" href="{escape(url(repo))}">{escape(repo)}</a></h2>']
    # What the project is: the start of its architecture overview, or else of its readme.
    about = ""
    for page in (docs.intro(repo, "architecture"), docs.intro(repo)):
        about = about or (first_paragraph(page) if page else "")
    if about:
        out.append(f'<p class="about">{escape(shorten(about))}</p>')

    def pages(folder):
        return docs.children(repo, folder)[1]

    def stat(folder, text):
        return f'<li><a href="{escape(url(repo, folder))}/">{text}</a></li>'

    stats = []
    if pages("tasks"):
        stats.append(stat("tasks", count(sum(page.status not in FINISHED for page in pages("tasks")), "open task")))
    if pages("questions"):
        undecided = sum((page.status or "").replace("_", " ") == UNDECIDED for page in pages("questions"))
        stats.append(stat("questions", count(undecided, "question") + " to decide"))
    if pages("decisions"):
        stats.append(stat("decisions", count(len(pages("decisions")), "decision")))
    if pages("architecture"):
        stats.append(stat("architecture", count(len(pages("architecture")), "architecture page")))
    if stats:
        out.append(f'<ul class="stats">{"".join(stats)}</ul>')
    if pages("worklog"):
        latest = pages("worklog")[0]
        entries = first_entries(latest.body)
        entry = escape(shorten(plain(entries[0].splitlines()[0]))) if entries else ""
        out.append(f'<p class="latest"><span>Latest work</span> {page_link(latest)} {entry}</p>')
    if len(out) == 1:
        out.append(folder_list(docs, repo, "") or '<p class="empty">No Markdown files here.</p>')
    return f'<section class="card">{"".join(out)}</section>'


def home_view(docs):
    """Return the first page: a brief of every opened project. One project has no such page."""
    briefs = "".join(project_brief(docs, repo) for repo in docs.repos)
    content = f'<h1>Projects</h1><div class="briefs">{briefs}</div>'
    return layout(docs, "Docs", bar("<span>All projects</span>"), content)


def plain(line):
    """Take the Markdown signs out of one line, for the results of a search."""
    line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)  # [text](address) becomes text
    line = re.sub(r"^\s*(#+|[-*+]|>)\s+", "", line)
    line = re.sub(r"[*`]|^\||\|$", "", line.strip())
    return re.sub(r"\s*\|\s*", " · ", line).strip()


def mark_words(line, words):
    """Escape line and mark the words of the search in it."""
    pattern = "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))
    parts = re.split(f"({pattern})", line, flags=re.I) if pattern else [line]
    return "".join(f"<mark>{escape(part)}</mark>" if index % 2 else escape(part) for index, part in enumerate(parts))


def search_view(docs, query):
    """Return the page with the results of a search."""
    words = query.split()
    found = docs.search(query)
    out = [f"<h1>Search</h1><p>{len(found)} pages for “{escape(query)}”</p>" if words else "<h1>Search</h1>"]
    items = []
    for page, line in found:
        line = plain(line)
        if len(line) > 300:
            places = [line.lower().find(word.lower()) for word in words]
            start = max(0, min([place for place in places if place >= 0], default=0) - 100)
            line = ("…" if start else "") + line[start:start + 300] + "…"
        items.append(
            f'<li><a href="{escape(page.url)}">{page_label(page)}</a> '
            f'<span class="where">{escape(page.repo)}/{escape(page.path)}</span>'
            f"<p>{mark_words(line, words)}</p></li>"
        )
    out.append(f'<ul class="results">{"".join(items)}</ul>')
    return layout(docs, f"Search: {query}", bar("<span>Search</span>"), "".join(out), query=query)


def missing_view(docs, path):
    """Return the page for an address that doesn't exist."""
    content = f"<h1>Not found</h1><p>There is nothing at <code>{escape(path)}</code>.</p>"
    return layout(docs, "Not found", bar("<span>Not found</span>"), content)
