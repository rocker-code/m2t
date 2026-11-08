"""Versioned, deterministic benchmark policy. No environment overrides or tuning."""
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import re

SCENARIO = 'dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php'
METRIC = 'repeat.phpunit.seconds'
WARNING = ('Best-effort current runner: hardware/cache noise is possible; mixed-hardware '
           'references are not statistical calibration or a false-positive guarantee.')


class ConfigurationError(ValueError):
    pass


def duration(value):
    """Accept a finite, nonnegative decimal, never bool or an implicit zero."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError('Invalid duration')
    if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', str(value)):
        raise ValueError('Invalid decimal duration')
    try:
        seconds = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError('Invalid duration') from error
    if not seconds.is_finite() or seconds < 0 or not math.isfinite(float(seconds)):
        raise ValueError('Invalid duration')
    return seconds


def load_policy(path):
    try:
        raw = path.read_bytes()
        policy = json.loads(raw, parse_float=Decimal)
        if type(policy['schema_version']) is not int or policy['schema_version'] != 1:
            raise ValueError('Unsupported policy version')
        if policy['scenario'] != SCENARIO or policy['metric'] != METRIC:
            raise ValueError('Unsupported scenario or metric')
        for key, length in (('scenario_sha256', 64), ('fixture_sha', 40)):
            if not re.fullmatch('[0-9a-f]{' + str(length) + '}', policy[key]):
                raise ValueError('Invalid policy identity')
        if policy['opcache_cli'] not in ('0', '1'):
            raise ValueError('Invalid policy mode')
        for key in ('policy_id', 'configured_runner', 'rationale'):
            if not isinstance(policy[key], str) or not policy[key].strip():
                raise ValueError('Missing policy description')
        limit = policy['limit_seconds']
        if isinstance(limit, (str, bool)) or duration(limit) <= 0:
            raise ValueError('Invalid policy limit')
        reference = policy['reference']
        if not reference['runtime_sha'] or not reference['report_url'] or not reference['runs']:
            raise ValueError('Missing operational reference')
        for run in reference['runs']:
            if type(run['id']) is not int or type(run['attempt']) is not int or run['attempt'] < 1:
                raise ValueError('Invalid reference run')
            duration(run['repeat_seconds'])
        policy['config_sha256'] = hashlib.sha256(raw).hexdigest()
        return policy
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ConfigurationError('Invalid or unavailable versioned benchmark policy') from error


def validate_configuration(policy, scenario_file, fixture_sha, requested_mode):
    if (hashlib.sha256(scenario_file.read_bytes()).hexdigest() != policy['scenario_sha256']
            or fixture_sha != policy['fixture_sha'] or requested_mode != policy['opcache_cli']):
        raise ConfigurationError('Scenario, fixture or requested OPcache differs from versioned policy')


def evaluate(policy, repeat_seconds):
    measured = duration(repeat_seconds)
    limit = duration(policy['limit_seconds'])
    difference = measured - limit
    passed = measured <= limit
    return {
        'outcome': 'passed' if passed else 'performance_regression',
        'reason': 'within_limit' if passed else 'repeat_phpunit_exceeds_limit',
        'measured_seconds': float(measured),
        'limit_seconds': float(limit),
        'difference_seconds': float(difference),
    }
