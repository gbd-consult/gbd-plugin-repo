# Documentation

Handbooks are maintained and versioned in the corresponding plugin repository,
not in this repository or its Docker image. This directory contains the shared
Dog builder, theme and catalogue, plus the published HTML in `html/doc/`.

## Plugin convention

```text
<plugin-repository>/
  docs/
    handbuch/
      qgis-geoservices-de/
        index.doc.md
        qgis-geoservices-images/01-karten.png
    examples/                 # Optional configuration and examples
```

Use `<platform>-<plugin>-<language>` for the book directory and root SID, e.g.
`# GeoServices :/qgis-geoservices-de` or `:/qfield-geoservices-de`. Translations
have separate books (`-de`, `-en`). Add chapters with `## Installation :start`;
use `::` on headings that stay inside a chapter.

Images use numbered lowercase ASCII names, descriptive alt text and absolute
asset references, e.g. `![Kartenansicht](/qgis-geoservices-images/01-karten.png){border=4}`.
Dog publishes images by filename, so different images need globally distinct
names. Reuse identical images across translations and optimize large images.

## Build outside Docker

Check out the plugin repositories alongside this repository. Install the build
requirements in a virtual environment and supply their handbook directories:

```sh
pip install -r requirements-docs.txt
PLUGIN_DOCS_PATHS="/path/to/qgis-plugin/docs/handbuch:/path/to/qfield-plugin/docs/handbuch" \
  python3 doc/doc.py build
```

On Linux and macOS, separate paths with `:` (`;` on Windows). The output is
`doc/html/doc/`, tracked in Git for deployment. Use `server` instead of `build` for live preview
at `http://localhost:5500/doc/`. Rebuild after changing a plugin's handbook;
pin plugin checkouts to the desired release when publishing.

The shared catalogue registers GeoServices books by platform and language.
For another plugin, add its SID pattern to the platform's index in `books/`,
both in `%toc depth=1` and as `## :/<platform>-<plugin>-*`. No handbook text or
images need to be copied into this repository. Without external sources, the
catalogue builds without plugin handbooks.

## Publish

The application image contains neither documentation sources nor HTML nor
Dog's Python dependencies. The committed HTML is ready to serve after checking
out this repository. The default Compose file mounts `./doc/html/doc`
read-only at `/documentation` and sets `DOCUMENTATION_PATH` accordingly.
For an existing deployment, add that mount and environment setting to its
Compose configuration while preserving its plugin-data volume.

Alternatively, host the HTML using a web server and set `DOCUMENTATION_URL` to
that site's URL. A documentation update requires publishing the HTML, not
rebuilding the application image. After source changes, build with both plugin
handbooks, check the resulting links and images, and commit the updated HTML.
Remove obsolete generated files when replacing a release; do not include local
caches or editor files. Keep the previous HTML release until the new one has
been verified so a failed build does not replace the published site.

`options.json` configures branding and build paths; `theme/` contains the
standalone layout. Keep `fileSplitLevel` at `{"/": 3}`.

[Dog syntax reference](https://docs.gbd-websuite.de/stable/dev-en/documentation/dog/index.html)
