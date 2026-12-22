# Page Studio — visual website editor for Kali

Page Studio runs locally in your browser. Keep the Kali terminal open while editing. It does not need a cloud account after cloning.

## Install or update

First install:

```bash
sudo apt update
sudo apt install -y git python3-venv chromium
git clone https://github.com/wbuilder35-dev/page-studio.git
cd page-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python visual.py
```

For an existing copy, update it with:

```bash
cd page-studio
git pull --ff-only
.venv/bin/python visual.py
```

If the browser does not open automatically, copy the local URL printed in the terminal. Use Ctrl+C in the terminal when you want to close Page Studio.

## Build a multi-page project

1. Use the prominent **+ Add page** tab at the end of the page tabs. Choose **Import an existing page** to enter an authorised public HTTPS URL, or **Create a blank page** to start a new editable page without importing a website.
2. The new page opens automatically and appears as its own tab above the preview. Click the tabs to switch between Home, About, Contact and other pages. The first page in the project is labelled **Home**.
3. You can also paste a URL into the top URL field and choose **Import URL**. If you click **Import URL** without entering a URL, Page Studio opens the add-page chooser instead of silently doing nothing.
4. Use **Start over ↻** at the right of the page tabs whenever you want to replace the current project with a different website. Enter the new URL and choose **Replace project & import URL**. Page Studio imports the new page first and only replaces the current project after a successful import; a failed import leaves your existing pages intact. This resets the project name and domain. It does not change or delete the live website.
5. Enter a project name and, optionally, your intended domain under **Site settings & domain**. The domain is used in export metadata; it is not registered or connected automatically.

## Edit the design

- **Edit mode**: locks the website preview. Normal clicks on links, navigation, buttons and forms select them for editing without activating or scrolling the page. Hold **Ctrl** and click an Accept/Agree/Close action inside a recognised cookie or consent overlay to remove that overlay from the editable copy; **Undo** restores it. This is not a real consent submission: imported page scripts are disabled for safety. Switch to **Preview** when you want normal website navigation.
- **Target**: choose Any, Text, Image or Box to focus selection on that type of item.
- Click an item to select it. Drag a rectangle around a smaller item to select the smallest box that fits the area. A wider rectangle can select its containing group.
- **Drag mode**: drag an element to reposition it. You can target text, images and nested items, even after selecting a parent container.
- **Preview mode**: use the page normally to test links and buttons. Same-page links such as `#contact` scroll to their section within the preview and update the fragment.

The Inspector is grouped into Content, Typography, Colours & blending, Size/corners/spacing and Image controls. It supports text and links, font family and size, weight, alignment, line height, letter spacing, text case, text and background colours, opacity, blend mode, visual filters, gradients, shadows, width, height, padding, margin, borders, rounded corners, image replacement, image fit, image position and image alternative text. Quick styles include Soft card, Rounded, Shadow and Clear effects. To edit writing, select a heading or paragraph, press **Edit text**, change the Content text box and choose **Apply changes**. Press **Ctrl+Enter** in the text box to apply directly. Double-click on page text is also available as a shortcut.

**Smart suggestions** reviews the current page for common quality issues: missing/long page titles, missing search descriptions, heading structure, missing image descriptions, mobile viewport settings, unclear calls to action, inaccessible links and broken in-page links. Where safe, it offers one-click fixes and sends each change to Undo history. This check runs locally in your browser and does not use an AI API, account, API key or paid service. It is a guided quality check, not a generative AI writer, and its suggestions should be reviewed before publishing.

Use **Add text**, **Add image** or **Add section** to insert new content. Uploaded images can be PNG, JPEG or WebP up to 5 MB. Add meaningful alt text to informative images; use the **Decorative image** checkbox when an image is purely decorative. Text edits retain the surrounding nested markup. The editor adapts to narrower screens, although a desktop or laptop gives the most room for editing. Select an item and use the Inspector or the keyboard shortcuts below.

| Shortcut | Action |
|---|---|
| Delete | Delete selected element |
| Ctrl+C / Ctrl+V | Copy / paste selected element |
| Ctrl+X | Cut selected element |
| Ctrl+Z | Undo |
| Ctrl+Y or Ctrl+Shift+Z | Redo |
| Escape | Clear selection |

Shortcuts are paused while you type into Inspector fields. Undo history is for the active page and resets when you switch pages.

## Save and export

**Save editable project** downloads a JSON backup of all pages, edits, project name and domain. Use **Resume project** to reopen that file in Page Studio. Keep this backup as your portable editable working copy.

Page Studio also auto-saves changes to a private file on this computer under `~/.local/share/page-studio/autosave.json`. Use **Restore last auto-save** after restarting the app to recover your latest project. Auto-save stays on this machine and is not uploaded. Keep a downloaded project backup as well, especially before major changes or when moving to another computer.

**Export website** creates a runnable static-site ZIP. It includes the imported pages, local copies of downloadable assets, internal page links, a report, and—when a domain is set—canonical URLs, sitemap.xml, robots.txt and deployment notes. Extract the ZIP. Open website/index.html, or run a local web server from that folder:

```bash
python3 -m http.server 8000
```

Then visit http://127.0.0.1:8000.

**Export for AI editors** creates a handoff ZIP containing:
- website/: the runnable static website and assets;
- source-pages/: the editable imported HTML source pages;
- page-studio-project.json: the full Page Studio project backup;
- AI-EDITOR-BRIEF.md: instructions for an AI coding assistant;
- DOMAIN-AND-DEPLOYMENT.md: domain and hosting checklist.

You can give this package to an AI coding tool such as ChatGPT, Claude or Lovable when its file-import workflow supports the included files. The brief explains which files are source, how the site runs, and how to preserve the other pages while editing. If a tool cannot accept the whole ZIP, extract it and provide the brief plus the relevant source files.

## Connect a domain

Enter a bare domain such as `example.com` in **Site settings & domain**, then export again. The static website export adds canonical URLs, sitemap.xml, robots.txt and a deployment checklist.

To put the site online, upload the contents of the exported website folder to a static hosting provider, add the domain in that provider's dashboard, and copy the exact DNS records the provider gives you into your domain registrar. Enable HTTPS after DNS verification. DNS records differ by host, so Page Studio deliberately does not guess them. Domain registration, hosting purchase, DNS changes and publishing are not performed by this editor.

## Current limitations

Page Studio exports static HTML. It does not reproduce server-side code, logins, form submission backends, databases, scripts or other hosted services. The importer removes scripts and form actions for safety. Some protected pages, unlinked routes, video, delayed content, complex responsive behaviour and assets blocked by their host may need manual work. Check REPORT.txt for assets left online or failed downloads. Review rights, links, page content and contact details before publishing.

The current limits include 32 MB per project request, 800 downloaded assets, 12 MB per asset and approximately 150 MB total assets.

## Design library

**Create similar** samples the reference page's colour, font and layout cues. **Design library** stores reusable style references under `~/.local/share/page-studio/designs`. Generated content is a starting point; check placeholder copy, links and images before publishing.

## Tests

Run the automated tests with:

```bash
.venv/bin/python -m unittest -q
```
