"""Check that dashboard workspaces retain their existing routes and forms."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import unittest


class WorkspaceMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = Counter()
        self.section_ids = set()
        self.navigation = []
        self.forms = set()
        self.open_workspace = None
        self.workspace_for_id = {}

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        element_id = attrs.get("id")
        if tag == "section" and element_id and element_id.startswith("page-"):
            self.section_ids.add(element_id)
            self.open_workspace = element_id
        if element_id:
            self.ids[element_id] += 1
            self.workspace_for_id[element_id] = self.open_workspace
            if tag == "form":
                self.forms.add(element_id)
        if tag == "a" and "nav-link" in attrs.get("class", "").split():
            self.navigation.append((attrs.get("data-page"), attrs.get("href")))

    def handle_endtag(self, tag):
        if tag == "section":
            self.open_workspace = None


class WorkspaceNavigationTests(unittest.TestCase):
    def setUp(self):
        self.markup = WorkspaceMarkup()
        page = Path(__file__).resolve().parents[1] / "web" / "index.html"
        self.markup.feed(page.read_text(encoding="utf-8"))

    def test_both_navigation_menus_cover_all_ten_workspaces(self):
        routes = (
            "command", "discover", "clips", "campaigns", "distribution", "profit",
            "operations", "needs-you", "connections", "settings",
        )
        self.assertEqual(self.markup.section_ids, {f"page-{name}" for name in routes})
        self.assertEqual(Counter(self.markup.navigation), Counter({(name, f"#{name}"): 2 for name in routes}))
        self.assertFalse([name for name, count in self.markup.ids.items() if count != 1])

    def test_existing_controls_live_in_their_workspaces(self):
        locations = {
            "campaign-form": "campaigns", "campaign-list": "campaigns",
            "source-form": "discover", "upload-form": "clips", "clips-list": "clips",
            "distribution-request-form": "distribution", "ledger-form": "profit",
            "tasks-list": "operations", "permissions-list": "needs-you",
            "twitch-form": "connections", "check-youtube": "connections",
            "high-contrast": "settings",
        }
        for control, workspace in locations.items():
            self.assertEqual(self.markup.workspace_for_id[control], f"page-{workspace}")
