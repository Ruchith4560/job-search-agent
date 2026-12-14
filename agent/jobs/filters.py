"""Hard filtering and anti-scam engine for student internship & entry-level job discovery."""

import logging
import re
from typing import List, Optional, Tuple
from agent.config import AppConfig
from agent.jobs.schema import Job

logger = logging.getLogger(__name__)

SCAM_PATTERNS = [
    r"registration\s+fee",
    r"security\s+deposit",
    r"training\s+fee",
    r"placement\s+fee",
    r"pay\s+(?:us|a\s+fee|money)\s+to\s+apply",
    r"bank\s+account\s+details",
    r"credit\s+card\s+number",
    r"send\s+money",
    r"charges?\s+a\s+fee",
]

EXPERIENCE_DISQUALIFIERS = [
    r"\b([2-9]|\d{2,})\+?\s*(?:-\s*\d+\s*)?years?(?:\s+of\b[^,\.\n]{0,50})?\s+experience\b",
    r"\bminimum\s+([2-9]|\d{2,})\s+years\b",
    r"\bat\s+least\s+([2-9]|\d{2,})\s+years\b",
]

UNPAID_PATTERNS = [
    r"\bunpaid\b",
    r"\bno\s+stipend\b",
    r"\bwithout\s+stipend\b",
    r"\b0\s*(?:inr|rs|usd|\/|\s*per\s*month)\b",
]


def check_for_scam(job: Job) -> Optional[str]:
    """Identify scam signs like fee charging or bank detail requests."""
    combined = f"{job.title} {job.description}".lower()

    for pat in SCAM_PATTERNS:
        if re.search(pat, combined, re.I):
            return f"Flagged potential scam pattern: '{pat}'"

    # Check for recruiter email using free public domains
    free_email_match = re.search(
        r"(?:send\s+resume\s+to|contact\s+us\s+at|reach\s+out\s+at)\s+([a-zA-Z0-9_.+-]+@(gmail|yahoo|hotmail|outlook)\.com)",
        combined,
        re.I,
    )
    if free_email_match:
        return f"Suspicious recruiter contact using free webmail: {free_email_match.group(1)}"

    return None


NON_TECH_ROLE_PATTERNS = [
    r"\b(?:hr|human\s+resources|marketing|social\s+media|content\s+writer|copywriter|content\s+designer)\b",
    r"\b(?:business\s+development|sales|account\s+executive|solution\s+sales|animator|video\s+editor)\b",
    r"\b(?:graphic\s+design\w*|ui/ux|ux\s+design\w*|product\s+design\w*|architect(?:ure)?\s+intern\w*)\b",
    r"\b(?:trade\s+support|finance|accounting|recruit\w*|talent\s+acquisition|customer\s+support)\b",
    r"\b(?:data\s+rater|subject\s+matter\s+expert|physics|chemistry|biology|tutor|teacher|counselor)\b",
]

TECH_TITLE_PATTERN = re.compile(
    r"\b(?:sde|swe|software|engineer|engineering|developer|programmer|coding|backend|back-end|"
    r"frontend|front-end|full[\s-]?stack|fullstack|web\s*dev\w*|mobile\s*dev\w*|app\s*dev\w*|"
    r"android|ios|python|java|javascript|typescript|react|node|django|fastapi|spring|cloud|"
    r"devops|sre|ml|ai|machine\s+learning|deep\s+learning|data\s+scien\w*|data\s+engineer\w*|"
    r"qa|quality\s+assurance|test\s+engineer|automation\s+engineer|cyber\s*security|embedded|linux|systems)\b",
    re.I,
)

