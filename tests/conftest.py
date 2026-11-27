from pathlib import Path

import pytest

from henge_bench.providers import FakeProvider, oracle_responder
from henge_bench.runner import load_config
from henge_bench.tasks import label_of, load_items

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def forecast_items():
    return load_items(FIX / "synthetic" / "forecast.jsonl")


@pytest.fixture
def factcheck_items():
    return load_items(FIX / "synthetic" / "factcheck.jsonl")


@pytest.fixture
def fixture_cfg():
    return load_config(FIX / "bench-fixture.toml")


def make_factory(items, skill=0.75, cost=0.001):
    key = {i["id"]: (i["type"], label_of(i)) for i in items}
    responder = oracle_responder(key, skill=skill)

    def factory(spec):
        return FakeProvider(responder, cost_per_call_usd=cost)

    return factory


@pytest.fixture
def factory_for():
    return make_factory
