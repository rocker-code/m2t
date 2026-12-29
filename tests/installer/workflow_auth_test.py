"""Static guard for the repository-owned secret-to-fixed-HOME migration."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]


class WorkflowAuthTest(unittest.TestCase):
    def test_variant_validation_is_read_only(self):
        workflow = (ROOT / '.github/workflows/runner-image.yml').read_text()
        validation = workflow.split('\n  preflight:')[0]
        self.assertIn('permissions:\n      contents: read', validation)
        self.assertIn('bash tests/image-variants.sh', validation)
        script = (ROOT / 'tests/image-variants.sh').read_text()
        for forbidden in ('secrets.', 'github.token', ': write', 'docker login', '--push', 'docker push'):
            self.assertNotIn(forbidden, validation + script)

    def test_secret_is_only_exposed_to_private_setup_and_cleaned_last(self):
        for name, run_names in (
            ("benchmark.yml", ("Measure first and repeated execution",)),
            ("e2e-consumer-example.yml", ("Run independent client",)),
            ("graphql-consumer-example.yml", ("Verify cold and warm GraphQL runs",)),
        ):
            with self.subTest(workflow=name):
                content = (ROOT / ".github/workflows" / name).read_text()
                self.assertEqual(content.count("${{ secrets.COMPOSER_AUTH }}"), 1)
                steps = re.split(r"^      - name: ", content, flags=re.MULTILINE)
                setup = next(s for s in steps if s.startswith("Prepare private Composer credentials"))
                cleanup = next(s for s in steps if s.startswith("Remove job-owned Composer credentials"))
                self.assertIn("command -v python3", setup)
                self.assertIn("umask 077", setup)
                self.assertIn('printf \'%s\' "$COMPOSER_AUTH" > "$HOME/.composer/auth.json"', setup)
                self.assertIn("if: always()", cleanup)
                self.assertIn('rm -f -- "$HOME/.composer/auth.json"', cleanup)
                self.assertEqual(steps[-1], cleanup)
                for run_name in run_names:
                    run = next(s for s in steps if s.startswith(run_name))
                    if name == "graphql-consumer-example.yml":
                        self.assertIn("for phase in cold warm; do", run)
                        self.assertIn('graphql --sandbox-id "$M2T_SANDBOX_ID"', run)
                        self.assertIn("adapter:null", run)
                        self.assertIn("config:$config", run)
                    self.assertNotIn("COMPOSER_AUTH", run)
                    self.assertLess(content.index("Prepare private Composer credentials"), content.index(run_name))


if __name__ == "__main__":
    unittest.main()
