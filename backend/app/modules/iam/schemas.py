from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, SecretStr, StringConstraints

from app.modules.iam.permissions import Bundle, Permission

Username = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{2,63}$"
    ),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: Annotated[SecretStr, StringConstraints(min_length=1, max_length=128)]


class CreateLocalUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    display_name: DisplayName
    password: Annotated[SecretStr, StringConstraints(min_length=15, max_length=128)]


class Account(BaseModel):
    id: UUID
    username: str
    display_name: str
    disabled: bool
    bundles: tuple[Bundle, ...]


class CurrentUser(Account):
    permissions: tuple[Permission, ...]
    expires_at: datetime


class BundleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bundles: set[Bundle]


class BundleOption(BaseModel):
    id: Bundle
    label: str
    permissions: tuple[Permission, ...]


class AccountsResponse(BaseModel):
    users: list[Account]
    bundles: list[BundleOption]
