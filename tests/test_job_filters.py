"""Tests for hard filtering engine."""

from agent.config import AppConfig, JobDiscoveryConfig, PreferencesConfig
from agent.jobs.filters import apply_hard_filters
from agent.jobs.schema import Job


def test_apply_hard_filters() -> None:
    config = AppConfig(
        preferences=PreferencesConfig(
            target_roles=["Backend Engineer", "Software Engineer"],
            locations=["Remote", "Bengaluru"],
            exclude_companies=["BadCompany"],
        ),
        jobs=JobDiscoveryConfig(
            exclude_keywords=["director", "vp", "recruiter"],
            allow_remote=True,
        ),
    )

    j_valid = Job.create(
        title="Backend Software Engineer",
        company="Good Corp",
        url="https://good.com/jobs/1",
        source="greenhouse",
        location="Remote",
        is_remote=True,
    )
    j_excluded_company = Job.create(
        title="Software Engineer",
        company="BadCompany Inc",
        url="https://bad.com/jobs/1",
        source="greenhouse",
        is_remote=True,
    )
    j_excluded_title = Job.create(
        title="Director of Engineering",
        company="Tech Corp",
        url="https://tech.com/jobs/2",
        source="lever",
        is_remote=True,
    )
    j_excluded_role = Job.create(
        title="Senior Marketing Lead",
        company="Tech Corp",
        url="https://tech.com/jobs/3",
        source="lever",
        is_remote=True,
    )
    j_wrong_location = Job.create(
        title="Backend Engineer",
        company="Local Only Corp",
        url="https://local.com/jobs/4",
        source="lever",
        location="Berlin, Germany (Onsite)",
        is_remote=False,
    )

    jobs = [j_valid, j_excluded_company, j_excluded_title, j_excluded_role, j_wrong_location]
    accepted, rejected = apply_hard_filters(jobs, config)

    assert len(accepted) == 1
    assert accepted[0].title == "Backend Software Engineer"
    assert len(rejected) == 4


def test_apply_hard_filters_excludes_blocked_portals() -> None:
    config = AppConfig()
    j_remotive = Job.create(
        title="Software Engineer Intern",
        company="Tech Inc",
        url="https://remotive.com/jobs/123",
        source="remotive",
        is_remote=True,
    )
    j_wwr = Job.create(
        title="Software Engineer Intern",
        company="Tech Inc",
        url="https://weworkremotely.com/jobs/456",
        source="weworkremotely",
        is_remote=True,
    )
    j_remoteok = Job.create(
        title="Software Engineer Intern",
        company="Tech Inc",
        url="https://remoteok.com/remote-jobs/789",
        source="remoteok",
        is_remote=True,
    )
    accepted, rejected = apply_hard_filters([j_remotive, j_wwr, j_remoteok], config)
    assert len(accepted) == 0
    assert len(rejected) == 3
    assert all("Excluded portal" in r[1] for r in rejected)


def test_apply_hard_filters_rejects_foreign_locked_and_non_tech() -> None:
    config = AppConfig()
    j_mexico = Job.create(
        title="Full Stack Developer (Frontend-Focused) - Mexico",
        company="Brafton",
        url="https://jobicy.com/jobs/155665",
        source="jobicy",
        location="Mexico",
        is_remote=True,
    )
    j_usa = Job.create(
        title="ERP Test Engineer",
        company="Bering Straits Native Corp",
        url="https://himalayas.app/jobs/1",
        source="himalayas",
        location="United States",
        is_remote=True,
    )
    j_marketing = Job.create(
        title="Marketing Intern, Europe",
        company="Meshy",
        url="https://jobicy.com/jobs/2",
        source="jobicy",
        location="Europe",
        is_remote=True,
    )
    j_hr = Job.create(
        title="HR Internship",
        company="Varthana",
        url="https://unstop.com/internships/1",
        source="unstop",
        location="India / Hybrid / Remote",
        is_remote=True,
    )
    j_sales = Job.create(
        title="Embedded Devices Software Solution Sales",
        company="Canonical",
        url="https://job-boards.greenhouse.io/canonical/jobs/5823852",
        source="greenhouse",
        location="Home based - Worldwide",
        is_remote=True,
    )
    j_valid_india = Job.create(
        title="Full Stack Developer Intern",
        company="GreedyGame",
        url="https://in.linkedin.com/jobs/view/1",
        source="linkedin",
        location="Bengaluru, Karnataka, India",
        is_remote=False,
    )
    j_valid_worldwide = Job.create(
        title="Distributed Systems Engineer",
        company="Canonical",
        url="https://job-boards.greenhouse.io/canonical/jobs/4581200",
        source="greenhouse",
        location="Home based - Worldwide",
        is_remote=True,
    )

    accepted, rejected = apply_hard_filters(
        [j_mexico, j_usa, j_marketing, j_hr, j_sales, j_valid_india, j_valid_worldwide],
        config,
    )
    accepted_companies = {j.company for j in accepted}
    assert accepted_companies == {"GreedyGame", "Canonical"}
    assert len(rejected) == 5


def test_apply_hard_filters_rejects_title_country_lock_despite_apac_location() -> None:
    config = AppConfig()
    j_china = Job.create(
        title="Full Stack Engineer (China)",
        company="RemotePeople",
        url="https://himalayas.app/companies/remotepeople/jobs/full-stack-engineer-china",
        source="himalayas",
        location="Australia, China, India, Japan, Singapore",
        is_remote=True,
    )
    accepted, rejected = apply_hard_filters([j_china], config)
    assert len(accepted) == 0
    assert len(rejected) == 1
