from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.modules.iam.http import Services, require_permission
from app.modules.iam.permissions import Permission
from app.modules.iam.schemas import CurrentUser
from app.modules.trace_query.schemas import TraceDetail, TraceSearchParams, TraceSearchResult

router = APIRouter(tags=["traces"])
Reader = Annotated[CurrentUser, Depends(require_permission(Permission.TRACES_READ))]
TraceId = Annotated[str, Path(pattern=r"^[0-9a-fA-F]{32}$")]


@router.get("/traces")
async def search(
    params: Annotated[TraceSearchParams, Query()], services: Services, _: Reader
) -> TraceSearchResult:
    return await services.traces.search(params)


@router.get("/traces/{trace_id}")
async def trace(trace_id: TraceId, services: Services, _: Reader) -> TraceDetail:
    return await services.traces.get(trace_id.lower())