FOREIGN_LOCATION_PATTERNS = [
    r"\busa\b", r"\bu\.s\.a?\b", r"\bunited\s+states\b", r"\bus\s+only\b", r"\bnorth\s+america\b",
    r"\bcanada\b", r"\bmexico\b", r"\blatam\b", r"\blatin\s+america\b", r"\bsouth\s+america\b",
    r"\bbrazil\b", r"\bargentina\b", r"\bcolombia\b", r"\beurope\b", r"\beu\s+only\b", r"\bemea\b",
    r"\bunited\s+kingdom\b", r"\buk\b", r"\bengland\b", r"\bireland\b", r"\bgermany\b", r"\bfrance\b",
    r"\bspain\b", r"\bportugal\b", r"\bitaly\b", r"\bnetherlands\b", r"\bbelgium\b", r"\bswitzerland\b",
    r"\bpoland\b", r"\baustria\b", r"\bsweden\b", r"\bdenmark\b", r"\bnorway\b", r"\bfinland\b",
    r"\baustralia\b", r"\bnew\s+zealand\b", r"\bchina\b", r"\bhong\s*kong\b", r"\bbeijing\b", r"\bshanghai\b",
    r"\bjapan\b", r"\btokyo\b", r"\bkorea\b", r"\bseoul\b", r"\btaiwan\b",
    r"\bphilippines\b", r"\bisrael\b", r"\bsingapore\b", r"\bmalaysia\b", r"\bvietnam\b", r"\bindonesia\b",
    r"\bthailand\b", r"\bpakistan\b", r"\bbangladesh\b", r"\bsri\s+lanka\b", r"\begypt\b", r"\bnigeria\b",
    r"\bmiddle\s+east\b", r"\buae\b", r"\bsaudi\s+arabia\b", r"\bamericas\b", r"\bhomeoffice\b", r"\(m/w/d\)",
]


def is_title_relevant(title: str, target_roles: List[str]) -> bool:
    """Check if the title matches target student engineering roles (Intern, SDE, Graduate, Associate)."""
    title_lower = (title or "").lower()

    # Reject non-engineering roles (e.g. HR Intern, Marketing Intern, Software Solution Sales)
    is_explicit_non_tech = any(re.search(pat, title_lower, re.I) for pat in NON_TECH_ROLE_PATTERNS)
    if is_explicit_non_tech:
        # Allow only if it explicitly names an engineering/developer title and is NOT sales/content design
        has_core_eng = bool(re.search(r"\b(?:software\s+engineer|sde|swe|developer|programmer|ml\s+engineer|data\s+engineer)\b", title_lower))
        is_sales_or_design = bool(re.search(r"\b(?:sales|content\s+designer|marketing|hr|animator|writer)\b", title_lower))
        if not has_core_eng or is_sales_or_design:
            return False

    if target_roles:
        for role in target_roles:
            if role.lower() in title_lower:
                return True

    return bool(TECH_TITLE_PATTERN.search(title_lower))


def is_experience_eligible(job: Job, max_years: int = 1) -> Tuple[bool, Optional[str]]:
    """Check if the job requires more experience than the student possesses."""
    desc_lower = job.description.lower()
    title_lower = job.title.lower()

    # If title says intern / trainee / associate, it's generally student friendly
    if any(k in title_lower for k in ("intern", "internship", "trainee", "student", "co-op", "graduate")):
        return True, None

    # Check for 2+ years disqualifiers
    for pat in EXPERIENCE_DISQUALIFIERS:
        m = re.search(pat, desc_lower, re.I)
        if m:
            years_str = m.group(1)
            try:
                if int(years_str) > max_years:
                    return False, f"Requires {years_str}+ years experience"
            except Exception:
                pass

    return True, None


