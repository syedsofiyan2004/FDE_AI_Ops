"""Provision local synthetic accounts; passwords are never command-line arguments."""

import argparse
import asyncio
import sys
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from pydantic import SecretStr, ValidationError

from app.core.config import get_settings
from app.db.session import create_db_engine, create_session_factory
from app.modules.iam.schemas import CreateLocalUser
from app.modules.iam.service import AccountConflictError, IdentityService


async def _create(data: CreateLocalUser, *, bootstrap: bool) -> None:
    engine = create_db_engine(get_settings().application_database_url)
    try:
        identity = IdentityService(create_session_factory(engine))
        await identity.create_local_user(data, bootstrap_admin=bootstrap)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["bootstrap-admin", "create-user"])
    parser.add_argument("username")
    parser.add_argument("--display-name")
    parser.add_argument("--password-stdin", action="store_true", help="Read one line from stdin")
    args = parser.parse_args()
    try:
        if args.password_stdin:
            password = sys.stdin.readline(132).rstrip("\r\n")
        else:
            with catch_warnings():
                simplefilter("error", GetPassWarning)
                password = getpass("Password: ")
                if password != getpass("Confirm password: "):
                    raise SystemExit("Passwords did not match.")
        data = CreateLocalUser(
            username=args.username,
            display_name=args.display_name or args.username,
            password=SecretStr(password),
        )
        asyncio.run(_create(data, bootstrap=args.command == "bootstrap-admin"))
    except (GetPassWarning, EOFError):
        raise SystemExit(
            "Use a terminal with hidden input or supply the password on stdin."
        ) from None
    except ValidationError:
        raise SystemExit(
            "Use a 3-64 character local username, a display name, and a 15-128 character password."
        ) from None
    except AccountConflictError as exc:
        raise SystemExit(exc.public_message) from None
    except Exception as exc:
        raise SystemExit(f"Account setup failed ({type(exc).__name__}).") from None
    print("Local account created.")


if __name__ == "__main__":
    main()
