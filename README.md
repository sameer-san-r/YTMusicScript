# YTMusicScript

A Python script using `ytmusicapi` to classify liked YouTube Music tracks into configured playlists. `src/classification.json` stores classification progress.

## Requirements and authentication

Install Python, then install the direct dependency:

```powershell
python -m pip install -r requirements.txt
```

Create a local `browser.json` authentication file using the `ytmusicapi` setup instructions. Keep authentication data private; `browser.json`, `temp.txt`, and common authentication/session files are excluded by `.gitignore`.

## Run

From the `src` directory, run:

```powershell
python main.py
```

Playlist IDs, authentication path, and progress file are configured near the top of `main.py`.
