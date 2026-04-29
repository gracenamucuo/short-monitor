from math import ceil
from urllib.parse import parse_qs
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.repositories import videos as video_repository


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def format_count(value: int | None) -> str:
    if value is None:
        return "-"
    return f"{value:,}"


def format_duration(value: int | None) -> str:
    if value is None:
        return "-"
    minutes, seconds = divmod(value, 60)
    return f"{minutes}:{seconds:02d}"


def format_rate(numerator: int | None, denominator: int | None) -> str:
    if not numerator or not denominator:
        return "0.00%"
    return f"{numerator / denominator * 100:.2f}%"


templates.env.filters["count"] = format_count
templates.env.filters["duration"] = format_duration
templates.env.filters["rate"] = format_rate


def build_page_url(request: Request, page: int) -> str:
    params = dict(request.query_params)
    params["page"] = str(page)
    query = urlencode({key: value for key, value in params.items() if value != ""})
    return f"/videos?{query}" if query else "/videos"


async def read_form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def render_video_detail_content(
    request: Request,
    video_id: int,
    editing_note: bool = False,
) -> HTMLResponse:
    item = video_repository.get_video_item(video_id)
    if item is None:
        return HTMLResponse("<div class=\"empty-state\">Video not found.</div>", status_code=404)

    return templates.TemplateResponse(
        "videos/_detail_content.html",
        {
            "request": request,
            "item": item,
            "editing_note": editing_note,
        },
    )


def render_video_item(request: Request, video_id: int) -> HTMLResponse:
    item = video_repository.get_video_item(video_id)
    if item is None:
        return HTMLResponse("<div class=\"empty-state\">Video not found.</div>", status_code=404)

    return templates.TemplateResponse(
        "videos/_video_item.html",
        {
            "request": request,
            "item": item,
            "editing_note": False,
        },
    )


def parse_int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def parse_percent(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed / 100 if parsed >= 0 else None


@router.get("/videos")
def videos_page(
    request: Request,
    source_type: str = "",
    source_q: str = "",
    is_short: str = "",
    favorite: str = "all",
    status: str = "all",
    min_views: str = "",
    min_like_rate: str = "",
    recent_days: str = "",
    q: str = "",
    channel_q: str = "",
    sort: str = "recent",
    page: int = 1,
):
    page_size = 20
    items, total = video_repository.search_videos(
        source_type=source_type,
        source_q=source_q,
        is_short=is_short,
        favorite=favorite,
        status=status,
        min_views=parse_int(min_views),
        min_like_rate=parse_percent(min_like_rate),
        recent_days=parse_int(recent_days),
        q=q,
        channel_q=channel_q,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    total_pages = max(ceil(total / page_size), 1)
    page = min(max(page, 1), total_pages)
    if total > 0 and not items:
        items, total = video_repository.search_videos(
            source_type=source_type,
            source_q=source_q,
            is_short=is_short,
            favorite=favorite,
            status=status,
            min_views=parse_int(min_views),
            min_like_rate=parse_percent(min_like_rate),
            recent_days=parse_int(recent_days),
            q=q,
            channel_q=channel_q,
            sort=sort,
            page=page,
            page_size=page_size,
        )

    return templates.TemplateResponse(
        "videos/list.html",
        {
            "request": request,
            "app_name": settings.app_name,
            "title": "Videos",
            "items": items,
            "total": total,
            "page": page,
            "total_pages": total_pages,
            "has_previous": page > 1,
            "has_next": page < total_pages,
            "previous_url": build_page_url(request, page - 1),
            "next_url": build_page_url(request, page + 1),
            "filters": {
                "source_type": source_type,
                "source_q": source_q,
                "is_short": is_short,
                "favorite": favorite,
                "status": status,
                "min_views": min_views,
                "min_like_rate": min_like_rate,
                "recent_days": recent_days,
                "q": q,
                "channel_q": channel_q,
                "sort": sort,
            },
            "has_filters": any(
                [
                    source_type,
                    source_q,
                    is_short,
                    favorite not in ("", "all"),
                    status not in ("", "all"),
                    min_views,
                    min_like_rate,
                    recent_days,
                    q,
                    channel_q,
                ]
            ),
        },
    )


@router.get("/videos/{video_id}")
def video_detail_page(request: Request, video_id: int):
    item = video_repository.get_video_item(video_id)
    if item is None:
        return RedirectResponse(url="/videos", status_code=303)

    return templates.TemplateResponse(
        "videos/detail.html",
        {
            "request": request,
            "app_name": settings.app_name,
            "title": item["video"].title,
            "item": item,
            "editing_note": False,
        },
    )


@router.post("/videos/{video_id}/favorite")
async def toggle_favorite(request: Request, video_id: int):
    form = await read_form(request)
    is_favorite = form.get("is_favorite") == "1"
    video_repository.set_favorite(video_id, is_favorite)

    if request.headers.get("HX-Request") == "true":
        if form.get("view") == "detail":
            return render_video_detail_content(request, video_id)
        return render_video_item(request, video_id)
    redirect_to = form.get("redirect_to") or "/videos"
    return RedirectResponse(url=redirect_to, status_code=303)


@router.post("/videos/{video_id}/status")
async def update_status(request: Request, video_id: int):
    form = await read_form(request)
    video_repository.set_status(video_id, form.get("status", "new"))

    if request.headers.get("HX-Request") == "true":
        if form.get("view") == "detail":
            return render_video_detail_content(request, video_id)
        return render_video_item(request, video_id)
    redirect_to = form.get("redirect_to") or "/videos"
    return RedirectResponse(url=redirect_to, status_code=303)


@router.get("/videos/{video_id}/note/edit")
def edit_note(request: Request, video_id: int, view: str = ""):
    if view == "detail":
        return render_video_detail_content(request, video_id, editing_note=True)

    item = video_repository.get_video_item(video_id)
    if item is None:
        return HTMLResponse("<div class=\"empty-state\">Video not found.</div>", status_code=404)

    return templates.TemplateResponse(
        "videos/_video_item.html",
        {
            "request": request,
            "item": item,
            "editing_note": True,
        },
    )


@router.get("/videos/{video_id}/row")
def video_row(request: Request, video_id: int, view: str = ""):
    if view == "detail":
        return render_video_detail_content(request, video_id)
    return render_video_item(request, video_id)


@router.post("/videos/{video_id}/note")
async def update_note(request: Request, video_id: int):
    form = await read_form(request)
    video_repository.set_note(video_id, form.get("note", ""))

    if request.headers.get("HX-Request") == "true":
        if form.get("view") == "detail":
            return render_video_detail_content(request, video_id)
        return render_video_item(request, video_id)
    redirect_to = form.get("redirect_to") or "/videos"
    return RedirectResponse(url=redirect_to, status_code=303)
