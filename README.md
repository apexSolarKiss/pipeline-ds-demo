# Ceci n’est pas une pipeline

A prototype identity for [asset-pipeline-ASK](https://github.com/apexSolarKiss/asset-pipeline-ASK). The public AP site supplies the architecture, documents, diagrams and examples. This repository applies the **Ceci n’est pas une pipeline** identity to that site as an independent design-system-ASK consumer.

## Build

Run `python3 build.py` from the repository root with Git, Python 3.14 on PATH, and network access to GitHub and PyPI. The build checks out the immutable revision in `build.py`, runs AP’s unmodified publisher, checks its output digest, applies the presentation and verifies the resulting mirror. Serve `dist/` at the origin root. Vercel also applies the redirects and response headers in `vercel.json`. Use `python3 build.py --source PATH` to supply a local AP checkout at the pinned revision.

## Presentation mapping

| Public surface | Demo change |
| --- | --- |
| Homepage | Full-viewport artwork over the DS theme, separate pipe and caption, visible ancestry at the reading transition, the formal project heading, one prototype descriptor, a skip link and a complete-lockup fallback. Retain AP’s article, anchors, navigation destinations and illustration. |
| Ordinary shell pages | Theme-matched compact pipe and lowercase pipeline ancestor. The page’s breadcrumb and existing navigation template feed the inherited drawer or bottom sheet. The diagram index’s introduction card returns to the local homepage. |
| Six diagram viewers | Candidate page metadata. Preserve the viewer bodies, controls, figure payloads and exports. |
| Every HTML head | Per-page canonical on the AP origin, social URL on the pipeline origin, pipe icons and landscape card, formal project name with the original page-specific title, and noindex. |
| Static public files | Copy the AP publisher output byte-for-byte. Additional files are scoped under `assets/pipeline/` and `notices/`. |

## Sources and refresh

AP source is pinned in `build.py`. Its public output contains the vendored DS surface shell, fonts, tokens and diagram runtimes. The shell CSS and JavaScript from this release have SHA-256 identities `2c9bbe388396f88198a08140758832ec09452a68addacce49f275728343559d3` and `a69b9de1d5b316ab8ee37f2670f61284dac5f84be2ba43c522bdc2e2d6f8d5e9`. AP and DS attribution is in [the upstream notice](notices/asset-pipeline-ASK/NOTICE). The web artwork derives from ASK’s sentence-case TIFF, SHA-256 `5101c2d6d61d6e691e0e712751864c33d6cd08e708747cd2fb5ca040f87f5dcd`. [Artwork provenance](notices/pipeline-artwork.txt).

To refresh, confirm the deployed AP revision, advance its pin, compare its newly published tree and corresponding AP routes, and update the expected output digest. Review any changed insertion point, link mapping, or serving rule before shipping the new edition.
