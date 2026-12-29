"""The test runner GitHub Actions uses to share the Django tests between machines.

    python manage.py test --testrunner mawareeth.sharding.ShardRunner --shard 2/4

The test classes, sorted by name, are dealt out in turn, so the shards together run every class exactly once and
neighbours (often equally slow) go to different shards. A module that fails to import fails every shard.
"""
import argparse
import re
import unittest

from django.test.runner import DiscoverRunner
from django.test.utils import iter_test_cases


def shard_type(value):
    match = re.fullmatch(r"([0-9]+)/([0-9]+)", value)
    if not match or not 1 <= int(match[1]) <= int(match[2]):
        raise argparse.ArgumentTypeError(f"{value!r} is not a shard such as 1/4")
    return int(match[1]), int(match[2])


def class_name(test):
    return f"{type(test).__module__}.{type(test).__qualname__}"


def select(tests, index, total):
    """The tests of shard `index` (from 1) of `total`, in their original order."""
    tests = list(tests)
    names = sorted({class_name(test) for test in tests if not isinstance(test, unittest.loader._FailedTest)})
    mine = set(names[index - 1::total])
    return [test for test in tests if isinstance(test, unittest.loader._FailedTest) or class_name(test) in mine]


class ShardRunner(DiscoverRunner):
    def __init__(self, *args, shard=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = shard

    @classmethod
    def add_arguments(cls, parser):
        super().add_arguments(parser)
        parser.add_argument("--shard", type=shard_type, metavar="I/N", help="Run only part I of N of the test classes.")

    def load_tests_for_label(self, label, discover_kwargs):
        tests = super().load_tests_for_label(label, discover_kwargs)
        return self.test_suite(select(iter_test_cases(tests), *self.shard)) if self.shard else tests
