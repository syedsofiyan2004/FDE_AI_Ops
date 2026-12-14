"""A minimal pgvector column type: values travel as bound text and are cast by PostgreSQL."""

import math
from collections.abc import Sequence
from typing import Any

from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.engine import Dialect
from sqlalchemy.types import UserDefinedType


def vector_literal(values: Sequence[float]) -> str:
    if not values or not all(math.isfinite(value) for value in values):
        raise ValueError("vectors must be non-empty and finite")
    return "[" + ",".join(repr(float(value)) for value in values) + "]"


def parse_vector(text: str) -> tuple[float, ...]:
    body = text.strip()
    if not (body.startswith("[") and body.endswith("]")):
        raise ValueError("unexpected vector text")
    return tuple(float(item) for item in body[1:-1].split(",") if item)


class Vector(UserDefinedType[tuple[float, ...]]):
    cache_ok = True

    def get_col_spec(self, **_: Any) -> str:
        return "vector"

    def bind_processor(self, dialect: Dialect) -> Any:
        def process(value: Sequence[float] | None) -> str | None:
            return None if value is None else vector_literal(value)

        return process

    def result_processor(self, dialect: Dialect, coltype: object) -> Any:
        def process(value: str | None) -> tuple[float, ...] | None:
            return None if value is None else parse_vector(value)

        return process


# Reflection (schema drift checks) recognises the column instead of reporting an unknown type.
ischema_names["vector"] = Vector
