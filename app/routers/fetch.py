from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from urllib.parse import quote
from urllib.parse import parse_qs

from app.config import settings
from app.repositories import accounts as account_repository
from app.repositories import fetch_runs as fetch_run_repository
from app.repositories import keywords as keyword_repository
from app.services import fetch_service
from app.services import fetch_rules_service


router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


async def read_form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def _enabled_count(items) -> int:
    return sum(1 for item in items if item.enabled)


def _run_fetch(form: dict[str, str]):
    source_type = form.get("source_type", "keyword")
    provider = form.get("provider", "mock")
    scope = form.get("scope", "all")
    source_id_value = form.get("source_id", "").strip()
    source_id = int(source_id_value) if scope == "single" and source_id_value else None
    rule_overrides = fetch_rules_service.parse_fetch_rule_overrides(source_type, form)
    fixed_rules = None
    if "rules_override_fields" not in form:
        fixed_rules = fetch_rules_service.parse_fetch_rules(source_type, form)

    if source_type == "account":
        return fetch_service.run_accounts(
            provider=provider,
            source_id=source_id,
            rules=fixed_rules,
            rule_overrides=rule_overrides,
        )

    return fetch_service.run_keywords(
        provider=provider,
        source_id=source_id,
        rules=fixed_rules,
        rule_overrides=rule_overrides,
    )


def _source_rule_profiles(source_type: str, sources: list) -> dict[int, dict]:
    profiles: dict[int, dict] = {}
    for source in sources:
        rules = fetch_rules_service.resolve_fetch_rules(source_type, source=source)
        profiles[source.id] = {
            "rules": fetch_rules_service.form_rule_values(rules),
            "origin": fetch_rules_service.resolve_rule_origin(source_type, source=source),
        }
    return profiles


def fetch_context(request: Request, message: str = "") -> dict:
    keywords = keyword_repository.list_keywords()
    accounts = account_repository.list_accounts()
    keyword_rules = fetch_rules_service.default_fetch_rules("keyword")
    account_rules = fetch_rules_service.default_fetch_rules("account")
    return {
        "request": request,
        "app_name": settings.app_name,
        "title": "Fetch",
        "message": message or request.query_params.get("message", ""),
        "keyword_count": len(keywords),
        "enabled_keyword_count": _enabled_count(keywords),
        "account_count": len(accounts),
        "enabled_account_count": _enabled_count(accounts),
        "fetch_runs": fetch_run_repository.list_fetch_runs(limit=20),
        "youtube_api_configured": bool(settings.youtube_api_key),
        "youtube_keyword_max_results": settings.youtube_keyword_max_results,
        "youtube_account_max_results": settings.youtube_account_max_results,
        "enabled_keywords": [keyword for keyword in keywords if keyword.enabled],
        "enabled_accounts": [account for account in accounts if account.enabled],
        "rules_defaults": keyword_rules,
        "keyword_rules_defaults": keyword_rules,
        "account_rules_defaults": account_rules,
        "keyword_rule_profiles": _source_rule_profiles(
            "keyword", [keyword for keyword in keywords if keyword.enabled]
        ),
        "account_rule_profiles": _source_rule_profiles(
            "account", [account for account in accounts if account.enabled]
        ),
        "keyword_system_rule_values": fetch_rules_service.form_rule_values(keyword_rules),
        "account_system_rule_values": fetch_rules_service.form_rule_values(account_rules),
    }


@router.get("/fetch")
def fetch_page(request: Request):
    return templates.TemplateResponse("fetch/index.html", fetch_context(request))


@router.post("/fetch/run")
async def run_fetch(request: Request):
    form = await read_form(request)
    summary = _run_fetch(form)
    return RedirectResponse(url=f"/fetch?message={quote(summary.message)}", status_code=303)


@router.post("/fetch/keywords/run")
async def run_keywords(request: Request):
    form = await read_form(request)
    form["source_type"] = "keyword"
    form["scope"] = "single" if form.get("source_id", "").strip() else "all"
    summary = _run_fetch(form)
    return RedirectResponse(url=f"/fetch?message={quote(summary.message)}", status_code=303)


@router.post("/fetch/accounts/run")
async def run_accounts(request: Request):
    form = await read_form(request)
    form["source_type"] = "account"
    form["scope"] = "single" if form.get("source_id", "").strip() else "all"
    summary = _run_fetch(form)
    return RedirectResponse(url=f"/fetch?message={quote(summary.message)}", status_code=303)
