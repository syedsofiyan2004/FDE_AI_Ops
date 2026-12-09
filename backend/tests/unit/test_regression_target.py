from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.ext.asyncio import AsyncConnection

from scripts import test_target
from scripts.test_target import Target, TargetError
from tests.support import make_settings

RUN = "f" * 24
DATABASE = f"aiops_run_{RUN}"


@pytest.mark.parametrize("name", ["aiops_hub", "aiops_hub_test", "postgres", "another_run"])
def test_wrong_database_is_refused_before_any_docker_or_database_access(
    name: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    docker = Mock(side_effect=AssertionError("must fail before Docker access"))
    monkeypatch.setattr(test_target, "docker", docker)
    with pytest.raises(TargetError, match="non-run-owned"):
        Target(
            make_settings(
                regression_run_id=RUN,
                postgres_db=name,
                postgres_user=DATABASE,
                postgres_host="127.0.0.1",
            )
        )
    docker.assert_not_called()


async def test_marker_is_required_even_when_database_name_matches() -> None:
    target = Target(
        make_settings(
            regression_run_id=RUN,
            postgres_db=DATABASE,
            postgres_user=DATABASE,
            postgres_host="127.0.0.1",
        )
    )
    connection = Mock(spec=AsyncConnection)
    connection.scalar = AsyncMock(side_effect=[DATABASE, "different-run", DATABASE, RUN])
    with pytest.raises(TargetError, match="ownership marker"):
        await target.verify_connection(connection)
    await target.verify_connection(connection)
