"""Apply the Pipeline identity to the generated AP public homepage."""

from dataclasses import dataclass
from html.parser import HTMLParser


ASSETS = "/assets/pipeline/"
FORMAL_TITLE = "Ceci n’est pas une pipeline"
VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
}


@dataclass
class Element:
    tag: str
    attrs: dict[str, str | None]
    start: int
    content_start: int
    content_end: int | None = None
    end: int | None = None

    def has_class(self, name: str) -> bool:
        return name in (self.attrs.get("class") or "").split()


class Homepage(HTMLParser):
    """Record token boundaries so unchanged AP bytes pass through verbatim."""

    def __init__(self, source: str):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.line_start = [0]
        for line in source.splitlines(keepends=True):
            self.line_start.append(self.line_start[-1] + len(line))
        self.elements: list[Element] = []
        self.stack: list[Element] = []
        self.feed(source)
        self.close()

    def token_offset(self) -> int:
        line, column = self.getpos()
        return self.line_start[line - 1] + column

    def handle_starttag(self, tag, attrs):
        self.record_element(tag, attrs, tag in VOID_ELEMENTS)

    def handle_startendtag(self, tag, attrs):
        self.record_element(tag, attrs, True)

    def record_element(self, tag, attrs, closed):
        start = self.token_offset()
        content_start = start + len(self.get_starttag_text())
        element = Element(tag, dict(attrs), start, content_start)
        self.elements.append(element)
        if closed:
            element.content_end = element.end = content_start
        else:
            self.stack.append(element)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            element = self.stack[i]
            if element.tag == tag:
                element.content_end = self.token_offset()
                element.end = self.source.index(">", element.content_end) + 1
                del self.stack[i:]
                break

    def require(self, tag: str, *, class_name: str | None = None, **attrs) -> Element:
        matches = [element for element in self.elements if (
            element.tag == tag
            and (class_name is None or element.has_class(class_name))
            and all(element.attrs.get(name) == value for name, value in attrs.items())
            and element.end is not None
        )]
        if len(matches) != 1:
            raise ValueError(f"Expected one AP homepage {tag} ({class_name}, {attrs}); found {len(matches)}")
        return matches[0]


IDENTITY = f'''<div class="pipeline-stage">
        <span class="pipeline-visually-hidden" lang="fr">{FORMAL_TITLE}</span>
        <div class="pipeline-hero-cover" aria-hidden="true">
          <img class="surface-mark-light" src="{ASSETS}cover-1200.png"
               srcset="{ASSETS}cover-640.png 640w, {ASSETS}cover-1200.png 1200w"
               sizes="(orientation: portrait) 100vw, 100vh" width="1200" height="1200" alt="">
          <img class="surface-mark-dark" src="{ASSETS}cover-1200-dark.png"
               srcset="{ASSETS}cover-640-dark.png 640w, {ASSETS}cover-1200-dark.png 1200w"
               sizes="(orientation: portrait) 100vw, 100vh" width="1200" height="1200" alt="">
        </div>
        <a class="surface-mark pipeline-identity-mark" href="#pipeline-content"
           aria-label="Go to the introduction" data-surface-identity="expanded">
          <span class="surface-identity-symbol">
            <img class="surface-mark-light" src="{ASSETS}pipe.png" alt="" width="1440" height="728">
            <img class="surface-mark-dark" src="{ASSETS}pipe-dark.png" alt="" width="1440" height="728">
          </span>
          <span class="surface-identity-wordmark">
            <img class="surface-mark-light" src="{ASSETS}caption.png" alt="" width="1767" height="123">
            <img class="surface-mark-dark" src="{ASSETS}caption-dark.png" alt="" width="1767" height="123">
          </span>
        </a>
      </div>'''
DESCRIPTOR = '''
        <p class="doc-meta pipeline-prototype-note">A prototype identity for <a class="surface-text-link" href="https://github.com/apexSolarKiss/asset-pipeline-ASK">asset-pipeline-ASK</a> (AP-ASK).</p>'''
SKIP = '''
  <a class="pipeline-skip" href="#pipeline-content">Skip to content</a>'''


def transform_home(html: str) -> str:
    page = Homepage(html)
    surface = page.require("div", **{"class": "surface"})
    head = page.require("header", class_name="surface-head")
    mark = page.require("a", class_name="surface-mark")
    crumb = page.require("span", class_name="page", **{"aria-current": "page"})
    main = page.require("main", class_name="surface-payload")
    title = page.require("h2", id="ap-ask-title")
    introduction = page.require("h3", id="ap-ask-intro")
    if not (surface.start < head.start < mark.start < crumb.start < head.end < main.start < title.start
            < introduction.start < main.end < surface.end):
        raise ValueError("AP homepage shell or article hierarchy has changed")
    for element in (crumb, title):
        if html[element.content_start:element.content_end] != "AP-ASK":
            raise ValueError("AP homepage title has changed")
    if "id" in main.attrs or "tabindex" in main.attrs:
        raise ValueError("AP homepage main already has a focus target")
    if any(element.tag == "template" and "data-read-build" in element.attrs for element in page.elements):
        raise ValueError("Expected AP publisher output with technical documentation links materialized")

    edits = [
        (surface.content_start - 1, surface.content_start - 1, ' data-pipeline-home'),
        (surface.content_start, surface.content_start, SKIP),
        (mark.start, mark.end, IDENTITY),
        (crumb.content_start, crumb.content_end, "pipeline"),
        (main.content_start - 1, main.content_start - 1, ' id="pipeline-content" tabindex="-1"'),
        (title.content_start, title.content_end, FORMAL_TITLE),
        (introduction.end, introduction.end, DESCRIPTOR),
    ]
    for start, end, replacement in reversed(edits):
        html = html[:start] + replacement + html[end:]
    return html
