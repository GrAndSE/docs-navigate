"""Turn the docs into HTML pages."""
import posixpath
import re
from html import escape
from urllib.parse import quote, urlencode, urlsplit

from markdown_it import MarkdownIt
from markdown_it.token import Token

from docs_navigate.docs import REFERENCE, is_relative, link_path, url

# Raw HTML in a Markdown file is shown as text, so a file can't run scripts.
MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
# A folder in the sidebar is open if it has the current page or at most this many entries.
OPEN_FOLDER_SIZE = 15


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


def render_markdown(docs, page):
    """Return the text of page as HTML."""
    tokens = MARKDOWN.parse(page.body)
    used = {}
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            anchor = slug(tokens[index + 1].content) or "section"
            used[anchor] = used.get(anchor, -1) + 1
            token.attrSet("id", f"{anchor}-{used[anchor]}" if used[anchor] else anchor)
        elif token.type == "inline":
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


def crumbs(repo, path):
    """Return the line of links that leads from the repository to path."""
    parts = path.split("/") if path else []
    out = [f'<a href="{escape(url(repo))}">{escape(repo)}</a>']
    for index, part in enumerate(parts):
        if index == len(parts) - 1:
            out.append(escape(part))
        else:
            address = url(repo, "/".join(parts[:index + 1])) + "/"
            out.append(f'<a href="{escape(address)}">{escape(part)}</a>')
    return f'<nav class="crumbs">{" / ".join(out)}</nav>'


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
            f'<a class="chip{current}" href="{escape(target)}">{status_badge(status)} <b>{count}</b></a>'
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


def layout(docs, title, content, current=None, query=""):
    """Return a whole page: the sidebar with every repository, and content next to it."""
    repos = "".join(
        f'<section><h2><a href="{escape(url(repo))}">{escape(repo)}</a></h2>{tree(docs, repo, "", current)}</section>'
        for repo in docs.repos
    )
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title>"
        '<link rel="stylesheet" href="/_static/style.css"></head><body>'
        '<nav class="sidebar"><a class="brand" href="/">Docs</a>'
        '<form action="/search" role="search">'
        f'<input type="search" name="q" placeholder="Search" aria-label="Search" value="{escape(query)}">'
        f'</form><div id="tree">{repos}</div></nav><main>{content}</main>'
        '<script src="/_static/app.js"></script></body></html>\n'
    )


def page_view(docs, page):
    """Return the page that shows one Markdown file."""
    rows = "".join(
        f"<tr><th>{escape(field)}</th><td>{field_value(docs, page, field)}</td></tr>"
        for field in page.fields if field != "number"
    )
    fields = f'<table class="fields">{rows}</table>' if rows else ""
    body = render_markdown(docs, page)
    if body.startswith("<h1"):  # the fields go under the title
        title, end, rest = body.partition("</h1>")
        body = title + end + fields + rest
    else:
        body = fields + body
    out = [crumbs(page.repo, page.path), f"<article>{body}</article>"]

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
    return layout(docs, f"{title} · {page.repo}", "".join(out), current=page.key)


def folder_list(docs, repo, folder):
    """Return the list of the folders inside folder, with what is in each."""
    items = []
    for name in docs.children(repo, folder)[0]:
        path = f"{folder}/{name}" if folder else name
        pages = docs.below(repo, path)
        address = url(repo, path) + "/"
        items.append(
            f'<li><a class="folder" href="{escape(address)}">{escape(name)}</a> '
            f'<span class="count">{len(pages)}</span>{status_chips(address, pages)}</li>'
        )
    return f'<ul class="folders">{"".join(items)}</ul>' if items else ""


def folder_view(docs, repo, folder, status=None):
    """Return the page that lists one folder, or only its pages with the given status."""
    out = [crumbs(repo, folder), f"<h1>{escape(folder.split('/')[-1] or repo)}</h1>", folder_list(docs, repo, folder)]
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
    return layout(docs, title, "".join(out), current=(repo, folder + "/"))


def home_view(docs):
    """Return the first page: every opened repository with its folders."""
    out = ["<h1>Docs</h1>"]
    for repo in docs.repos:
        out.append(f'<h2><a href="{escape(url(repo))}">{escape(repo)}</a></h2>')
        out.append(folder_list(docs, repo, "") or '<p class="empty">No folders.</p>')
    return layout(docs, "Docs", "".join(out))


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
    return layout(docs, f"Search: {query}", "".join(out), query=query)


def missing_view(docs, path):
    """Return the page for an address that doesn't exist."""
    content = f"<h1>Not found</h1><p>There is nothing at <code>{escape(path)}</code>.</p>"
    return layout(docs, "Not found", content)
