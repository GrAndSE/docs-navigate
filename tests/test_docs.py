from docs_navigate.docs import REFERENCE, Docs, link_path, natural, read_front_matter


def test_front_matter_is_split_from_the_text():
    fields, body = read_front_matter("---\nnumber: T-1\nblocked by: [T-2, T-3]\n\n---\n# Title\n")
    assert fields == {"number": "T-1", "blocked by": "[T-2, T-3]"}
    assert body == "# Title\n"


def test_file_without_fields_is_kept_whole():
    assert read_front_matter("# Title\n") == ({}, "# Title\n")
    text = "---\njust a line\n---\ntext\n"
    assert read_front_matter(text) == ({}, text)


def test_references_are_found_only_as_whole_items():
    text = "T-1, (D-2), engine/Q-3. GPT-4 T-0 T-1a tasks/T-5.md ../T-6 x-T-7"
    found = [(match[1], match[2]) for match in REFERENCE.finditer(text)]
    assert found == [(None, "T-1"), (None, "D-2"), ("engine", "Q-3"), ("tasks", "T-5")]


def test_natural_order_counts_numbers():
    assert sorted(["T-10", "T-2", "T-1"], key=natural) == ["T-1", "T-2", "T-10"]


def test_pages_are_read_with_title_and_status(docs):
    page = docs.pages["game", "tasks/T-2.md"]
    assert (page.title, page.status, page.stem, page.folder) == ("Second task", "blocked", "T-2", "tasks")
    assert page.url == "/game/tasks/T-2.md"
    assert docs.pages["engine", "tasks/T-1.md"].body.endswith("Додати вітрила.\n")


def test_hidden_folders_and_files_outside_docs_are_not_read(docs):
    assert not [key for key in docs.pages if "hidden" in key[1] or "README" in key[1]]


def test_folders_and_pages_are_in_order(docs):
    folders, pages = docs.children("game")
    assert folders == ["architecture", "tasks", "decisions", "questions", "worklog"]
    assert pages == []
    assert [page.stem for page in docs.children("game", "tasks")[1]] == ["T-1", "T-2", "T-10"]
    assert [page.stem for page in docs.children("game", "worklog")[1]] == ["2026-01-02", "2026-01-01"]
    assert [page.stem for page in docs.children("game", "architecture")[1]] == ["overview", "combat"]


def test_reference_is_found_in_its_own_or_a_named_repository(docs):
    assert docs.find("game", None, "T-1").title == "First task"
    assert docs.find("game", "engine", "T-1").title == "Engine task"
    assert docs.find("engine", None, "T-1").title == "Engine task"
    assert docs.find("game", None, "T-9") is None


def test_relative_links_are_resolved_inside_the_docs_folder(docs):
    page = docs.pages["game", "architecture/overview.md"]
    assert link_path(page, "combat.md#calls") == "architecture/combat.md"
    assert link_path(page, "../decisions/D-1.md") == "decisions/D-1.md"
    assert link_path(page, "..") == ""
    assert link_path(page, "../../README.md") is None
    assert link_path(page, "https://example.com/a.md") is None
    assert link_path(page, "#concept") is None
    assert link_path(page, "/etc/passwd") is None


def test_backlinks_come_from_fields_text_links_and_other_repositories(docs):
    def backlinks(repo, path):
        return [f"{page.repo}/{page.path}" for page in docs.backlinks(docs.pages[repo, path])]

    assert backlinks("game", "tasks/T-1.md") == [
        "game/architecture/overview.md",  # a mention in code counts too
        "game/tasks/T-2.md", "game/worklog/2026-01-01.md", "game/worklog/2026-01-02.md",
    ]
    assert backlinks("engine", "tasks/T-1.md") == ["game/architecture/overview.md", "game/tasks/T-2.md"]
    assert backlinks("game", "architecture/combat.md") == ["game/architecture/overview.md"]
    assert backlinks("game", "tasks/T-10.md") == []


def test_search_needs_every_word_and_puts_titles_first(docs):
    assert [page.stem for page, _ in docs.search("LONGSHIP")] == ["T-1", "T-2"]
    assert docs.search("longship fjord")[0][1] == "Sail the **longship** to the <b>fjord</b>."
    assert [page.stem for page, _ in docs.search("task")][:1] == ["T-1"]
    assert [page.repo for page, _ in docs.search("вітрила")] == ["engine"]
    assert docs.search("") == [] and docs.search("no-such-word") == []


def test_docs_are_read_again_each_time(repos):
    assert Docs(repos).pages["game", "tasks/T-1.md"].status == "done"
    file = repos["game"] / "tasks" / "T-1.md"
    file.write_text(file.read_text(encoding="utf-8").replace("done", "in review"), encoding="utf-8")
    assert Docs(repos).pages["game", "tasks/T-1.md"].status == "in review"


def test_windows_line_ends_and_byte_order_mark_are_read(tmp_path):
    root = tmp_path / "docs"
    (root / "tasks").mkdir(parents=True)
    (root / "tasks" / "T-1.md").write_bytes(b"\xef\xbb\xbf---\r\nnumber: T-1\r\nstatus: todo\r\n---\r\n# Title\r\n")
    page = Docs({"repo": root}).pages["repo", "tasks/T-1.md"]
    assert (page.status, page.title) == ("todo", "Title")
