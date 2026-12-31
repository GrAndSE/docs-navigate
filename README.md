# docs-navigate

A small app for browsing the `docs` folder of one or more repositories. It runs on macOS, Linux and Windows, and shows the docs in your browser. It only reads the files and never changes them.

- **Sidebar** with every folder and page, with the status of tasks and questions. It stays in place while you move between pages, and remembers which folders you folded.
- **Markdown pages** with tables, and the fields at the top of a file shown as a table.
- **Links between items.** `T-1`, `D-2` and `Q-3` become links wherever they appear. So does `engine/T-1`, if a repository named `engine` is open too.
- **Referred to by.** Every page lists the pages that mention it.
- **Folder pages** list the items with their fields, and can show one status only. Under the list they show the page that introduces the folder, such as its readme or overview.
- **Project page** for each repository: the structure of the architecture, the latest days of the worklog, the open tasks, the questions that wait for a decision, and the latest decisions.
- **Overview** of all projects, when more than one repository is open: what each one is, how many tasks and questions are open, and the latest work. With one repository the app opens its project page straight away.
- **Search** over all open repositories.
- **Light and dark theme.** The app follows your system, and the button at the top of the sidebar switches to the other one and remembers it.
- **To top.** A long page ends with a button that goes back to its top, and the sidebar gets a floating one once it is scrolled down.

The pages are read from disk each time, so reload the browser to see an edit.

## Install

You need Python 3.9 or newer.

```
pip install git+https://github.com/GrAndSE/docs-navigate
```

If pip refuses to install outside a virtual environment, or the `docs-navigate` command isn't found afterwards, use a clone as described below.

### From a clone

Install it into a virtual environment inside the clone. On macOS and Linux:

```
cd docs-navigate
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/docs-navigate path/to/my-game path/to/engine
```

On Windows:

```
cd docs-navigate
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\docs-navigate path\to\my-game path\to\engine
```

The app then runs straight from the clone, so `git pull` is enough to update it.

## Use

Give it the repositories to open. Each one is a folder with a `docs` folder inside, or a docs folder itself.

```
docs-navigate path/to/my-game path/to/engine
```

The browser opens at `http://127.0.0.1:8765/`. Press Ctrl+C in the terminal to stop the app. Without a path it opens the current folder.

| Option | What it does |
| --- | --- |
| `name=path` | Opens the repository under another name. Use it when the folder is not named the way other repositories refer to it, for example `engine=path/to/engine-checkout`. |
| `--port 9000` | Uses another port. If the default port is taken, a free one is chosen. |
| `--no-browser` | Doesn't open the browser. |
| `--host 0.0.0.0` | Lets other computers on your network open the docs. By default only this computer can. |

## What it expects

Any folder of Markdown files works. These parts of the layout get extra care:

- Items are in `tasks`, `decisions` and `questions`, one file per item, named after its number: `tasks/T-1.md`, `decisions/D-1.md`, `questions/Q-1.md`.
- A file can start with fields between two `---` lines. `status` is shown as a badge, and item numbers in the other fields become links.

  ```
  ---
  number: T-2
  status: blocked
  blocked by: [T-1]
  ---
  # Title of the task
  ```

- Pages named with a date, such as `worklog/2026-12-31.md`, are listed newest first.
- A page that introduces its folder is listed first and shown on the page of the folder. These names count, in any case, and the first one found wins: `readme`, `index`, `overview`, `about`, `introduction`, `intro`, `home`, `summary`, `getting-started`.
- The page of a repository has a block for each of the folders `architecture`, `worklog`, `tasks`, `questions` and `decisions` that it finds. A task counts as open unless its status is `done`, and a question waits for a decision while its status is `need_to_decide`.
- In the overview of all projects, the text about a project is the first paragraph of the page that introduces its `architecture` folder. If there is none, it is the first paragraph of the page shown on the project page.
- Under the blocks, the page of a repository shows such a page from the `docs` folder. If there is none, it shows the one next to the `docs` folder, usually the `README.md` of the repository. Links from it lead into the app only if they point into `docs`.

Raw HTML inside a Markdown file is shown as text.

## Development

```
pip install -e ".[test]"
python -m pytest
```
