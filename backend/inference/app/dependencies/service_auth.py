import hmac
from typing import Annotated

from fastapi import Header, HTTPException, Request, status


async def authorize_service_request(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    scheme, separator, token = (authorization or "").partition(" ")
    expected = (
        request.app.state.runtime.settings.internal_auth_secret.get_secret_value()
    )
    if (
        scheme.lower() != "bearer"
        or not separator
        or not hmac.compare_digest(token, expected)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
