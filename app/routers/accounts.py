from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.repositories import accounts as account_repository
from app.repositories import fetch_runs as fetch_run_repository
from app.repositories import videos as video_repository
from app.services import fetch_rules_service


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def format_count(value: int | None) -> str:
    if value is None:
        return "-"
    return f"{value:,}"


templates.env.filters["count"] = format_count


async def read_form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def base_context(request: Request, title: str) -> dict:
    return {
        "request": request,
        "app_name": settings.app_name,
        "title": title,
    }


def panel_context(request: Request, message: str = "", editing_id: int | None = None) -> dict:
    editing_account = account_repository.get_account(editing_id) if editing_id else None
    video_counts = video_repository.count_videos_by_source("account")
    return {
        **base_context(request, "Accounts"),
        "accounts": account_repository.list_accounts(),
        "editing_account": editing_account,
        "account_rule_defaults": fetch_rules_service.default_fetch_rules("account"),
        "account_video_counts": video_counts,
        "message": message,
    }


def wants_partial(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def render_panel(request: Request, message: str = "", editing_id: int | None = None) -> HTMLResponse:
    return templates.TemplateResponse(
        "accounts/_panel.html",
        panel_context(request, message=message, editing_id=editing_id),
    )


def redirect_to_accounts() -> RedirectResponse:
    return RedirectResponse(url="/accounts", status_code=303)


@router.get("/accounts")
def accounts_page(request: Request):
    return templates.TemplateResponse(
        "accounts/list.html",
        panel_context(request),
    )


@router.get("/accounts/{account_id}")
def account_detail_page(request: Request, account_id: int, page: int = 1, sort: str = "recent"):
    account = account_repository.get_account(account_id)
    if account is None:
        return RedirectResponse(url="/accounts", status_code=303)

    video_items, total_videos = video_repository.list_videos_for_source(
        "account",
        account_id,
        sort=sort,
        page=page,
        page_size=10,
    )
    page = max(page, 1)
    page_size = 10
    total_pages = max((total_videos + page_size - 1) // page_size, 1)

    return templates.TemplateResponse(
        "accounts/detail.html",
        {
            **base_context(request, account.title),
            "account": account,
            "account_rule_defaults": fetch_rules_service.default_fetch_rules("account"),
            "fetch_runs": fetch_run_repository.list_fetch_runs_for_source("account", account_id, limit=10),
            "video_items": video_items,
            "video_total": total_videos,
            "video_page": page,
            "video_total_pages": total_pages,
            "video_sort": sort,
        },
    )


@router.post("/accounts")
async def create_account(request: Request):
    form = await read_form(request)
    title = form.get("title", "").strip()

    if not title:
        return render_panel(request, message="Account title is required.")

    account_repository.create_account(
        title=title,
        url=form.get("url", ""),
        topic=form.get("topic", ""),
        notes=form.get("notes", ""),
        channel_id=form.get("channel_id", ""),
        handle=form.get("handle", ""),
        **fetch_rules_service.parse_saved_rule_values(form),
    )

    if wants_partial(request):
        return render_panel(request, message="Account created.")
    return redirect_to_accounts()


@router.get("/accounts/{account_id}/edit")
def edit_account(request: Request, account_id: int):
    if account_repository.get_account(account_id) is None:
        return render_panel(request, message="Account not found.")
    return render_panel(request, editing_id=account_id)


@router.get("/accounts/new")
def new_account_form(request: Request):
    return render_panel(request)


@router.post("/accounts/{account_id}")
async def update_account(request: Request, account_id: int):
    form = await read_form(request)
    title = form.get("title", "").strip()

    if not title:
        return render_panel(request, message="Account title is required.", editing_id=account_id)

    account = account_repository.update_account(
        account_id=account_id,
        title=title,
        url=form.get("url", ""),
        topic=form.get("topic", ""),
        notes=form.get("notes", ""),
        channel_id=form.get("channel_id", ""),
        handle=form.get("handle", ""),
        **fetch_rules_service.parse_saved_rule_values(form),
    )

    if account is None:
        return render_panel(request, message="Account not found.")

    if wants_partial(request):
        return render_panel(request, message="Account updated.")
    return redirect_to_accounts()


@router.post("/accounts/{account_id}/toggle")
def toggle_account(request: Request, account_id: int):
    account = account_repository.get_account(account_id)
    if account is None:
        return render_panel(request, message="Account not found.")

    account_repository.set_account_enabled(account_id, not account.enabled)

    if wants_partial(request):
        return render_panel(request, message="Account status updated.")
    return redirect_to_accounts()


@router.post("/accounts/{account_id}/delete")
def delete_account(request: Request, account_id: int):
    account_repository.delete_account(account_id)

    if wants_partial(request):
        return render_panel(request, message="Account deleted.")
    return redirect_to_accounts()
