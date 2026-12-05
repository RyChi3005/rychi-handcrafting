from fastapi import FastAPI

from app.api.admin import router as admin_router
from app.api.assist import router as assist_router
from app.api.public import router as public_router

app = FastAPI(title="RyChi backend")
app.include_router(admin_router)
app.include_router(assist_router)
app.include_router(public_router)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}
