from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from urllib.parse import parse_qs

from app.config import settings
from app.services import scheduler_service


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


async def read_form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def template_context(request: Request, title: str) -> dict:
    return {
        "request": request,
        "app_name": settings.app_name,
        "title": title,
    }


@router.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse(url="/videos", status_code=307)


@router.get("/settings")
def settings_page(request: Request):
    auto_fetch_settings = scheduler_service.get_auto_fetch_settings()
    scheduler_status = scheduler_service.scheduler_status()
    return templates.TemplateResponse(
        "settings/index.html",
        {
            **template_context(request, "Settings"),
            "message": request.query_params.get("message", ""),
            "debug": settings.debug,
            "database_path": settings.database_path,
            "youtube_api_configured": bool(settings.youtube_api_key),
            "auto_fetch_settings": auto_fetch_settings,
            "scheduler_status": scheduler_status,
        },
    )


@router.post("/settings")
async def update_settings(request: Request):
    form = await read_form(request)
    enabled = form.get("auto_fetch_enabled", "false") == "true"
    keyword_interval = _parse_positive_int(
        form.get("keyword_interval_minutes"),
        settings.auto_fetch_keyword_interval_minutes,
    )
    account_interval = _parse_positive_int(
        form.get("account_interval_minutes"),
        settings.auto_fetch_account_interval_minutes,
    )
    scheduler_service.update_auto_fetch_settings(
        enabled=enabled,
        keyword_interval_minutes=keyword_interval,
        account_interval_minutes=account_interval,
    )
    return RedirectResponse(url="/settings?message=Auto%20fetch%20settings%20saved.", status_code=303)


def _parse_positive_int(value: str | None, default: int) -> int:
    try:
        parsed = int((value or "").strip())
    except ValueError:
        return default
    return parsed if parsed > 0 else default
