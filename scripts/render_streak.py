"""Render an accurate streak card from GitHub's last 365 days of contributions."""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dashboard_art import render_dashboard


def streaks(counts):
    current = longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    eligible = counts[:-1] if counts and counts[-1] == 0 else counts
    for count in reversed(eligible):
        if not count:
            break
        current += 1
    return current, longest


assert streaks([]) == (0, 0)
assert streaks([0, 2, 1, 0]) == (2, 2)
assert streaks([1, 1, 0, 0]) == (0, 2)
assert streaks([1, 0, 2, 3, 4]) == (3, 3)

now = datetime.now(timezone.utc)
start = now - timedelta(days=364)
query = '''query($from:DateTime!,$to:DateTime!){
  user(login:"loktrishal-05"){
    repositories(first:100,privacy:PUBLIC,isFork:false,ownerAffiliations:OWNER){
      totalCount nodes{stargazerCount primaryLanguage{name}}
    }
    contributionsCollection(from:$from,to:$to){
      contributionCalendar{weeks{contributionDays{date contributionCount}}}
    }
  }
}'''
result = subprocess.run(
    ["gh", "api", "graphql", "-f", "query=" + query,
     "-f", "from=" + start.strftime("%Y-%m-%dT00:00:00Z"),
     "-f", "to=" + now.strftime("%Y-%m-%dT%H:%M:%SZ")],
    check=True, capture_output=True, text=True, encoding="utf-8"
)
data = json.loads(result.stdout)
if data.get("errors"):
    raise RuntimeError("GitHub contribution query failed")
weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
days = [day for week in weeks for day in week["contributionDays"]
        if start.date().isoformat() <= day["date"] <= now.date().isoformat()]
counts = [day["contributionCount"] for day in days]
assert days and all(isinstance(n, int) and n >= 0 for n in counts)
current, longest = streaks(counts)
values = [(150, sum(counts), "CONTRIBUTIONS"), (450, current, "CURRENT STREAK"),
          (750, longest, "LONGEST IN WINDOW")]
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 210" role="img" aria-labelledby="title desc">',
       '<title id="title">Contribution streaks</title>',
       '<desc id="desc">Last 365 days. Current streak allows today to be unfinished. Longest streak is limited to this window.</desc>',
       '<rect x=".5" y=".5" width="899" height="209" rx="14" fill="#0B1018" stroke="#23445E"/>',
       '<path d="M300 40V155M600 40V155" stroke="#23445E"/>',
       '<g font-family="Segoe UI,Arial,sans-serif" text-anchor="middle">']
for x, value, label in values:
    svg += [f'<text x="{x}" y="95" font-size="42" font-weight="600" fill="#F8FAFC">{value:,}</text>',
            f'<text x="{x}" y="128" font-size="12" letter-spacing="1.5" fill="#7DD3FC">{label}</text>']
svg += [f'<text x="450" y="182" font-size="12" fill="#94A3B8">GitHub contribution calendar · last 365 days · {now.date()} UTC</text>', '</g></svg>']
destination = Path(sys.argv[1])
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text("\n".join(svg) + "\n", encoding="utf-8")
repositories = data["data"]["user"]["repositories"]
# shortcut: paginate before the profile owns more than 100 public non-fork repositories.
assert len(repositories["nodes"]) == repositories["totalCount"], "Cannot publish partial repository stats"
stars = sum(repo["stargazerCount"] for repo in repositories["nodes"])
contributions = sum(counts)
badge = f'''<svg xmlns="http://www.w3.org/2000/svg" width="185" height="28" role="img" aria-label="Contributions in the last 365 days: {contributions:,}">
<title>Contributions in the last 365 days: {contributions:,}</title>
<path fill="#0B1018" d="M0 0h135v28H0z"/><path fill="#E2E8F0" d="M135 0h50v28h-50z"/>
<g font-family="Verdana,Arial,sans-serif" text-anchor="middle" font-weight="700">
<text x="67.5" y="18" fill="#FFF" font-size="9.5" letter-spacing="1">CONTRIBUTIONS</text>
<text x="160" y="18" fill="#0B1018" font-size="10.5">{contributions:,}</text></g></svg>'''
(destination.parent / "contributions.svg").write_text(badge, encoding="utf-8")
stats = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 124" role="img" aria-labelledby="title">
<title id="title">{contributions:,} contributions in the last 365 days and {stars:,} stars on public non-fork repositories</title>
<rect width="720" height="124" rx="12" fill="#0D1117"/>
<path d="M360 18v65" stroke="#30363D"/>
<g font-family="Segoe UI,Arial,sans-serif" text-anchor="middle">
<g fill="#F0F6FC" font-size="33" font-weight="700">
<text x="180" y="50">{contributions:,}</text><text x="540" y="50">{stars:,}</text>
</g>
<g fill="#A9CDFA" font-size="15">
<text x="180" y="75">Contributions · last 365 days</text><text x="540" y="75">Stars · public non-fork repos</text>
</g>
<text x="360" y="106" fill="#9DA7B3" font-size="12">GitHub · {now:%d %b %Y, %H:%M} UTC</text>
</g></svg>'''
(destination.parent / "profile-stats.svg").write_text(stats, encoding="utf-8")
render_dashboard(destination.parent, repositories["nodes"], days, current, longest, now.date())
print(f"Verified streak card: {current} current, {longest} longest in window")
