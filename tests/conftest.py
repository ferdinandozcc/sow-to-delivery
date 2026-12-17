import copy

import pytest

from delivery import data


@pytest.fixture(scope="session")
def loaded():
    return data.load()


@pytest.fixture
def p(loaded):
    return copy.deepcopy(loaded)