def is_location_acceptable(job: Job, preferred_locations: List[str], allow_remote: bool) -> bool:
    """Check if the job matches remote preferences or target Indian tech hubs without foreign country lock-in."""
    loc = (job.location or "").lower()
    title = (job.title or "").lower()
    loc_and_title = f"{loc} {title}"

    india_or_global_markers = (
        "india", "hyderabad", "bengaluru", "bangalore", "pune", "chennai",
        "mumbai", "delhi", "ncr", "noida", "gurgaon", "gurugram",
        "worldwide", "anywhere", "global", "remote india", "work from home",
    )

    # Reject explicitly country-locked titles (e.g. "Full Stack Engineer (China)") even if location lists APAC+India
    title_has_foreign = any(re.search(pat, title, re.I) for pat in FOREIGN_LOCATION_PATTERNS)
    title_has_india_or_global = any(k in title for k in india_or_global_markers)
    if title_has_foreign and not title_has_india_or_global:
        return False

    has_india_or_global = any(k in loc_and_title for k in india_or_global_markers)

    # Reject country-locked foreign postings (e.g., Mexico, United States, Canada, Belgium, EMEA)
    # unless they explicitly allow India / Worldwide / Global.
    has_foreign_restriction = any(re.search(pat, loc_and_title, re.I) for pat in FOREIGN_LOCATION_PATTERNS)
    if not has_foreign_restriction and re.search(r"\bus\b", loc, re.I):
        has_foreign_restriction = True

    if has_foreign_restriction and not has_india_or_global:
        return False

    if allow_remote and (job.is_remote or any(k in loc for k in ("remote", "anywhere", "worldwide", "work from home", "wfh"))):
        return True

    if not preferred_locations:
        return True

    for pref in preferred_locations:
        p_lower = pref.lower()
        if p_lower in loc:
            return True
        if p_lower in ("bengaluru", "bangalore") and ("bengaluru" in loc or "bangalore" in loc):
            return True

    return False


def is_unpaid_role(job: Job) -> bool:
    """Detect if the role is explicitly unpaid."""
    combined = f"{job.title} {job.description}".lower()
    return any(re.search(pat, combined, re.I) for pat in UNPAID_PATTERNS)


def apply_hard_filters(
    jobs: List[Job],
    config: AppConfig,
) -> Tuple[List[Job], List[Tuple[Job, str]]]:
    """Filter out non-matching jobs according to student preferences and guardrails."""
    accepted: List[Job] = []
    rejected: List[Tuple[Job, str]] = []

    excluded_companies = [c.lower() for c in config.preferences.exclude_companies]
    excluded_keywords = [k.lower() for k in config.jobs.exclude_keywords]
    target_roles = config.preferences.target_roles
    locations = config.preferences.locations
    allow_remote = config.jobs.allow_remote
    max_exp = config.preferences.deal_breakers.max_experience_years
    exclude_unpaid = config.preferences.deal_breakers.exclude_unpaid

    for job in jobs:
        # 0. Exclude blocked / requested removal portals (e.g. RemoteOK, WeWorkRemotely, Remotive)
        source_lower = (job.source or "").lower()
        url_lower = (job.url or "").lower()
        if source_lower in ("remoteok", "weworkremotely", "remotive") or any(d in url_lower for d in ("remoteok.com", "weworkremotely.com", "remotive.com")):
            rejected.append((job, f"Excluded portal ({job.source or 'Remotive'})"))
            continue

        # 1. Anti-scam check
        scam_reason = check_for_scam(job)
        if scam_reason:
            rejected.append((job, scam_reason))
            continue

        # 2. Excluded Company check
        c_lower = job.company.lower()
        if any(exc in c_lower for exc in excluded_companies):
            rejected.append((job, f"Excluded company '{job.company}'"))
            continue

        # 3. Excluded Seniority / Keywords check
        t_lower = job.title.lower()
        found_negative = None
        for neg in excluded_keywords:
            if re.search(r"\b" + re.escape(neg) + r"\b", t_lower):
                found_negative = neg
                break

        if found_negative:
            rejected.append((job, f"Negative title keyword '{found_negative}'"))
            continue

        # 4. Experience eligibility check (max 1 year for student)
        exp_eligible, exp_reason = is_experience_eligible(job, max_years=max_exp)
        if not exp_eligible:
            rejected.append((job, exp_reason or "Requires too much experience"))
            continue

        # 5. Unpaid role check
        if exclude_unpaid and is_unpaid_role(job):
            rejected.append((job, "Excluded unpaid role"))
            continue

        # 6. Role / Engineering relevance check
        if not is_title_relevant(job.title, target_roles):
            rejected.append((job, f"Title '{job.title}' does not match target roles"))
            continue

        # 7. Location & Remote check
        if not is_location_acceptable(job, locations, allow_remote):
            rejected.append((job, f"Location '{job.location}' outside target locations"))
            continue

        accepted.append(job)

    logger.info(
        f"Hard filtering: {len(accepted)} accepted, {len(rejected)} rejected out of {len(jobs)} jobs."
    )
    return accepted, rejected
