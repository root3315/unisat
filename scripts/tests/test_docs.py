"""Regression tests for the MkDocs hook. Run with requirements-docs.txt installed."""

import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

try:
    from markdown import Markdown
except ModuleNotFoundError as exc:
    if exc.name != "markdown":
        raise
    Markdown = None
else:
    hook_path = Path(__file__).resolve().parents[1] / "docs_hook.py"
    spec = importlib.util.spec_from_file_location("docs_hook", hook_path)
    assert spec is not None and spec.loader is not None
    docs_hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(docs_hook)


@unittest.skipIf(Markdown is None, "requires requirements-docs.txt")
class DocsTest(unittest.TestCase):
    def render(self, source, text):
        config = SimpleNamespace(markdown_extensions=["fenced_code"])
        docs_hook.on_config(config)
        file = SimpleNamespace(src_uri=source, abs_src_path=docs_hook.DOCS / source)
        text = docs_hook.on_page_markdown(text, page=SimpleNamespace(file=file))
        return Markdown(extensions=config.markdown_extensions).convert(text)

    def test_home(self):
        html = self.render("README.md", "## Quick paths\n\n[Pack](missions/_template/)")
        self.assertIn('src="diagrams/system_block_diagram.svg"', html)
        self.assertIn('href="missions/_template/README.md"', html)

    def test_repository_links(self):
        html = self.render(
            "missions/cansat_radiation/README.md",
            "[File](../../../README.md#overview) [Sources](references/official/) "
            "[Budgets](../../budgets/) [Profile](../../ops/cansat_standard.md)",
        )
        github = "https://github.com/root3315/unisat"
        self.assertIn(f'href="{github}/blob/master/README.md#overview"', html)
        self.assertIn(f'href="{github}/tree/master/docs/budgets"', html)
        self.assertIn(f'href="{github}/tree/master/docs/missions/cansat_radiation/references/official"', html)
        self.assertIn('href="../../ops/cansat_standard.md"', html)

    def test_leave_missing_targets_and_code_alone(self):
        example = "[Guide](../COMPETITION_GUIDE.md)"
        html = self.render(
            "README.md",
            f"[Broken](../missing.md) `{example}`\n\n```\n{example}\n```",
        )
        self.assertIn('href="../missing.md"', html)
        self.assertEqual(html.count(example), 2)
