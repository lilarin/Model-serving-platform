from fastapi import APIRouter, Request

from app.schemas.documentation import (
    DocsCard,
    DocsCodeBlock,
    DocsDocument,
    DocsNavigationItem,
    DocsSection,
)

router = APIRouter()


@router.get("/docs", response_model=DocsDocument)
async def documentation(request: Request) -> DocsDocument:
    api_base = f"{str(request.base_url).rstrip('/')}/v1"
    return DocsDocument(
        title="Build on one model runtime.",
        eyebrow="Platform developer documentation",
        intro=(
            "Choose a managed model, connect your data, publish a revision, "
            "and call it through one OpenAI-compatible endpoint."
        ),
        navigation=[
            DocsNavigationItem(id="overview", label="Overview", group="Start here"),
            DocsNavigationItem(
                id="capabilities", label="Capabilities", group="Platform"
            ),
            DocsNavigationItem(id="models", label="Model catalog", group="Platform"),
            DocsNavigationItem(id="data", label="Usage and data", group="Platform"),
            DocsNavigationItem(
                id="api-reference", label="API reference", group="Build"
            ),
            DocsNavigationItem(id="integrate", label="Integrate", group="Build"),
        ],
        quickstart=DocsSection(
            id="integrate-openai",
            eyebrow="OpenAI SDK",
            title="Python example",
            body=(
                "Install openai, then set PLATFORM_API_KEY and PLATFORM_MODEL to your "
                "developer key and an enabled deployment name."
            ),
            code=DocsCodeBlock(
                language="Python · OpenAI SDK",
                content=(
                    "import os\n"
                    "from openai import OpenAI\n\n"
                    "client = OpenAI(\n"
                    f'    base_url="{api_base}",\n'
                    '    api_key=os.environ["PLATFORM_API_KEY"],\n'
                    ")\n\n"
                    "response = client.chat.completions.create(\n"
                    '    model=os.environ["PLATFORM_MODEL"],\n'
                    '    messages=[{"role": "user", "content": "Hello"}],\n'
                    "    max_completion_tokens=128,\n"
                    "    stream=True,\n"
                    ")\n\n"
                    "for chunk in response:\n"
                    "    content = chunk.choices[0].delta.content\n"
                    "    if content:\n"
                    '        print(content, end="", flush=True)'
                ),
            ),
        ),
        sections=[
            DocsSection(
                id="models",
                eyebrow="02 / Model catalog",
                title="Choose a deployment by capability, not by infrastructure.",
                body=(
                    "The catalog exposes tenant-visible deployments and their stable "
                    "names. Behind each name is a registered model revision with a "
                    "repeatable runtime configuration."
                ),
                cards=[
                    DocsCard(
                        title="Registered models",
                        body=(
                            "Expose approved model revisions through a stable "
                            "deployment name."
                        ),
                    ),
                    DocsCard(
                        title="Stable revisions",
                        body=(
                            "Promote a new revision without changing the client "
                            "endpoint."
                        ),
                    ),
                    DocsCard(
                        title="Bounded execution",
                        body=(
                            "Pass work through the queue and workers with controlled "
                            "concurrency."
                        ),
                    ),
                ],
            ),
            DocsSection(
                id="data",
                eyebrow="03 / Inference data",
                title="Keep inference and usage accountable.",
                body=(
                    "Every request is scoped to a tenant and processed through the "
                    "platform API. The runtime records reservation, completion "
                    "usage and "
                    "operational events without exposing internal services."
                ),
                cards=[
                    DocsCard(
                        title="Request controls",
                        body=(
                            "Set the model, messages and supported generation "
                            "parameters per request."
                        ),
                    ),
                    DocsCard(
                        title="Usage ledger",
                        body=(
                            "Reserve available tokens before work and settle against "
                            "actual usage."
                        ),
                    ),
                    DocsCard(
                        title="Tenant boundary",
                        body=(
                            "Keep credentials, deployments and usage isolated per "
                            "tenant."
                        ),
                    ),
                ],
            ),
            DocsSection(
                id="integrate",
                eyebrow="05 / Integrate",
                title="Use the public API from any supported stack.",
                body=(
                    "Install with pip install openai or pip install langchain-openai. "
                    "Set PLATFORM_API_KEY to your developer key and "
                    "PLATFORM_MODEL to a deployment returned by the model catalog. "
                    "Both examples use "
                    "the configured platform API URL."
                ),
                code=DocsCodeBlock(
                    language="Python · LangChain",
                    content=(
                        "import os\n"
                        "from langchain_openai import ChatOpenAI\n\n"
                        "model = ChatOpenAI(\n"
                        f'    base_url="{api_base}",\n'
                        '    api_key=os.environ["PLATFORM_API_KEY"],\n'
                        '    model=os.environ["PLATFORM_MODEL"],\n'
                        "    max_tokens=128,\n"
                        "    streaming=True,\n"
                        "    use_responses_api=False,\n"
                        ")\n\n"
                        'for chunk in model.stream("Hello"):\n'
                        '    print(chunk.content, end="", flush=True)'
                    ),
                ),
            ),
        ],
        capabilities=[
            DocsCard(
                title="Model registry",
                body="Versions, artifacts and deployment revisions stay traceable.",
            ),
            DocsCard(
                title="Managed inference",
                body="Queue and schedule requests behind one compatible endpoint.",
            ),
            DocsCard(
                title="Deployment revisions",
                body=(
                    "Promote a registered revision without changing the client "
                    "endpoint."
                ),
            ),
            DocsCard(
                title="Usage controls",
                body=(
                    "Balances, reservations and token settlement are visible per "
                    "tenant."
                ),
            ),
        ],
        languages=["Python", "JavaScript", "TypeScript", "Java", "Go", ".NET"],
        frameworks=[
            "OpenAI SDK",
            "LangChain",
            "LlamaIndex",
            "LiteLLM",
            "Semantic Kernel",
        ],
    )
