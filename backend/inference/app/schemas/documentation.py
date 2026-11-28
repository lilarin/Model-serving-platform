from pydantic import BaseModel


class DocsCard(BaseModel):
    title: str
    body: str


class DocsCodeBlock(BaseModel):
    language: str
    content: str


class DocsSection(BaseModel):
    id: str
    eyebrow: str
    title: str
    body: str
    cards: list[DocsCard] = []
    code: DocsCodeBlock | None = None


class DocsNavigationItem(BaseModel):
    id: str
    label: str
    group: str


class DocsDocument(BaseModel):
    title: str
    eyebrow: str
    intro: str
    navigation: list[DocsNavigationItem]
    quickstart: DocsSection
    sections: list[DocsSection]
    capabilities: list[DocsCard]
    languages: list[str]
    frameworks: list[str]
