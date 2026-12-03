import asyncio
from functools import wraps

import typer

from dauber.core.credentials import CredentialError


def async_command(func):
    """Bridge decorator: call an async function from a sync Typer command.

    Credential problems surface as a one-line stderr message and exit 1
    instead of a traceback.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return asyncio.run(func(*args, **kwargs))
        except CredentialError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from None

    return wrapper
