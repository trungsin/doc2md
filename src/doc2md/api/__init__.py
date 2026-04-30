"""FastAPI service — public entrypoint is `create_app`."""

from doc2md.api.app import create_app
from doc2md.api.settings import ApiSettings

__all__ = ["ApiSettings", "create_app"]
