"""Fetch real GitHub user, repository, language, fork, and contribution data."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any

USER_AGENT = "ay178-profile-builder"


def get_github_token() -> str | None:
    """Return GITHUB_TOKEN from env or `gh auth token` if available."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return None


def _http_get(url: str, token: str | None = None, accept: str = "application/vnd.github+json") -> str:
    headers = {"User-Agent": USER_AGENT, "Accept": accept}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_post_graphql(query: str, variables: dict[str, Any], token: str) -> dict[str, Any]:
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _clean_line(text: str, max_len: int = 84) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[`*_>#~]+", " ", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip(" -:|")
    if len(text) > max_len:
        # Prefer ending cleanly at a sentence boundary if the first sentence is substantial
        dot_idx = text.find(". ")
        if 34 <= dot_idx <= max_len - 1:
            return text[: dot_idx + 1]
        cut = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:")
        return (cut if cut else text[: max_len - 1]) + "…"
    return text


def infer_repo_description(owner: str, repo: dict[str, Any], token: str | None) -> str:
    """Derive a concise one-line description from repo contents when none is set."""
    existing = (repo.get("description") or "").strip()
    if existing:
        return _clean_line(existing)

    name = repo["name"]
    branch = repo.get("default_branch") or "main"
    raw_base = f"https://raw.githubusercontent.com/{owner}/{name}/{branch}"

    # Probe READMEs on raw.githubusercontent.com (does not consume core REST quota)
    readme_candidates = ["README.md", "readme.md", f"{name.lower()}/README.md", "docs/README.md"]
    for rpath in readme_candidates:
        try:
            md = _http_get(f"{raw_base}/{rpath}", None, accept="text/plain")
            lines = [ln.strip() for ln in md.splitlines()]
            title = ""
            subtitle = ""
            para_lines = []
            for ln in lines:
                if not ln:
                    if para_lines:
                        break
                    continue
                if ln.startswith("[![") or ln.startswith("![") or ln.startswith("---") or ln.startswith("```"):
                    continue
                if ln.startswith("#"):
                    cleaned = _clean_line(ln.lstrip("# "))
                    if not title:
                        title = cleaned
                    elif not subtitle and len(cleaned) >= 18:
                        subtitle = cleaned
                    continue
                if ln.startswith(">") and "status" in ln.lower():
                    continue
                para_lines.append(ln)
                if len(" ".join(para_lines)) >= 75:
                    break
            para = _clean_line(" ".join(para_lines))
            if title and subtitle and len(f"{title} — {subtitle}") <= 84:
                return _clean_line(f"{title} — {subtitle}")
            if para and len(para) >= 24:
                return para
            if title and len(title) >= 12:
                return title
        except Exception:
            continue

    # Next.js app/layout.js metadata description fallback
    for layout_path in ("app/layout.js", "app/layout.tsx", "src/app/layout.tsx"):
        try:
            js = _http_get(f"{raw_base}/{layout_path}", None, accept="text/plain")
            m = re.search(r"description\s*:\s*['\"]([^'\"]{12,140})['\"]", js)
            if m:
                return _clean_line(m.group(1))
        except Exception:
            continue

    # package.json description
    try:
        pkg = json.loads(_http_get(f"{raw_base}/package.json", None, accept="text/plain"))
        desc = (pkg.get("description") or "").strip()
        if desc and "template" not in desc.lower():
            return _clean_line(desc)
    except Exception:
        pass

    # index.html title + detected stack
    try:
        html = _http_get(f"{raw_base}/index.html", None, accept="text/plain")
        m = re.search(r"<title>([^<]+)</title>", html, re.I)
        if m:
            title = _clean_line(unescape(m.group(1)))
            deps = []
            for lib, label in [("react", "React"), ("chart.js", "Chart.js"), ("socket.io", "Socket.io")]:
                if lib in html.lower():
                    deps.append(label)
            if deps:
                return _clean_line(f"{title} ({', '.join(deps)})")
            return title
    except Exception:
        pass

    lang = repo.get("language") or "Software"
    return _clean_line(f"{lang} project in {name}")


def _parse_contributions_html(username: str) -> tuple[int, list[tuple[str, int]]]:
    """Fetch public GitHub contributions calendar HTML and extract year total + daily counts."""
    html = _http_get(f"https://github.com/users/{username}/contributions", accept="text/html")

    total = 0
    m_total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if m_total:
        total = int(m_total.group(1).replace(",", ""))

    # Map component id -> date
    id_to_date: dict[str, str] = {}
    for m in re.finditer(
        r'id="(contribution-day-component-[^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"',
        html,
    ):
        id_to_date[m.group(1)] = m.group(2)

    # Fallback attribute order
    if not id_to_date:
        for m in re.finditer(
            r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-[^"]+)"',
            html,
        ):
            id_to_date[m.group(2)] = m.group(1)

    date_counts: dict[str, int] = {d: 0 for d in id_to_date.values()}
    for m in re.finditer(
        r'for="(contribution-day-component-[^"]+)"[^>]*>\s*([^<]+?)\s*<',
        html,
    ):
        comp_id, tip = m.group(1), m.group(2)
        d = id_to_date.get(comp_id)
        if not d:
            continue
        m_num = re.match(r"(\d+)\s+contributions?", tip.strip())
        date_counts[d] = int(m_num.group(1)) if m_num else 0

    if not date_counts:
        # Level-only fallback if tooltip structure ever shifts
        for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html):
            date_counts[m.group(1)] = int(m.group(2))

    if total == 0 and date_counts:
        total = sum(date_counts.values())

    sorted_days = sorted(date_counts.items())
    return total, sorted_days


def _fetch_via_graphql(username: str, token: str) -> dict[str, Any]:
    today = datetime.now(timezone.utc).date()
    from_dt = (today - timedelta(days=364)).strftime("%Y-%m-%dT00:00:00Z")
    to_dt = today.strftime("%Y-%m-%dT23:59:59Z")

    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        login
        name
        bio
        company
        location
        websiteUrl
        twitterUsername
        createdAt
        followers { totalCount }
        repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            description
            isFork
            url
            stargazerCount
            forkCount
            pushedAt
            defaultBranchRef { name }
            primaryLanguage { name color }
            languages(first: 15, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
            forks(first: 100, orderBy: {field: CREATED_AT, direction: ASC}) {
              nodes { createdAt }
            }
          }
        }
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    resp = _http_post_graphql(query, {"login": username, "from": from_dt, "to": to_dt}, token)
    if "errors" in resp or not resp.get("data", {}).get("user"):
        raise RuntimeError(f"GraphQL failed: {resp.get('errors')}")

    u = resp["data"]["user"]
    all_nodes = u["repositories"]["nodes"]
    repos = []
    lang_totals: dict[str, int] = {}
    fork_dates: list[str] = []

    for node in all_nodes:
        is_fork = bool(node["isFork"])
        langs = {e["node"]["name"]: e["size"] for e in node.get("languages", {}).get("edges", [])}
        if not is_fork:
            for lname, lbytes in langs.items():
                lang_totals[lname] = lang_totals.get(lname, 0) + lbytes
        for fn in node.get("forks", {}).get("nodes", []):
            if fn.get("createdAt"):
                fork_dates.append(fn["createdAt"][:10])
        repos.append({
            "name": node["name"],
            "description": node["description"],
            "fork": is_fork,
            "html_url": node["url"],
            "stargazers_count": node["stargazerCount"],
            "forks_count": node["forkCount"],
            "pushed_at": node["pushedAt"],
            "default_branch": (node.get("defaultBranchRef") or {}).get("name") or "main",
            "language": (node.get("primaryLanguage") or {}).get("name"),
        })

    cal = u["contributionsCollection"]["contributionCalendar"]
    all_days = []
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            all_days.append((d["date"], d["contributionCount"]))
    all_days.sort()

    user_info = {
        "login": u["login"],
        "name": u["name"],
        "bio": u["bio"],
        "company": u["company"],
        "location": u["location"],
        "blog": u["websiteUrl"] or "",
        "twitter_username": u["twitterUsername"],
        "created_at": u["createdAt"],
        "followers": u["followers"]["totalCount"],
        "public_repos": u["repositories"]["totalCount"],
    }
    return {
        "source": "graphql",
        "user": user_info,
        "repos": repos,
        "languages_by_bytes": lang_totals,
        "contributions_last_year": cal["totalContributions"],
        "daily_contributions_all": all_days,
        "fork_dates": fork_dates,
    }


