# More Sort

Sort a folder of videos fast: watch them in a grid, then **Keep** or **Delete** each one.

- Pick a folder (subfolders included); videos show 2×2, 3×3, 3×4 or 3×5, with Previous / Next.
- **Keep** moves a video to `keep/` inside the chosen folder (skipped next time). **Delete** moves it to the Trash.
- Click a file name to show it in Finder. Play / pause all; videos start at 50% volume.
- Remembers the last folder and asks whether to reuse it.

macOS only (uses Finder for Trash and the folder picker). Python 3, standard library only.

## Run

```
python3 server.py [folder]
```

Or install the Mac app (no terminal needed; quits itself ~2 min after the last tab closes, or via **Quit**):

```
./install_app.sh
```

## Test

```
python3 test_server.py
```
