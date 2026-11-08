import copy
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

from budget import ConfigurationError, evaluate, load_policy, validate_configuration

HERE = Path(__file__).parent


class BudgetTest(unittest.TestCase):
    def test_versioned_policy_reference_arithmetic_and_identity(self):
        policy = load_policy(HERE / 'budget.json')
        values = [run['repeat_seconds'] for run in policy['reference']['runs']]
        self.assertEqual(values, [Decimal('19.170'), Decimal('22.565'), Decimal('21.249')])
        self.assertEqual(max(values) + max(values) - min(values), Decimal('25.960'))
        self.assertEqual(policy['limit_seconds'], 30)
        self.assertEqual(policy['policy_id'], 'repeat-phpunit-operational-v1')
        validate_configuration(policy, HERE / 'EnvironmentTest.php', policy['fixture_sha'], '1')
        for fixture, mode in [('different', '1'), (policy['fixture_sha'], '0')]:
            with self.assertRaises(ConfigurationError):
                validate_configuration(policy, HERE / 'EnvironmentTest.php', fixture, mode)
        with tempfile.TemporaryDirectory() as directory:
            scenario = Path(directory) / 'scenario.php'
            scenario.write_text('changed')
            with self.assertRaises(ConfigurationError):
                validate_configuration(policy, scenario, policy['fixture_sha'], '1')

    def test_decimal_inclusive_boundary_without_rounding(self):
        policy = load_policy(HERE / 'budget.json')
        for seconds, outcome, delta in [
            ('29.999', 'passed', -0.001), ('30.000', 'passed', 0),
            ('30.001', 'performance_regression', 0.001), ('31', 'performance_regression', 1),
        ]:
            with self.subTest(seconds=seconds):
                result = evaluate(policy, seconds)
                self.assertEqual(result['outcome'], outcome)
                self.assertEqual(result['difference_seconds'], delta)

    def test_invalid_policy_never_gets_fallback_limit(self):
        base = json.loads((HERE / 'budget.json').read_text())
        variants = [('limit_seconds', value) for value in
                    [None, True, '30', 0, -1, float('nan'), float('inf')]]
        variants += [('schema_version', 2), ('schema_version', True), ('scenario', 'other'),
                     ('metric', 'first.phpunit.seconds'), ('fixture_sha', ''), ('rationale', '')]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'policy.json'
            with self.assertRaises(ConfigurationError):
                load_policy(path)
            for key, value in variants:
                with self.subTest(key=key, value=value):
                    policy = copy.deepcopy(base)
                    policy[key] = value
                    path.write_text(json.dumps(policy))
                    with self.assertRaises(ConfigurationError):
                        load_policy(path)
            del base['limit_seconds']
            path.write_text(json.dumps(base))
            with self.assertRaises(ConfigurationError):
                load_policy(path)
