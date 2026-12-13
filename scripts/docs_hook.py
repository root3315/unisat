"""Resolve repository links before MkDocs validates and renders them."""

from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def resolve_link(url, source_dir):
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or not parts.path or parts.path.startswith("/"):
        return url

    target = (source_dir / unquote(parts.path)).resolve()
    if not target.is_relative_to(ROOT) or not target.exists():
        return url

    if target.is_dir() and (target / "README.md").is_file():
        target /= "README.md"
        if target.is_relative_to(DOCS):
            return parts._replace(path=parts.path.rstrip("/") + "/README.md").geturl()

    if target.is_file() and target.is_relative_to(DOCS):
        return url

    kind = "tree" if target.is_dir() else "blob"
    path = quote(target.relative_to(ROOT).as_posix())
    return parts._replace(
        scheme="https", netloc="github.com", path=f"/root3315/unisat/{kind}/master/{path}"
    ).geturl()


class RepositoryLinks(Treeprocessor):
    def run(self, root):
        for tag, attr in (("a", "href"), ("img", "src")):
            for element in root.iter(tag):
                if attr in element.attrib:
                    element.set(attr, resolve_link(element.get(attr), self.source_dir))


class LinkExtension(Extension):
    def extendMarkdown(self, md):
        # Process parsed links, never code examples, before MkDocs' relpath step (0).
        md.treeprocessors.register(links, "repository_links", 1)


links = RepositoryLinks()


def on_config(config):
    config.markdown_extensions.append(LinkExtension())


def on_page_markdown(markdown, page, **kwargs):
    links.source_dir = Path(page.file.abs_src_path).parent
    if page.file.src_uri == "README.md":
        diagram = "![UniSat system block diagram](diagrams/system_block_diagram.svg)"
        return markdown.replace("## Quick paths", f"{diagram}\n\n## Quick paths", 1)
    return markdown
