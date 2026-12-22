"""GitHub GraphQL/Search API client and developer metrics/rank calculator."""

import datetime
import json
import urllib.request


def exp_cdf(x, median):
    return 1 - (2 ** (-(max(0, x) / max(1, median))))


def calculate_rank(commits, prs, issues, repos):
    """
    Compute global developer rank (S, A+, A, A-, B+, etc.) using CDF distributions,
    excluding total stars earned and weighted for systems/tooling engineers.
    """
    c_score = exp_cdf(commits, 2500)
    p_score = exp_cdf(prs, 150)
    i_score = exp_cdf(issues, 100)
    r_score = exp_cdf(repos, 30)

    score = (5.0 * c_score + 2.0 * r_score + 2.0 * p_score + 1.0 * i_score) / 10.0
    percentile = (1.0 - score) * 100

    if percentile <= 1.0:
        rank = "S"
    elif percentile <= 5.0:
        rank = "A+"
    elif percentile <= 12.0:
        rank = "A"
    elif percentile <= 22.0:
        rank = "A-"
    elif percentile <= 38.0:
        rank = "B+"
    elif percentile <= 55.0:
        rank = "B"
    elif percentile <= 75.0:
        rank = "B-"
    else:
        rank = "C"

    return rank, score, percentile


CONTRIBUTION_CALENDAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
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


def _graphql_request(query, headers, variables=None, timeout=20):
    payload = {"query": query}
    if variables is not None:
        payload["variables"] = variables
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        response = json.loads(resp.read().decode("utf-8"))

    if response.get("errors"):
        raise RuntimeError(f"GitHub GraphQL request failed: {response['errors']}")
    data = response.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("GitHub GraphQL response is missing data")
    return data


def _fetch_contribution_history(headers, username, created_on, through_date):
    """Return all-time daily contribution totals and the last complete day's count."""
    if created_on > through_date:
        return 0, 0

    total_contributions = 0
    latest_day_contributions = 0
    window_start = created_on
    while window_start <= through_date:
        window_end = min(datetime.date(window_start.year, 12, 31), through_date)
        variables = {
            "login": username,
            "from": f"{window_start.isoformat()}T00:00:00Z",
            "to": f"{window_end.isoformat()}T23:59:59Z",
        }
        data = _graphql_request(
            CONTRIBUTION_CALENDAR_QUERY,
            headers,
            variables,
        )
        user = data.get("user")
        try:
            weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
        except (TypeError, KeyError) as error:
            raise RuntimeError("GitHub response is missing contribution-calendar data") from error

        daily_counts = {}
        for week in weeks:
            for day in week["contributionDays"]:
                contribution_date = datetime.date.fromisoformat(day["date"])
                if not window_start <= contribution_date <= window_end:
                    continue
                contribution_count = day["contributionCount"]
                if not isinstance(contribution_count, int) or contribution_count < 0:
                    raise RuntimeError(
                        f"Invalid contribution count for {contribution_date}"
                    )
                previous_count = daily_counts.get(contribution_date)
                if previous_count is not None and previous_count != contribution_count:
                    raise RuntimeError(
                        f"Conflicting contribution counts for {contribution_date}"
                    )
                daily_counts[contribution_date] = contribution_count

        expected_day_count = (window_end - window_start).days + 1
        if len(daily_counts) != expected_day_count:
            missing_date = next(
                window_start + datetime.timedelta(days=offset)
                for offset in range(expected_day_count)
                if window_start + datetime.timedelta(days=offset) not in daily_counts
            )
            raise RuntimeError(
                "GitHub contribution calendar is incomplete; "
                f"missing {missing_date}"
            )

        total_contributions += sum(daily_counts.values())
        latest_day_contributions = daily_counts.get(
            through_date, latest_day_contributions
        )
        window_start = window_end + datetime.timedelta(days=1)

    return total_contributions, latest_day_contributions


def fetch_github_data(token, username):
    """Fetch contribution history, calendar, commits, PRs, issues, and repositories."""
    headers = {
        "Authorization": f"bearer {token}",
        "User-Agent": "0xAchlys-Contribution-Builder",
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
    }

    query = f"""
    query {{
      user(login: "{username}") {{
        createdAt
        contributionsCollection {{
          totalCommitContributions
          restrictedContributionsCount
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          totalPullRequestReviewContributions
          contributionCalendar {{
            totalContributions
            weeks {{
              contributionDays {{
                date
                contributionCount
                weekday
              }}
            }}
          }}
        }}
        repositoriesContributedTo(contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {{
          totalCount
        }}
        repositories(ownerAffiliations: OWNER) {{
          totalCount
        }}
      }}
      prs: search(query: "type:pr author:{username}", type: ISSUE) {{
        issueCount
      }}
      issues: search(query: "type:issue author:{username}", type: ISSUE) {{
        issueCount
      }}
    }}
    """
    data = _graphql_request(query, headers)
    u = data.get("user") or {}
    if not u:
        raise RuntimeError(f"GitHub user {username!r} was not found")
    cc = u.get("contributionsCollection", {})
    cal = cc.get("contributionCalendar", {})

    cal_total = cal.get("totalContributions", 0)
    commit_contributions = cc.get("totalCommitContributions", 0) + cc.get("restrictedContributionsCount", 0)

    all_time_commits = 0
    try:
        search_commit_url = f"https://api.github.com/search/commits?q=author:{username}"
        req_commits = urllib.request.Request(
            search_commit_url,
            headers={**headers, "Accept": "application/vnd.github.cloak-preview+json"},
        )
        with urllib.request.urlopen(req_commits, timeout=10) as c_resp:
            c_data = json.loads(c_resp.read().decode("utf-8"))
            all_time_commits = c_data.get("total_count", 0)
    except Exception as e:
        print(f"Commit search fallback: {e}")

    commits = max(all_time_commits, commit_contributions, cal_total)
    prs = max(data.get("prs", {}).get("issueCount", 0), cc.get("totalPullRequestContributions", 0))
    issues = max(data.get("issues", {}).get("issueCount", 0), cc.get("totalIssueContributions", 0))

    # ponytail: repositoriesContributedTo defaults to includeUserRepositories=false (external only), so summing with OWNER avoids double-counting
    repos = max(
        u.get("repositories", {}).get("totalCount", 0)
        + u.get("repositoriesContributedTo", {}).get("totalCount", 0),
        cc.get("totalRepositoryContributions", 0),
    )

    created_on = datetime.datetime.fromisoformat(
        u["createdAt"].replace("Z", "+00:00")
    ).date()
    through_date = (
        datetime.datetime.now(datetime.timezone.utc).date()
        - datetime.timedelta(days=1)
    )
    lifetime_contributions, latest_day_contributions = _fetch_contribution_history(
        headers, username, created_on, through_date
    )

    return {
        "calendar": cal,
        "commits": commits,
        "lifetime_contributions": lifetime_contributions,
        "latest_day_contributions": latest_day_contributions,
        "prs": prs,
        "issues": issues,
        "repos": repos,
        "reviews": cc.get("totalPullRequestReviewContributions", 0),
    }


