from fastapi import FastAPI

app = FastAPI(title="ISCP DP", version="0.1.0", docs_url=None, redoc_url=None)

@app.get("/api/dp/v1/health")
def health() -> dict[str, str]:
    """Process liveness only. Database readiness is checked separately."""
    return {"service": "iscp-dp", "status": "ok", "environment": "demo"}

import os
from uuid import UUID
from typing import Literal
from fastapi import Header, HTTPException, Response
from pydantic import BaseModel, Field
from psycopg import OperationalError
from app.shared.flow import command

class Request(BaseModel):
    model: str = Field(pattern=r"^[A-Z0-9-]{1,48}$")
    action: Literal["list","submit","approve","publish","export"]
    id: UUID | None = None
    rev: int | None = Field(default=None, ge=1)

@app.post("/api/dp/v1/demo/reviews")
def reviews(body: Request, response: Response, x_demo_actor: str = Header(pattern=r"^[a-z]{1,20}$")):
    if os.getenv("DP_ENV") != "demo":
        raise HTTPException(404)
    try:
        response.status_code, data = command(x_demo_actor,body.model,body.action,body.id,body.rev)
    except (KeyError,RuntimeError,OSError,OperationalError):
        raise HTTPException(503, "Demo database unavailable") from None
    return data

from app.modules.products import router as products_router
app.include_router(products_router)

from app.modules.mapping import router as mapping_router
app.include_router(mapping_router)

from app.modules.imports import router as imports_router
app.include_router(imports_router)

from app.modules.approval import router as approval_router
app.include_router(approval_router)

from app.modules.reports import router as reports_router
app.include_router(reports_router)

from app.modules.resolution import router as resolution_router
app.include_router(resolution_router)

from app.modules.sales import router as sales_router
app.include_router(sales_router)
