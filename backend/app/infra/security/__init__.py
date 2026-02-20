from fastapi import HTTPException, Request, status

from app.infra.config import settings


class InvalidAPIKeyError(HTTPException):

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


def verify_api_key(request: Request) -> str:
    api_key = request.headers.get("X-API-Key")
    if not api_key:
        raise InvalidAPIKeyError()

    if api_key not in settings.api_keys:
        raise InvalidAPIKeyError()

    return api_key
