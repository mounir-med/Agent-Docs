from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    file: str
    line: int | None = None


class Symbol(BaseModel):
    name: str
    kind: str
    signature: str = ""
    docstring: str = ""
    source: SourceRef
    confidence: str = "high"


class Endpoint(BaseModel):
    method: str
    path: str
    handler: str
    source: SourceRef
    parameters: list[str] = []
    parameter_details: list[dict[str, Any]] = []
    request_body: dict[str, Any] | None = None
    response_model: str | None = None
    declared_status_code: int | None = None
    confidence: str = "high"


class ProjectInfo(BaseModel):
    id: str
    name: str
    root_path: str | None = None
    created_at: str | None = None


class SourceFile(BaseModel):
    path: str
    size: int
    sha256: str
    language: str | None = None
    readable: bool = True


class Dependency(BaseModel):
    name: str
    version: str | None = None
    source: SourceRef | None = None


class DocumentationArtifact(BaseModel):
    id: str
    path: str
    title: str
    content: str
    provenance: str = "deterministic"


class DocumentationIssue(BaseModel):
    id: str
    kind: str
    severity: str
    message: str
    source: dict[str, Any] = {}
    resolved: bool = False


class GenerationHistory(BaseModel):
    id: str
    provider: str
    created_at: str


class ApplyDocumentsRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=100)


class UpdateChangeRequest(BaseModel):
    status: Literal["nouveau", "à examiner", "accepté", "corrigé", "ignoré", "résolu"]


class AnalysisResult(BaseModel):
    languages: dict[str, int]
    frameworks: list[str]
    dependencies: list[str]
    entry_points: list[str]
    files: list[dict[str, Any]]
    symbols: list[Symbol]
    endpoints: list[Endpoint]
    imports: list[dict[str, Any]] = []
    dependency_graph: dict[str, Any] = {}
    scripts: dict[str, str] = {}
    warnings: list[str] = []
    incremental: dict[str, Any] = {}
