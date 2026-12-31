"""Read the docs folders of the opened repositories.

Nothing is cached: the files are read again for every request, so the pages
always show what is on disk.
"""
import posixpath
import re
from urllib.parse import quote, unquote, urlsplit

# Item numbers and the folders their files are in: T-1 is tasks/T-1.md.
ITEM_FOLDERS = {"T": "tasks", "D": "decisions", "Q": "questions"}
# These folders are listed first, in this order. The rest follow by name.
FOLDER_ORDER = ["architecture", "tasks", "decisions", "questions", "worklog"]
# A page with one of these names introduces its folder: it is listed first, and the
# page of the folder shows it. If a folder has several, the first of these names wins.
INTRO_PAGES = [
    "readme", "index", "overview", "about", "introduction", "intro", "home", "summary", "getting-started",
]

# T-1, D-2 or Q-3, or with the name of another repository in front: engine/T-1.
REFERENCE = re.compile(r"(?<![\w/.-])(?:(\w[\w.-]*)/)?([TDQ]-[1-9]\d*)(?![\w-])")
FRONT_MATTER = re.compile(r"---\n(.*?)\n---(?:\n|$)(.*)", re.S)
MARKDOWN_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def read_front_matter(text):
    """Split text into the fields between the two "---" lines and the rest."""
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    fields = {}
    for line in filter(str.strip, match[1].splitlines()):
        key, colon, value = line.partition(":")
        if not colon:
            return {}, text  # not a list of fields, so show the file as it is
        fields[key.strip()] = value.strip()
    return fields, match[2]


def natural(text):
    """Sort key that puts T-2 before T-10."""
    parts = filter(None, re.split(r"(\d+)", text.lower()))
    return [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in parts]


def intro_rank(stem):
    """Return the place of a file name in INTRO_PAGES, or None if it is not one of them."""
    name = re.sub(r"[\s_]+", "-", stem.lower())
    return INTRO_PAGES.index(name) if name in INTRO_PAGES else None


def sort_pages(pages):
    """Order the pages of one folder: days newest first, the rest by name and number."""
    if pages and all(DATE.fullmatch(page.stem) for page in pages):
        return sorted(pages, key=lambda page: page.stem, reverse=True)
    return sorted(pages, key=lambda page: (
        intro_rank(page.stem) is None, intro_rank(page.stem) or 0, natural(page.stem)
    ))


def sort_folders(names):
    """Order folder names: the known ones first, then the rest by name."""
    return sorted(names, key=lambda name: (
        FOLDER_ORDER.index(name) if name in FOLDER_ORDER else len(FOLDER_ORDER), natural(name)
    ))


def is_relative(href):
    """Tell whether a link points to a file next to the page, not to a site or an anchor."""
    parts = urlsplit(href)
    return bool(parts.path) and not (parts.scheme or parts.netloc or parts.path.startswith("/"))


def link_path(page, href):
    """Return the path inside the docs folder that a relative link on page points to.

    Returns None for other links and for links that leave the docs folder.
    """
    if not is_relative(href):
        return None
    path = posixpath.normpath(posixpath.join(page.folder, unquote(urlsplit(href).path)))
    if page.docs_folder:  # the page is next to the docs folder, so only links into it can be followed
        if path != page.docs_folder and not path.startswith(page.docs_folder + "/"):
            return None
        path = path[len(page.docs_folder) + 1:] or "."
    if path == ".":
        return ""
    return None if path == ".." or path.startswith("../") else path


def url(repo, path=""):
    """Return the address of a page or folder in the app."""
    return f"/{quote(repo)}/{quote(path)}"


class Page:
    """One Markdown file.

    docs_folder is set only for the readme of a repository, which is next to the
    docs folder and not in it: it is the name of that folder, and path is the
    name of the file.
    """

    def __init__(self, repo, path, text, docs_folder=None):
        self.repo, self.path, self.text, self.docs_folder = repo, path, text, docs_folder
        self.key = (repo, path)
        self.folder = posixpath.dirname(path)
        self.stem = posixpath.splitext(posixpath.basename(path))[0]
        self.fields, self.body = read_front_matter(text)
        heading = re.search(r"^# +(.+?)[ #]*$", self.body, re.M)
        self.title = heading[1] if heading else self.stem
        self.status = self.fields.get("status")
        self.url = url(repo) if docs_folder else url(repo, path)


