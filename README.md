# Page Studio • Kali Linux
Run from a regular user terminal. Use your GitHub account with access to this private repo. For HTTPS cloning use GitHub CLI authentication or a personal access token at the password prompt.

```bash
sudo apt update
sudo apt install -y git python3-venv chromium
git clone https://github.com/wbuilder35-dev/page-studio.git
cd page-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio.py
```

Next time run `.venv/bin/python studio.py` from the project folder.
Run `.venv/bin/python -m unittest -q` to exercise a simulated URL import and edit session.

1. Choose 1 for public HTTPS HTML or 2 for a JavaScript site. Mode 2 runs system Chromium headlessly in a fresh session. Use only trusted sites you own or have permission to import. Do not run as root.
2. Enter the URL. Select an edit type, filter the numbered results and choose an element.
3. Choose 8 to save a new HTML file in the current folder. Existing files are protected. Export before quitting. Export clears undo history. Option 3 reopens an export.

This creates one static page. Images, fonts and styles may still rely on the live site. Links can open the original site. Scripts and forms are removed. Review exports before sharing. Lazy content, interactions and dynamic styles may differ. No credentials, backend, server or publishing required. Set NO_COLOR=1 to disable colour.