def calculate_stats(calendar, raw_metrics):
    """Derive streaks, weekly totals, best day, daily average, and developer rank."""
    total = calendar.get("totalContributions", 0)
    weeks = calendar.get("weeks", [])
    all_days = [d for w in weeks for d in w["contributionDays"]]

    this_week_count = sum(d["contributionCount"] for d in weeks[-1]["contributionDays"])
    start_this_week = datetime.datetime.strptime(weeks[-1]["contributionDays"][0]["date"], "%Y-%m-%d").strftime("%b %d")
    end_this_week = datetime.datetime.strptime(weeks[-1]["contributionDays"][-1]["date"], "%Y-%m-%d").strftime("%b %d")

    start_dt = datetime.datetime.strptime(all_days[0]["date"], "%Y-%m-%d")
    end_dt = datetime.datetime.strptime(all_days[-1]["date"], "%Y-%m-%d")
    total_range = f"{start_dt.strftime('%b %Y')} \u2192 {end_dt.strftime('%b %Y')}"

    best_day_count = 0
    best_day_date = ""
    for d in all_days:
        if d["contributionCount"] > best_day_count:
            best_day_count = d["contributionCount"]
            best_day_date = datetime.datetime.strptime(d["date"], "%Y-%m-%d").strftime("%b %d")

    avg = total / max(1, len(all_days))

    longest_streak = 0
    longest_streak_start = None
    longest_streak_end = None
    streak = 0
    s_start = None

    for d in all_days:
        if d["contributionCount"] > 0:
            if streak == 0:
                s_start = d["date"]
            streak += 1
            if streak > longest_streak:
                longest_streak = streak
                longest_streak_start = s_start
                longest_streak_end = d["date"]
        else:
            streak = 0
            s_start = None

    rev_days = list(reversed(all_days))
    idx = 0
    while idx < len(rev_days) and rev_days[idx]["contributionCount"] == 0 and idx < 2:
        idx += 1

    current_streak = 0
    c_start = None
    c_end = None
    while idx < len(rev_days) and rev_days[idx]["contributionCount"] > 0:
        if c_end is None:
            c_end = rev_days[idx]["date"]
        c_start = rev_days[idx]["date"]
        current_streak += 1
        idx += 1

    if longest_streak_start and longest_streak_end:
        l_s = datetime.datetime.strptime(longest_streak_start, "%Y-%m-%d").strftime("%b %d")
        l_e = datetime.datetime.strptime(longest_streak_end, "%Y-%m-%d").strftime("%b %d")
        longest_range = f"{l_s} \u2192 {l_e}"
    else:
        longest_range = "--"

    if c_start and c_end:
        c_s = datetime.datetime.strptime(c_start, "%Y-%m-%d").strftime("%b %d")
        c_e = datetime.datetime.strptime(c_end, "%Y-%m-%d").strftime("%b %d")
        curr_range = f"{c_s} \u2192 {c_e}"
    else:
        curr_range = "--"

    commits = raw_metrics.get("commits") or total
    lifetime_contributions = raw_metrics.get("lifetime_contributions", total)
    latest_day_contributions = raw_metrics.get("latest_day_contributions", 0)
    prs = raw_metrics.get("prs", 0)
    issues = raw_metrics.get("issues", 0)
    repos = raw_metrics.get("repos", 0)
    rank, score, pct = calculate_rank(commits, prs, issues, repos)

    return {
        "total": total,
        "total_range": total_range,
        "this_week": this_week_count,
        "this_week_range": f"{start_this_week} \u2192 {end_this_week}",
        "best_day": best_day_count,
        "best_day_date": best_day_date or "--",
        "average": avg,
        "longest_streak": longest_streak,
        "longest_range": longest_range,
        "current_streak": current_streak,
        "curr_range": curr_range,
        "commits": commits,
        "lifetime_contributions": lifetime_contributions,
        "latest_day_contributions": latest_day_contributions,
        "prs": prs,
        "issues": issues,
        "repos": repos,
        "rank": rank,
        "rank_score": score,
        "rank_pct": pct,
    }
