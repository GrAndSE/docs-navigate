import pytest

from docs_navigate.docs import Docs

FILES = {
    "game/docs/architecture/overview.md": (
        "# Overview\n\n"
        "The rules are in [combat](combat.md#calls) and decided in [D-1](../decisions/D-1.md).\n"
        "Open work: T-2 and engine/T-1. Not opened: other/T-1. Not there: T-9.\n\n"
        "| Part | Item |\n| --- | --- |\n| map | Q-1 |\n\n"
        "Written as `T-1` in code. A path such as tasks/T-1.md stays text.\n\n"
        "![map](images/map.png) [readme](../../README.md) [gone](gone.md) [site](https://example.com/T-1)\n\n"
        "<script>alert(1)</script>\n"
    ),
    "game/docs/architecture/combat.md": "# Combat\n\n## Calls\n\n## Calls\n\nSee the [overview](overview.md).\n",
    "game/docs/architecture/images/map.png": "not really a picture",
    "game/docs/tasks/T-1.md": (
        "---\nnumber: T-1\nstatus: done\nblocked by: []\nblocks: [T-2]\ndecisions: [D-1]\nquestions: []\n---\n"
        "# First task\n\n## Description\nBuild the longship.\n"
    ),
    "game/docs/tasks/T-2.md": (
        "---\nnumber: T-2\nstatus: blocked\nblocked by: [T-1, engine/T-1]\nblocks: []\ndecisions: []\n"
        "questions: [Q-1]\n---\n# Second task\n\n## Description\nSail the **longship** to the <b>fjord</b>.\n"
    ),
    "game/docs/tasks/T-10.md": (
        "---\nnumber: T-10\nstatus: todo\nblocked by: []\nblocks: []\ndecisions: []\nquestions: []\n---\n"
        "# Tenth task\n\n## Description\nComes after T-2 in every list.\n"
    ),
    "game/docs/decisions/D-1.md": (
        "---\nnumber: D-1\ndate: 2026-01-02\nrelated to: [Q-1]\n---\n# Ships first\n\n## Decision\nYes.\n"
    ),
    "game/docs/questions/Q-1.md": "---\nnumber: Q-1\nstatus: need_to_decide\n---\n# Which sea?\n\n## Question\nNorth?\n",
    "game/docs/worklog/2026-01-01.md": "# 2026-01-01\n\n- Started T-1.\n",
    "game/docs/worklog/2026-01-02.md": "# 2026-01-02\n\n- Finished T-1 and wrote D-1.\n",
    "game/docs/.hidden/secret.md": "# Secret\n",
    "game/README.md": (
        "# The game\n\nStart with the [overview](docs/architecture/overview.md) or [the tasks](docs/tasks/).\n"
        "T-2 is next. The check is in [scripts](scripts/check.py).\n"
    ),
    "game/CONTRIBUTING.md": "# Not shown\n",
    "engine/README.md": "# The engine repository\n",
    "engine/docs/about.md": "# About the engine docs\n\nThe first task is T-1.\n",
    "game/secret.txt": "outside the docs folder",
    "engine/docs/tasks/T-1.md": (
        "---\nnumber: T-1\nstatus: in progress\nblocked by: []\nblocks: []\ndecisions: []\nquestions: []\n---\n"
        "# Engine task\n\n## Description\nДодати вітрила.\n"
    ),
}


@pytest.fixture
def repos(tmp_path):
    """Two small repositories on disk: {name: path of the docs folder}."""
    for name, text in FILES.items():
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    return {"game": tmp_path / "game" / "docs", "engine": tmp_path / "engine" / "docs"}


@pytest.fixture
def docs(repos):
    return Docs(repos)
