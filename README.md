# docs-navigate

A small app for browsing the `docs` folder of one or more repositories. It runs on macOS, Linux and Windows, and shows the docs in your browser. It only reads the files and never changes them.

- **Sidebar** with every folder and page, with the status of tasks and questions.
- **Markdown pages** with tables, and the fields at the top of a file shown as a table.
- **Links between items.** `T-1`, `D-2` and `Q-3` become links wherever they appear. So does `engine/T-1`, if a repository named `engine` is open too.
- **Referred to by.** Every page lists the pages that mention it.
- **Folder pages** list the items with their fields, and can show one status only.
- **Search** over all open repositories.

The pages are read from disk each time, so reload the browser to see an edit.

## Install

You need Python 3.9 or newer.

```
pip install git+https://github.com/GrAndSE/docs-navigate
```

## Use

Give it the repositories to open. Each one is a folder with a `docs` folder inside, or a docs folder itself.

```
docs-navigate path/to/my-game path/to/engine
```

The browser opens at `http://127.0.0.1:8765/`. Press Ctrl+C in the terminal to stop the app. Without a path it opens the current folder.

If the `docs-navigate` command isn't found, run it as `python -m docs_navigate` on macOS and Linux, or `py -m docs_navigate` on Windows.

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

Raw HTML inside a Markdown file is shown as text.

## Development

```
pip install -e ".[test]"
python -m pytest
```
