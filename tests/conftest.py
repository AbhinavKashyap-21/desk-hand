import pytest

from deskhand import seed


@pytest.fixture
def conn():
    return seed.fresh()


@pytest.fixture(scope="session")
def cases():
    return seed.load_cases()
