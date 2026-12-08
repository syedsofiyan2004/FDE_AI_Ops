import pytest
from pydantic import ValidationError

from tests.support import UNIT_TEST_DB_PASSWORD, make_settings


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434",
        "http://127.0.0.1:11434",
        "http://[::1]:11434",
        "http://host.docker.internal:11434",
        "http://ollama:11434",
        "http://LOCALHOST:11434",
    ],
)
def test_local_ollama_hosts_are_accepted(url: str) -> None:
    assert make_settings(ollama_base_url=url).ollama_base_url.port == 11434


@pytest.mark.parametrize(
    "url",
    [
        "http://ollama.com:11434",
        "http://10.0.0.5:11434",
        "https://localhost:11434",
        "http://localhost.example.com:11434",
    ],
)
def test_non_local_ollama_urls_are_rejected_at_start_up(url: str) -> None:
    with pytest.raises(ValidationError, match="OLLAMA_BASE_URL"):
        make_settings(ollama_base_url=url)


def test_allow_list_can_be_narrowed() -> None:
    with pytest.raises(ValidationError):
        make_settings(ollama_base_url="http://ollama:11434", ollama_allowed_hosts=["localhost"])


@pytest.mark.parametrize("url", ["http://localhost:16686", "http://jaeger:16686"])
def test_local_jaeger_query_hosts_are_accepted(url: str) -> None:
    assert make_settings(jaeger_query_url=url).jaeger_query_url_str == url


@pytest.mark.parametrize(
    "url", ["http://jaeger.example.com:16686", "https://localhost:16686", "http://10.0.0.5:16686"]
)
def test_non_local_jaeger_query_urls_are_rejected_at_start_up(url: str) -> None:
    with pytest.raises(ValidationError, match="JAEGER_QUERY_URL"):
        make_settings(jaeger_query_url=url)


def test_start_up_validation_errors_do_not_print_the_database_password() -> None:
    with pytest.raises(ValidationError) as caught:
        make_settings(
            ollama_base_url="http://ollama.com:11434", postgres_password=UNIT_TEST_DB_PASSWORD
        )

    assert UNIT_TEST_DB_PASSWORD not in str(caught.value)


def test_database_url_never_renders_the_password_by_default() -> None:
    settings = make_settings()

    assert UNIT_TEST_DB_PASSWORD not in str(settings.database_url)
    assert UNIT_TEST_DB_PASSWORD not in repr(settings)
