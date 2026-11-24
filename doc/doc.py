"""Doc generator CLI tool"""

import json
import os
import sys
from pathlib import Path

SELF_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, SELF_DIR + "/vendor")

import dog

USAGE = """
python3 doc.py build   - generate docs
python3 doc.py server  - start the dev server
"""


def load_options():
    """Combine the shared catalogue with sources from checked-out plugins."""
    with open(Path(SELF_DIR) / "options.json", encoding="utf8") as fp:
        opts = json.load(fp)
    for key in ("docRoots", "extraAssets"):
        opts[key] = [str(Path(SELF_DIR) / path) for path in opts[key]]
    for key in ("pageTemplate", "outputDir"):
        opts[key] = str(Path(SELF_DIR) / opts[key])
    for value in os.environ.get("PLUGIN_DOCS_PATHS", "").split(os.pathsep):
        if not value.strip():
            continue
        directory = Path(value).expanduser().resolve()
        if not directory.is_dir():
            raise ValueError(
                f"Plugin documentation directory not found: {directory}"
            )
        opts["docRoots"].append(str(directory))
    return opts


def main():
    try:
        opts = load_options()
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    os.chdir(SELF_DIR)
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""

    if cmd == "build":
        dog.build_html(opts)
        return 0

    if cmd == "server":
        dog.start_server(opts)
        return 0

    print(USAGE)
    return 1


if __name__ == "__main__":
    sys.exit(main())
