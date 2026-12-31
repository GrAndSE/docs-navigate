import threading
import urllib.error
import urllib.request

import pytest

from docs_navigate.docs import Docs
from docs_navigate.server import find_repos, respond, start


def get(repos, target):
    status, headers, body = respond(Docs(repos), target)
    return status, headers, body.decode("utf-8", "replace")


def test_home_shows_every_project(repos):
    status, _, html = get(repos, "/")
    main = html.split("<main>")[1]
    assert status == 200 and '<a class="project" href="/game/">game</a>' in main
    assert '<a class="project" href="/engine/">engine</a>' in main


def test_home_of_a_single_repository_goes_to_it(repos):
    assert get({"game": repos["game"]}, "/")[:2] == (302, {"Location": "/game/"})


def test_pages_and_folders_are_served(repos):
    assert "<h1 id=\"first-task\">First task</h1>" in get(repos, "/game/tasks/T-1.md")[2]
    assert get(repos, "/game/tasks")[:2] == (302, {"Location": "/game/tasks/"})
    assert "Tenth task" in get(repos, "/game/tasks/")[2]
    assert get(repos, "/game/tasks/?status=todo")[2].count("<tr><td>") == 1
    assert get(repos, "/game/")[0] == 200
    assert "Engine task" in get(repos, "/search?q=engine+task")[2]


def test_other_files_of_the_docs_are_served_as_they_are(repos):
    status, headers, body = get(repos, "/game/architecture/images/map.png")
    assert (status, headers["Content-Type"], body) == (200, "image/png", "not really a picture")
    assert headers["Content-Security-Policy"].endswith("script-src 'none'")
    status, headers, _ = get(repos, "/_static/style.css")
    assert (status, headers["Content-Type"]) == (200, "text/css; charset=utf-8")
    for script in ("app.js", "theme.js"):
        status, headers, _ = get(repos, f"/_static/{script}")
        assert (status, headers["Content-Type"]) == (200, "text/javascript; charset=utf-8")


def test_pages_load_the_script_that_keeps_the_sidebar(repos):
    html = get(repos, "/game/tasks/T-1.md")[2]
    assert '<script src="/_static/app.js"></script>' in html
    assert html.index('<div id="tree">') < html.index("</nav>") < html.index("<main>")


@pytest.mark.parametrize("target", [
    "/nothing/", "/game/tasks/T-99.md", "/game/../secret.txt", "/game/%2e%2e/secret.txt",
    "/game/..%2fsecret.txt", "/game/tasks/..%5c..%5c..%5csecret.txt", "/game/.hidden/secret.md",
    "/_static/../server.py", "/_static/nothing.css",
])
def test_nothing_outside_the_docs_is_served(repos, target):
    status, _, html = get(repos, target)
    assert status == 404 and "outside the docs folder" not in html and "Secret" not in html


def test_repositories_are_found_from_the_command_line(repos, tmp_path, monkeypatch):
    game = tmp_path / "game"
    assert find_repos([str(game)]) == {"game": game / "docs"}
    assert find_repos([str(game / "docs")]) == {"game": game / "docs"}
    assert find_repos([f"saga={game}", str(tmp_path / "engine")]) == {
        "saga": game / "docs", "engine": tmp_path / "engine" / "docs",
    }
    monkeypatch.chdir(game)
    assert find_repos([]) == {"game": game / "docs"}
    with pytest.raises(SystemExit):
        find_repos([str(game), str(game)])
    with pytest.raises(SystemExit):
        find_repos([str(tmp_path / "nothing")])


def test_server_answers_only_requests_for_this_computer(repos):
    server = start(repos, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_address[1]}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{address}/game/tasks/T-1.md") as answer:
            assert answer.status == 200 and "First task" in answer.read().decode("utf-8")
            assert answer.headers["Content-Type"] == "text/html; charset=utf-8"
            assert answer.headers["Content-Security-Policy"].endswith("script-src 'self'")
        with opener.open(f"{address}/game/architecture/images/map.png") as answer:
            assert answer.headers.get_all("Content-Security-Policy") == [
                "default-src 'self'; img-src * data:; script-src 'none'"
            ]
        request = urllib.request.Request(f"{address}/", headers={"Host": "evil.example"})
        with pytest.raises(urllib.error.HTTPError) as error:
            opener.open(request)
        assert error.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
