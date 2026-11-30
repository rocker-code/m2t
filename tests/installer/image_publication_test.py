"""Static guards for the runner's tag-only publication contract."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class ImagePublicationTest(unittest.TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github/workflows/runner-image.yml").read_text()
        self.tests, self.publish = self.workflow.split("\n  publish:\n", 1)

    def test_main_pr_and_manual_validation_remain_available(self):
        for trigger in ("branches: [main]", "tags: ['v*']", "  pull_request:", "  workflow_dispatch:"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, self.tests)
        self.assertIn("run: tests/run.sh", self.tests)

    def test_candidate_builds_and_checks_search_read_only(self):
        self.assertIn('docker build --platform linux/amd64 -t m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh m2t-opensearch:ci', self.tests)
        self.assertIn('tests/search-image-smoke.sh --checksum-failure', self.tests)
        for write in ('packages: write', 'push: true', 'docker/login-action', 'secrets.', 'docker push '):
            self.assertNotIn(write, self.tests)

    def test_publication_requires_tag_push_and_successful_tests(self):
        self.assertIn("    needs: test\n", self.publish)
        self.assertIn(
            "    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')\n",
            self.publish,
        )
        self.assertIn("          push: true\n", self.publish)

    def test_latest_is_explicit_even_for_prereleases(self):
        self.assertIn("          flavor: |\n            latest=true\n", self.publish)
        self.assertIn("type=semver,pattern={{version}}", self.publish)
        self.assertIn("type=semver,pattern={{major}}.{{minor}}", self.publish)
        self.assertIn("type=sha,format=short", self.publish)
        self.assertNotIn("type=ref,event=branch", self.publish)


if __name__ == "__main__":
    unittest.main()
