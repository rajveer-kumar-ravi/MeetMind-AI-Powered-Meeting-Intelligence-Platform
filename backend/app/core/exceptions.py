"""Custom application exceptions and FastAPI handlers."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse


class MeetMindError(Exception):
    """Base domain exception."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ResourceNotFoundError(MeetMindError):
    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            f"{resource} '{resource_id}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class PermissionDeniedError(MeetMindError):
    def __init__(self, message: str = "You do not have permission to access this resource."):
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN)


class ValidationError(MeetMindError):
    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class DuplicateJobError(MeetMindError):
    def __init__(self, message: str = "A processing job is already active for this meeting."):
        super().__init__(message, status_code=status.HTTP_409_CONFLICT)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(MeetMindError)
    async def meetmind_exception_handler(request: Request, exc: MeetMindError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )
