from pathlib import Path

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--evidence-dir",
        default=None,
        help="Directory where end-to-end tests write captured evidence (trace JSON).",
    )


@pytest.fixture(scope="session")
def evidence_dir(request: pytest.FixtureRequest) -> Path | None:
    value = request.config.getoption("--evidence-dir")
    return Path(value) if value else None