def _fetch_via_rest(username: str, token: str | None) -> dict[str, Any]:
    user_raw = json.loads(_http_get(f"https://api.github.com/users/{username}", token))
    repos_raw = json.loads(_http_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated", token))

    lang_totals: dict[str, int] = {}
    fork_dates: list[str] = []
    repos = []
    for r in repos_raw:
        if not r.get("fork"):
            try:
                langs = json.loads(_http_get(r["languages_url"], token))
                for lname, lbytes in langs.items():
                    lang_totals[lname] = lang_totals.get(lname, 0) + int(lbytes)
            except urllib.error.HTTPError as he:
                if he.code in (403, 429):
                    raise
            except Exception:
                pass
        if r.get("forks_count", 0) > 0:
            try:
                forks_list = json.loads(_http_get(f"{r['forks_url']}?per_page=100", token))
                for f in forks_list:
                    if f.get("created_at"):
                        fork_dates.append(f["created_at"][:10])
            except urllib.error.HTTPError as he:
                if he.code in (403, 429):
                    raise
            except Exception:
                pass
        repos.append({
            "name": r["name"],
            "description": r.get("description"),
            "fork": bool(r.get("fork")),
            "html_url": r["html_url"],
            "stargazers_count": int(r.get("stargazers_count", 0)),
            "forks_count": int(r.get("forks_count", 0)),
            "pushed_at": r.get("pushed_at") or r.get("updated_at") or "",
            "default_branch": r.get("default_branch") or "main",
            "language": r.get("language"),
        })

    contrib_total, all_days = _parse_contributions_html(username)
    return {
        "source": "rest",
        "user": {
            "login": user_raw["login"],
            "name": user_raw.get("name"),
            "bio": user_raw.get("bio"),
            "company": user_raw.get("company"),
            "location": user_raw.get("location"),
            "blog": user_raw.get("blog") or "",
            "twitter_username": user_raw.get("twitter_username"),
            "created_at": user_raw.get("created_at"),
            "followers": int(user_raw.get("followers", 0)),
            "public_repos": int(user_raw.get("public_repos", len(repos))),
        },
        "repos": repos,
        "languages_by_bytes": lang_totals,
        "contributions_last_year": contrib_total,
        "daily_contributions_all": all_days,
        "fork_dates": fork_dates,
    }


def _build_30d_series(
    daily_contributions_all: list[tuple[str, int]],
    fork_dates: list[str],
    total_forks: int,
) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    today = datetime.now(timezone.utc).date()
    day_keys = [(today - timedelta(days=29 - i)).isoformat() for i in range(30)]
    contrib_map = dict(daily_contributions_all)
    daily_30d = [(d, int(contrib_map.get(d, 0))) for d in day_keys]

    # Build cumulative forks for each of the last 30 days
    first_day = day_keys[0]
    forks_after_window = sum(1 for fd in fork_dates if fd > day_keys[-1])
    forks_in_window = [fd for fd in fork_dates if first_day <= fd <= day_keys[-1]]
    baseline = max(0, total_forks - forks_after_window - len(forks_in_window))
    cum_30d: list[tuple[str, int]] = []
    running = baseline
    for d in day_keys:
        running += sum(1 for fd in forks_in_window if fd == d)
        cum_30d.append((d, running))
    return daily_30d, cum_30d


def fetch_github_profile(username: str, cache_path: Path | None = None) -> dict[str, Any]:
    """Fetch live GitHub data (GraphQL -> REST fallback -> cache fallback) and summarize top repos."""
    token = get_github_token()
    raw: dict[str, Any] | None = None

    if token:
        try:
            raw = _fetch_via_graphql(username, token)
        except Exception as e:
            print(f"[github] GraphQL failed ({e}), falling back to REST...")

    if raw is None:
        try:
            raw = _fetch_via_rest(username, token)
        except Exception as e:
            if cache_path and cache_path.exists():
                print(f"[github] REST failed ({e}), loading cached data from {cache_path}")
                return json.loads(cache_path.read_text(encoding="utf-8"))
            raise

    own_repos = [r for r in raw["repos"] if not r["fork"]]
    own_repos_sorted = sorted(
        own_repos,
        key=lambda r: (r["stargazers_count"], r.get("pushed_at") or ""),
        reverse=True,
    )

    top_repos = []
    for r in own_repos_sorted[:4]:
        item = dict(r)
        item["summary"] = infer_repo_description(username, r, token)
        top_repos.append(item)

    total_stars = sum(r["stargazers_count"] for r in raw["repos"])
    total_forks = sum(r["forks_count"] for r in raw["repos"])
    daily_30d, forks_30d = _build_30d_series(
        raw["daily_contributions_all"],
        raw["fork_dates"],
        total_forks,
    )

    stars_by_repo = [
        (r["name"], r["stargazers_count"])
        for r in sorted(own_repos, key=lambda x: (-x["stargazers_count"], x["name"].lower()))
        if r["stargazers_count"] > 0
    ]

    result = {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": raw["source"],
        "user": raw["user"],
        "top_repos": top_repos,
        "stats": {
            "stars": total_stars,
            "forks": total_forks,
            "followers": raw["user"]["followers"],
            "contributions_last_year": raw["contributions_last_year"],
            "repos": raw["user"]["public_repos"],
            "own_repos": len(own_repos),
            "daily_contributions_30d": daily_30d,
            "cumulative_forks_30d": forks_30d,
            "languages_by_bytes": dict(
                sorted(raw["languages_by_bytes"].items(), key=lambda kv: -kv[1])
            ),
            "stars_by_repo": stars_by_repo,
        },
    }

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    return result
