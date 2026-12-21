# Page Studio • Visual editor for Kali
Start from a regular Kali terminal. The editor opens in your browser on a temporary loopback address. Keep the terminal open until you finish saving. No extension or cloud account is needed after cloning.

```bash
sudo apt update
sudo apt install -y git python3-venv chromium
git clone https://github.com/wbuilder35-dev/page-studio.git
cd page-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python visual.py
```

For an existing clone, run `git fetch origin`, then `git switch main && git pull --ff-only` and `.venv/bin/python visual.py`. If the browser does not open, copy the printed local URL. The original text editor remains available through studio.py.

## Make a sister site

1. Paste the authorised public HTTPS URL for the page you want, then choose **Add page**. Page Studio imports only that URL; it does not crawl links or automatically download the rest of the site. Start with the home page, then paste each additional page URL (for example, the Contact page) and add it separately. Render JS uses system Chromium; turn it off for faster static imports when the page does not need JavaScript.
2. Use the **Site / Pages** list to switch between imported pages. The list uses each page's title. **Remove selected page** removes it from the current project only; it does not change the source website. Click an element in the preview to select it, then use the Inspector to change its direct text, typeface, colours, size, image URL or link. **Edit mode: ON** blocks links and button actions so clicks select elements for editing. Switch to **Preview mode: ON** to interact with the page without editing it. Turn on **Drag mode** to grab a selected box and move it freely around the page; its position is saved with the page. Turn Drag mode off when finished. The project page tabs stay visible above the editor; the first imported page is labelled **Home**. In Edit mode, drag a rectangle around a nested item to select the smallest box that fits that area; a wider rectangle can select its containing group. Click a nested item directly for a precise selection. This is separate from Drag mode, which moves the selected box. Click an element once to select its box. Press **Delete** to remove it, **Ctrl+C** to copy it, **Ctrl+V** to paste a copy, **Ctrl+Z** to undo, and **Ctrl+Y** (or **Ctrl+Shift+Z**) to redo. These editor shortcuts are suspended while typing in Inspector fields; **Ctrl+X** cuts the selected box. Text edits preserve nested elements. Use **Add text** to insert a new paragraph and **Add image** to upload a PNG, JPEG or WebP image (up to 5 MB). **Add section** inserts a starter section. Apply changes before switching pages. Switching resets undo. Save project downloads a JSON file containing all editable pages. Resume project opens it again. Save HTML only saves the active page.
3. Choose Export ZIP while online. Extract the whole archive. Start at index.html and review REPORT.txt for skipped pages, online links and asset failures. For browser font restrictions, run `python3 -m http.server 8000 --bind 127.0.0.1` in the extracted folder and visit http://127.0.0.1:8000/.
4. Check links, contact details and content rights before publishing. The original site is unchanged.

The ZIP contains static pages with local links, images, CSS and fonts where downloadable. Limits include 32 MB per project request, 800 assets, 12 MB per asset and approximately 150 MB of assets. Protected pages, unlinked routes, subdomains, interaction-only content, video, scripts, forms, logins and backend services are outside this export. Complex CSS and responsive or delayed media may need manual adjustment. Import only trusted sites and project files.

Run `.venv/bin/python -m unittest -q` for CLI, local API and archive tests with fixture responses.

## Create a new design from a reference

Paste an authorised public URL and choose **Create similar**. This samples the rendered page's colours, heading and body type, button styling and layout cues. The local generator combines those settings with your brand, introduction, headline and services. The artwork is an editable placeholder. Layout families can recur. Custom fonts must be installed locally or added to the exported page. Review placeholder content and contact links before publishing.

**Design library** stores style settings under `~/.local/share/page-studio/designs`. Use **Save current style** for a page already open in the editor. Pick a card and choose **Generate new page** for another variation. Save project keeps the whole project, Save HTML saves the current page and Export ZIP includes all pages.

Double-click plain text. Enter commits and Escape cancels. For fonts use Typeface and Apply changes. Toggle Drag mode and drop an element onto a sibling in the same container. Select Parent first to move a larger block. Turn Drag mode off to resume typing. Undo and redo work within the active page.
