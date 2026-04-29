from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.repositories import keywords as keyword_repository
from app.services import fetch_rules_service


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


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
    editing_keyword = keyword_repository.get_keyword(editing_id) if editing_id else None
    return {
        **base_context(request, "Keywords"),
        "keywords": keyword_repository.list_keywords(),
        "editing_keyword": editing_keyword,
        "keyword_rule_defaults": fetch_rules_service.default_fetch_rules("keyword"),
        "message": message,
        "error": "",
    }


def wants_partial(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def render_panel(request: Request, message: str = "", editing_id: int | None = None) -> HTMLResponse:
    return templates.TemplateResponse(
        "keywords/_panel.html",
        panel_context(request, message=message, editing_id=editing_id),
    )


def redirect_to_keywords() -> RedirectResponse:
    return RedirectResponse(url="/keywords", status_code=303)


@router.get("/keywords")
def keywords_page(request: Request):
    return templates.TemplateResponse(
        "keywords/list.html",
        panel_context(request),
    )


@router.post("/keywords")
async def create_keyword(request: Request):
    form = await read_form(request)
    name = form.get("name", "").strip()

    if not name:
        return render_panel(request, message="Keyword name is required.")

    keyword_repository.create_keyword(
        name=name,
        topic=form.get("topic", ""),
        notes=form.get("notes", ""),
        **fetch_rules_service.parse_saved_rule_values(form),
    )

    if wants_partial(request):
        return render_panel(request, message="Keyword created.")
    return redirect_to_keywords()


@router.get("/keywords/{keyword_id}/edit")
def edit_keyword(request: Request, keyword_id: int):
    if keyword_repository.get_keyword(keyword_id) is None:
        return render_panel(request, message="Keyword not found.")
    return render_panel(request, editing_id=keyword_id)


@router.get("/keywords/new")
def new_keyword_form(request: Request):
    return render_panel(request)


@router.post("/keywords/{keyword_id}")
async def update_keyword(request: Request, keyword_id: int):
    form = await read_form(request)
    name = form.get("name", "").strip()

    if not name:
        return render_panel(request, message="Keyword name is required.", editing_id=keyword_id)

    keyword = keyword_repository.update_keyword(
        keyword_id=keyword_id,
        name=name,
        topic=form.get("topic", ""),
        notes=form.get("notes", ""),
        **fetch_rules_service.parse_saved_rule_values(form),
    )

    if keyword is None:
        return render_panel(request, message="Keyword not found.")

    if wants_partial(request):
        return render_panel(request, message="Keyword updated.")
    return redirect_to_keywords()


@router.post("/keywords/{keyword_id}/toggle")
def toggle_keyword(request: Request, keyword_id: int):
    keyword = keyword_repository.get_keyword(keyword_id)
    if keyword is None:
        return render_panel(request, message="Keyword not found.")

    keyword_repository.set_keyword_enabled(keyword_id, not keyword.enabled)

    if wants_partial(request):
        return render_panel(request, message="Keyword status updated.")
    return redirect_to_keywords()


@router.post("/keywords/{keyword_id}/delete")
def delete_keyword(request: Request, keyword_id: int):
    keyword_repository.delete_keyword(keyword_id)

    if wants_partial(request):
        return render_panel(request, message="Keyword deleted.")
    return redirect_to_keywords()
