# Documentation build and GitHub Pages

`DOCS/` is the publishable static documentation tree for Ultimate Experiments. It includes full Markdown and HTML references, the SuperEditor guide/gallery and preview ZIP, ReadyFS screenshot walkthroughs, C77 galleries, copies of the three committed main D81s, DOS64 preview/example downloads, and the prebuilt C64 LLM v0.7 ZIP. It embeds the C64PROGINFO and original Tiny 2.1 YouTube demos. It excludes local video files, log directories, agent working notes, firmware checkouts and external website source repositories.

## Build and validate

From the repository root, with Node.js 20 or newer and Python 3:

```sh
npm ci
npm run build:docs
npm run check:docs
```

The builder reads the project READMEs, SuperEditor public docs/screenshots/release archive, `ReadyFS/docs/`, `ReuSQL64/docs/`, C77 screenshots/assets, DOS64 public docs/screenshots/examples, and the retained walkthrough Markdown/screenshots under `DOCS/readyfs/tours/`. It does not need the ignored external demo-site checkout. Update a reference in its project source and rebuild rather than editing its generated copy. The two walkthroughs are maintained directly in `DOCS/readyfs/tours/`.

Runtime Pascal adds its project Markdown, tutorial, reference, ABI guides, curated screenshots, example source, and two approved D81s. The site builder copies those public paths directly from `RuntimePascal/`.

COW64 adds its compiler and C64 I/O guides, original COW example sources, the gameplay screenshot, and the workshop ZIP, D64, and standalone PRGs.

Both generated HTML and copied Markdown are committed so a checkout already contains a readable site. The renderer rewrites local document links for HTML, gives headings stable anchors, and adds common navigation. SQL code blocks are syntax-highlighted at build time with the pinned highlight.js dependency, so the published site needs no runtime highlighter or CDN. Performance notes use a dedicated callout style, and ReuSQL64 diagrams are local SVG assets. `npm run check:docs` checks local destinations and anchors, rejects bundled media and unapproved embeds and personal home paths, and verifies downloads match their project originals. `python3 tools/audit_public.py` checks the tracked publication surface, package allowlists, personal paths and excluded vendor/working files.

To preview over HTTP:

```sh
python3 -m http.server 8765 --directory DOCS
```

Open `http://localhost:8765/`. The site uses relative URLs so it works beneath a GitHub repository path as well as a custom domain.

## GitHub Pages

Repository: [ReadyOS-C64/UltimateExperiments](https://github.com/ReadyOS-C64/UltimateExperiments). Website: [Ultimate Experiments documentation](https://readyos-c64.github.io/UltimateExperiments/). Pages uses the GitHub Actions workflow on `main`.

To configure a new copy of this repository:

1. Push the repository and documentation commits to GitHub. The original checkout tracks `ReadyOS-C64/UltimateExperiments` through its `origin` remote.
2. In **Settings → Pages → Build and deployment**, choose **GitHub Actions**.
3. Merge the documentation to `main`, or run **Publish documentation** manually from the branch you want to publish. Check that the `github-pages` environment permits that branch.
4. The workflow installs the pinned Markdown dependency, rebuilds and validates `DOCS/`, uploads only that folder, deploys it, and checks every published file against its SHA-256 hash. Its deployment output supplies the real website URL.

The workflow triggers on relevant pushes to `main` and supports manual dispatch. Pull requests run a separate validation workflow without deployment. It does not publish the entire repository tree or fetch the independently managed demo websites.

GitHub's [custom Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) describes the deployment permissions, artifact and environment setup used here. No Jekyll processing is required; `.nojekyll` is included. The existing externally hosted ReadyFS demonstration remains independent.

## Validate the live site

After deployment, run:

```sh
npm run check:live -- --base-url https://readyos-c64.github.io/UltimateExperiments/
```

The live validator requests every published page, screenshot, Markdown source, supporting asset and packaged download. It requires HTTP 200 and exact SHA-256 equality with the checkout, with bounded retries for deployment propagation. The deployment workflow runs this automatically after publishing. Local link/anchor and media/privacy checks run before upload.

## Example fixtures

Screenshots and tour commands preserve historical test fixture names. They are examples, not locations to reuse for writes.
