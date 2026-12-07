"""Apply the pipeline identity to the public tree emitted by AP's pinned publisher."""
from __future__ import annotations

import argparse
import re
import shutil
from html import escape, unescape
from pathlib import Path

from homepage import FORMAL_TITLE, transform_home

AP_ORIGIN = "https://asset-pipeline.a-s-k.studio"
DEMO_ORIGIN = "https://pipeline.a-s-k.studio"
ASSETS = "/assets/pipeline"
IMAGE_DESCRIPTION = f"A circuit-board pipe above the words {FORMAL_TITLE}."
ROOT = Path(__file__).resolve().parent


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Expected one occurrence of {before!r}")
    return text.replace(before, after, 1)


def sub_once(text, pattern, replacement):
    if len(re.findall(pattern, text, re.DOTALL)) != 1:
        raise ValueError(f"AP markup changed at {pattern}")
    return re.sub(pattern, replacement, text, count=1, flags=re.DOTALL)


def page_head(head, path, shell):
    title_match = re.search(r"<title>([^<]+)</title>", head)
    description_match = re.search(r'<meta name="description" content="([^"]*)">', head)
    if not title_match or not description_match:
        raise ValueError(f"Missing title or description on {path}")
    old_title = unescape(title_match[1])
    title, count = re.subn(r"^(?:asset-pipeline-ASK|AP-ASK)( // | — )", FORMAL_TITLE + " // ", old_title)
    if count != 1:
        raise ValueError(f"Unexpected AP title on {path}: {old_title}")
    route = "/" + path.removesuffix("index.html") if path.rsplit("/", 1)[-1] == "index.html" else "/" + path
    canonical = AP_ORIGIN + route
    original = re.findall(r'^<link rel="canonical" href="([^"]+)">', head, re.MULTILINE)
    if original != ([canonical] if shell else []):
        raise ValueError(f"Canonical moved on {path}: {original}")
    description = "A prototype identity for asset-pipeline-ASK (AP-ASK). " + unescape(description_match[1])
    title, description = escape(title), escape(description)
    # These are whole tags in the pinned publisher's head. Keep its other metadata,
    # styles and source hashes, and never reserialize the documentary body.
    head = re.sub(r'^<(?:link rel="(?:canonical|icon|apple-touch-icon)"|meta (?:property="og:[^"]+"|name="(?:twitter:[^"]+|description|robots)"))[^>]*>\n',
                  "", head, flags=re.MULTILINE)
    image = DEMO_ORIGIN + ASSETS + "/share.png"
    lines = [
        f"<title>{title}</title>",
        f'<meta name="description" content="{description}">',
        '<meta name="robots" content="noindex">',
        f'<link rel="canonical" href="{canonical}">',
    ]
    for size in (16, 32, 64):
        # The unconditional PNG is the fallback when the dark query does not match.
        lines.extend([
            f'<link rel="icon" type="image/png" sizes="{size}x{size}" href="{ASSETS}/icon-{size}.png">',
            f'<link rel="icon" type="image/png" sizes="{size}x{size}" media="(prefers-color-scheme: dark)" '
            f'href="{ASSETS}/icon-{size}-dark.png">',
        ])
    lines.extend([
        f'<link rel="icon" type="image/svg+xml" sizes="any" href="{ASSETS}/favicon.svg">',
        f'<link rel="apple-touch-icon" sizes="180x180" href="{ASSETS}/apple-touch-icon.png">',
    ])
    og = {"site_name": FORMAL_TITLE, "type": "website", "title": title, "description": description,
          "url": DEMO_ORIGIN + route, "image": image, "image:type": "image/png",
          "image:width": "1200", "image:height": "630", "image:alt": IMAGE_DESCRIPTION}
    twitter = {"card": "summary_large_image", "title": title, "description": description,
               "image": image, "image:alt": IMAGE_DESCRIPTION}
    lines.extend(f'<meta property="og:{key}" content="{value}">' for key, value in og.items())
    lines.extend(f'<meta name="twitter:{key}" content="{value}">' for key, value in twitter.items())
    head = replace_once(head, title_match[0], "\n".join(lines))
    if shell:
        head += f'<link rel="stylesheet" href="{ASSETS}/pipeline.css">\n'
    return head


def compact_page(body, path):
    # The drawer's ancestry is derived from the breadcrumb by DS.
    body = sub_once(body, r'(<h1 class="surface-title">.*?<a(?: class="doc-nowrap")? href=")((?:\.\./)+index\.html)(">)AP-ASK(</a>)',
                    r'\g<1>/\g<3>pipeline\g<4>')
    body = sub_once(body, r'<a class="surface-mark" href="(?:\.\./)+index\.html" aria-label="AP-ASK home">\s*'
                    r'<img class="surface-mark-light"[^>]+>\s*<img class="surface-mark-dark"[^>]+>\s*</a>',
                    f'<a class="surface-mark" href="/" aria-label="pipeline home">'
                    f'<img class="surface-mark-light pipeline-compact-symbol" src="{ASSETS}/pipe-compact.png" width="320" height="162" alt="">'
                    f'<img class="surface-mark-dark pipeline-compact-symbol" src="{ASSETS}/pipe-compact-dark.png" width="320" height="162" alt=""></a>')
    if path == "diagrams/index.html":
        body = replace_once(body, f'<a class="route surface-panel" href="{AP_ORIGIN}/">',
                            '<a class="route surface-panel" href="/">')
    return body


def transform_page(text, path):
    if text.count("</head>") != 1:
        raise ValueError(f"Invalid document head on {path}")
    head, body = text.split("</head>", 1)
    viewer = path.startswith("diagrams/") and path != "diagrams/index.html"
    if not viewer:
        if path == "index.html":
            body = transform_home(body)
        else:
            body = compact_page(body, path)
        body = replace_once(body, '<template class="surface-nav-source">',
                            '<template class="surface-nav-source" data-nav-trigger-label="Open pipeline navigation" data-nav-panel-label="Pipeline navigation">')
    return page_head(head, path, not viewer) + "</head>" + body


def compose(source, output):
    # A fresh staging directory prevents stale documents from surviving a pin update.
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"Composition needs an empty output directory: {output}")
    shutil.copytree(source, output, dirs_exist_ok=True)
    shutil.copytree(ROOT / "assets", output / ASSETS.lstrip("/"))
    shutil.copytree(ROOT / "notices", output / "notices")
    for file in sorted(source.rglob("*.html")):
        path = file.relative_to(source).as_posix()
        try:
            result = transform_page(file.read_bytes().decode("utf-8"), path)
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        (output / path).write_bytes(result.encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compose(args.upstream, args.output)
