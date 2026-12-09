# [CyberHawks Website](https://cyberhawks.org)

Source for the CyberHawks' website — plain static HTML, CSS, and JavaScript. No build
step or framework required.

## Structure

```
index.html                  Homepage (hero, meetings, compete/serve/learn sections)
news/index.html             News cards (update by editing this file)
events/index.html           Upcoming + archived events
events/fledgelings.html     Fledgelings CTF page
sponsors/index.html         Sponsor page
learn/index.html            Learning tracks index
learn/*.html                Individual learning tracks
governance/index.html       Constitution, SOP, officer meetings, club structure
activities/index.html       Competition & event history
meetings/index.html         Past meeting minutes
contributing/index.html     How to contribute to the site
assets/css/style.css        Site stylesheet (plain CSS)
assets/js/main.js           Animations & interactivity (vanilla JS)
assets/images/              Images, logos, SVG icons
assets/documents/           PDFs (constitution, SOP)
```

All links use root-relative paths (`/assets/...`), so the site must be served from
the domain root (as GitHub Pages does for this repo).

## Editing

- **Pages:** edit the HTML files directly. Every page repeats the same
  `<header>` / `<footer>` markup — if you change navigation or the footer, update
  it on every page (search for `class="footer-grid"`).
- **Styling:** edit `assets/css/style.css`. Design tokens (colors, shadows,
  fonts) live in the `:root` block at the top.
- **News:** run `python fetch.py` with your list of article links to generate
  `news-fetch.json` plus downloaded thumbnails, then paste the items into
  `news/index.html` as `.news-card` entries.

## Deployment

Pushing to `main` triggers `.github/workflows/deploy.yml`, which publishes the
repository root to GitHub Pages. There is nothing to build.

## Contributing

Please submit a pull request with your requested changes. **Be careful not to
include any secrets in Git history!** Once your changes are approved by club
officers, they will automatically reflect on the website.