class Docs:
    """The pages of all opened repositories. repos is {name: path of the docs folder}."""

    def __init__(self, repos):
        self.repos = repos
        self.pages = {}
        self._backlinks = None
        for name, root in repos.items():
            for file in sorted(root.rglob("*.md")):
                parts = file.relative_to(root).parts
                if any(part.startswith(".") for part in parts) or not file.is_file():
                    continue
                try:
                    text = file.read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    continue
                page = Page(name, "/".join(parts), text)
                self.pages[page.key] = page

    def below(self, repo, folder=""):
        """Return all pages of repo in folder and in the folders inside it."""
        prefix = folder + "/" if folder else ""
        return [
            page for page in self.pages.values()
            if page.repo == repo and page.path.startswith(prefix)
        ]

    def children(self, repo, folder=""):
        """Return the names of the folders and the pages directly in folder, in order."""
        depth = len(folder.split("/")) if folder else 0
        folders, pages = set(), []
        for page in self.below(repo, folder):
            parts = page.path.split("/")
            if len(parts) == depth + 1:
                pages.append(page)
            else:
                folders.add(parts[depth])
        return sort_folders(folders), sort_pages(pages)

    def intro(self, repo, folder=""):
        """Return the page that introduces folder, such as its readme or overview, or None.

        For the docs folder itself, the readme of the repository next to it is
        used if the folder has none of its own.
        """
        pages = [page for page in self.children(repo, folder)[1] if intro_rank(page.stem) is not None]
        if pages:
            return min(pages, key=lambda page: intro_rank(page.stem))
        root = self.repos[repo]
        if folder or root.name.lower() != "docs":
            return None
        files = [file for file in root.parent.glob("*.md") if intro_rank(file.stem) is not None and file.is_file()]
        for file in sorted(files, key=lambda file: (intro_rank(file.stem), file.name)):
            try:
                return Page(repo, file.name, file.read_text(encoding="utf-8-sig", errors="replace"), root.name)
            except OSError:
                continue
        return None

    def find(self, repo, prefix, number):
        """Return the page that a reference points to, or None.

        number is T-1, D-1 or Q-1. prefix is the repository named in front of it,
        or None for an item of repo itself.
        """
        return self.pages.get((prefix or repo, f"{ITEM_FOLDERS[number[0]]}/{number}.md"))

    def targets(self, page):
        """Return the keys of the pages that page refers to or links to."""
        found = set()
        for match in REFERENCE.finditer(page.text):
            target = self.find(page.repo, match[1], match[2])
            if target:
                found.add(target.key)
        for match in MARKDOWN_LINK.finditer(page.body):
            found.add((page.repo, link_path(page, match[1])))
        return (found & self.pages.keys()) - {page.key}

    def backlinks(self, page):
        """Return the pages that refer to page or link to it."""
        if self._backlinks is None:
            self._backlinks = {}
            for other in self.pages.values():
                for key in self.targets(other):
                    self._backlinks.setdefault(key, []).append(other)
        found = self._backlinks.get(page.key, [])
        return sorted(found, key=lambda other: (other.repo != page.repo, other.repo, natural(other.path)))

    def search(self, query):
        """Return (page, line) for the pages that have every word of query.

        Pages with a word in their name or title come first. line is the first
        line of the page with one of the words, or "".
        """
        words = query.lower().split()
        found = []
        for page in self.pages.values():
            name = f"{page.repo}/{page.path} {page.title}".lower()
            text = page.text.lower()
            if not words or not all(word in name or word in text for word in words):
                continue
            lines = (line.strip() for line in page.body.splitlines())
            line = next((line for line in lines if any(word in line.lower() for word in words)), "")
            in_name = sum(word in name for word in words)
            found.append(((-in_name, page.repo, natural(page.path)), page, line))
        return [(page, line) for _, page, line in sorted(found, key=lambda item: item[0])]
