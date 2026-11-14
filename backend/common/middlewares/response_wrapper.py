from collections.abc import Awaitable, Callable
from functools import wraps
from typing import ParamSpec, TypeVar

from common.schemas.responses import UniformResponseSchema

P = ParamSpec("P")
T = TypeVar("T")


def wrap_response(
    endpoint: Callable[P, Awaitable[T]],
) -> Callable[P, Awaitable[UniformResponseSchema[T]]]:
    @wraps(endpoint)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> UniformResponseSchema[T]:
        result = await endpoint(*args, **kwargs)
        return UniformResponseSchema(success=True, data=result)

    return wrapper
