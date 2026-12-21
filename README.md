# Page Studio • Visual editor for Kali
Start from a regular Kali terminal. The editor opens in your browser on a temporary loopback address. Keep the terminal open until you finish saving. No extension or cloud account is needed after cloning.

```bash
sudo apt update
sudo apt install -y git python3-venv chromium
git clone --branch visual-studio https://github.com/wbuilder35-dev/page-studio.git
cd page-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python visual.py
```

For an existing clone, run `git fetch origin`, then `git switch visual-studio` and `.venv/bin/python visual.py`. If the browser does not open, copy the printed local URL. The original text editor remains available through studio.py.

## Make a sister page

1. Paste your public HTTPS page URL and click Import page. Render JS uses headless system Chromium. Turn it off for plain HTML if Chromium is unavailable.
2. Click an element, edit the inspector and apply. Select Parent to move or duplicate a whole section. Use HTML for nested text and CSS. Switch widths to check the layout.
3. Set a new page title. Review navigation, contact details, branding and images. Uploaded PNG, JPEG and WebP images are embedded.
4. Save HTML to resume with Open HTML. Export ZIP includes index.html and a short readme. Save before closing or refreshing. Ctrl+C stops the server.

Only import your own trusted public pages. The browser renderer runs the site's scripts during capture. The editing frame blocks scripts and form submission. The output is a single static page. It still requests external styles, fonts and images and links may open the original website. Review all assets and destinations before publishing. Dynamic interactions, forms, authentication, backend services and multi-page crawling are outside this version.

Run `.venv/bin/python -m unittest -q` to test the CLI and local API with mock site responses.
