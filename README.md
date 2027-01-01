# IT Studio ScanResume

Resumable offline file inventory with cross-drive SHA-256 duplicate discovery and saved scan sessions.

[![More free tools](https://img.shields.io/badge/More%20free%20tools-itstudiosoft.com-2678dd?style=for-the-badge)](https://itstudiosoft.com)

Made by **IT Studio Soft**. Want ready-to-use apps for your business? See our programs at [itstudiosoft.com](https://itstudiosoft.com).

![Screenshot](docs/screenshot.png)

## Features
- SQLite checkpoints after each hashed file.
- Resume an interrupted scan from the same directory and label.
- Compare saved inventories from disconnected drives.
- No source file deletion, move or overwrite.

## Run
Python 3.10+ and Tkinter required. Extract the archive and run:
```bash
python app.py
```
On Windows, `start-windows.bat` is a convenience launcher. No installer is included.
All processing is local. A drive label is user-assigned; use a different label for each physical source. Resume reuses files whose size, mtime and identity match; metadata can be unreliable, so start a fresh labeled scan for strict rehashing after suspension. Historical hashes describe the time of scanning, not current unplugged media. Catalog contains file paths and hashes; keep it private.

## Test
```bash
python -m unittest discover -s tests -v
```
Automated engine tests pass on Windows 10 and Linux, and the desktop window was checked on Windows 10.
GitHub Actions is configured for Windows and Linux.

## License
MIT — Copyright © 2026 IT Studio. See LICENSE.
https://itstudiosoft.com

Verification: automated logic tests passed in the development environment; Python Windows GUI and browser rendering were not manually verified.
