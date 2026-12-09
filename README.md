# Video Sorter

<img src="icon/icon_1024.png" width="96" align="right" alt="App icon">

Sort through a folder of videos quickly. Watch several at once in a grid, then **Keep**, **Keep & Rename** or **Delete** each one.

Video Sorter runs on your Mac as a small local web app: a Python server (standard library only, no dependencies) and a single page in your browser. It installs as a Mac app called **More Sort**, so you can start it without a terminal.

## Features

- **Pick a folder** with the normal Mac folder picker. Videos in all subfolders are included.
- **Grid layouts:** 1 big + 6 (default), 2 × 2, 2 × 3, 3 × 3, 3 × 4 or 3 × 5 (rows × columns), with **Previous / Next** to page through.
- **Keep** moves a video into a `keep` folder inside the chosen folder. Videos in `keep` are skipped next time, so you never review the same video twice. Name clashes are saved as `name (2).mp4`; nothing is overwritten.
- **Keep & Rename** asks for a new name first, then keeps the video under that name. The extension is kept automatically.
- **Delete** moves a video to the **Trash**, so it can still be restored with Put Back.
- Kept and deleted videos **gray out in place**, so the grid doesn't jump around while you work.
- **Click a file name** to show the file in Finder.
- **Play / pause all** for the videos on screen. Videos start at 50% volume.
- **1 big + 6** (the default layout) shows one big video with 6 smaller ones in two columns on the right. Click ⤢ on a small one to swap it into the big spot.
- **⤢ Focus** in the other layouts makes one video big on the left and moves the rest to a column on the right, still playing. Click ⤢ again or press Esc to go back to the grid.
- **Remembers the last folder** and asks whether to reuse it when you start again.
- **Stops by itself** about 2 minutes after the last tab is closed, or right away with **Quit**.

Supported files: `.mp4`, `.m4v`, `.mov`, `.webm`, `.mkv`, `.avi`, `.ogv`. Whether a file plays depends on your browser; `.mkv` and `.avi` often don't. Files that won't play can still be kept, deleted or shown in Finder.

## Requirements

- macOS. It uses Finder for the Trash and the folder picker.
- Python 3.8 or newer.
- Any modern browser.

## Install

```sh
git clone https://github.com/chaotic-joy/video-sorter.git
cd video-sorter
./install_app.sh
```

This creates `/Applications/More Sort.app`. Open it from Launchpad, Spotlight or the Dock. The app runs the code from the folder you cloned into, so keep that folder where it is. If you move it, run `./install_app.sh` again.

The first time you pick a folder or delete a video, macOS asks whether More Sort may control **System Events** and **Finder**. Allow both.

### Or run it directly

```sh
python3 server.py            # then use "Choose folder…" in the page
python3 server.py ~/Movies   # or start with a folder already open
```

The page opens at `http://127.0.0.1:47823`. If that port is taken, a free one is picked and printed.

## How to use

1. Click **Choose folder…**, or click **Use this folder** to reopen the last one.
2. Watch the videos on screen. Use **Play / pause all** to start them together.
3. Click **Keep**, **Keep & Rename** or **Delete** under each video.
4. Click **Next ▶** for the next set.

## Privacy and safety

- Everything stays on your Mac. The server only listens on `127.0.0.1`, so other computers can't reach it.
- Every request needs a random token that only the page knows, so other websites open in your browser can't use the server to move or delete your files.
- Only video files inside the chosen folder can be played, kept or deleted.
- Nothing is permanently deleted. Deleted videos go to the Trash.

## Project layout

| File | What it is |
|---|---|
| `server.py` | The server and the page (HTML/CSS/JS are inside it) |
| `test_server.py` | Self-check: run `python3 test_server.py` and it prints `ok` |
| `install_app.sh` | Builds `/Applications/More Sort.app` |
| `icon/` | Draws the app icon (`draw_icon.swift`) and installs it (`make_icon.sh`) |

The app writes `server.log` (errors) and `last_folder.txt` (the remembered folder) next to `server.py`. Both are git-ignored.

## Troubleshooting

- **The app does nothing when clicked:** check `server.log` in the project folder.
- **Delete or Choose folder fails:** allow More Sort under System Settings → Privacy & Security → Automation.
- **The tab says More Sort has stopped:** it shut down after the tab sat closed or idle. Open the app again.

## License

[MIT](LICENSE)
