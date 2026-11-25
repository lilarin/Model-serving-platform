import httpx
from common.schemas.runtime import RuntimeTokenizeRequest, RuntimeTokenizeResponse
from pydantic import BaseModel, ConfigDict

from src.exceptions.catalog import TokenizationError


class RuntimeModel(BaseModel):
    id: str


class RuntimeModelList(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data: list[RuntimeModel]


class RuntimeTokenCount(BaseModel):
    model_config = ConfigDict(extra="ignore")

    count: int
    tokens: list[int]


class HttpRuntimeTokenizer:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def is_model_ready(self, endpoint: str, model: str) -> bool:
        try:
            response = await self._http.get(f"{endpoint}/models")
            if not response.is_success:
                return False
            payload = RuntimeModelList.model_validate(response.json())
            return any(item.id == model for item in payload.data)
        except (httpx.HTTPError, ValueError):
            return False

    async def tokenize(
        self, endpoint: str, model: str, request: RuntimeTokenizeRequest
    ) -> RuntimeTokenizeResponse:
        response = await self._http.post(
            f"{endpoint.removesuffix('/v1')}/tokenize",
            headers={"Connection": "close"},
            json={
                "model": model,
                "messages": [message.model_dump() for message in request.messages],
                "add_generation_prompt": True,
                "add_special_tokens": False,
            },
        )
        response.raise_for_status()
        result = RuntimeTokenCount.model_validate(response.json())
        if result.count != len(result.tokens):
            raise TokenizationError("model tokenizer returned inconsistent counts")
        return RuntimeTokenizeResponse(schema_version="v1", count=result.count)
