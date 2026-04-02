from fastapi import Request
from fastapi.responses import JSONResponse


class AssetDBError(Exception):
    """Base application error."""
    status_code: int = 500
    detail: str = "Internal server error"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.__class__.detail
        super().__init__(self.detail)


class NotFoundError(AssetDBError):
    status_code = 404
    detail = "Resource not found"


class ConflictError(AssetDBError):
    status_code = 409
    detail = "Resource already exists"


class ValidationError(AssetDBError):
    status_code = 422
    detail = "Validation failed"


async def assetdb_exception_handler(request: Request, exc: AssetDBError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
