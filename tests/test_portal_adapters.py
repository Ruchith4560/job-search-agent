"""Unit tests for ATS portal adapters."""

from unittest.mock import MagicMock
from agent.apply.adapters import (
    BasePortalAdapter,
    GenericAdapter,
    GreenhouseAdapter,
    LeverAdapter,
    PhenomAdapter,
    SmartRecruitersAdapter,
    get_adapter,
)


def test_greenhouse_adapter_can_handle():
    adapter = GreenhouseAdapter()
    page = MagicMock()
    page.url = "https://boards.greenhouse.io/stripe/jobs/12345"
    page.locator.return_value.count.return_value = 0

    assert adapter.can_handle(page, "https://boards.greenhouse.io/stripe/jobs/12345") is True
    assert adapter.can_handle(page, "https://example.com") is True  # because page.url has greenhouse
    
    page.url = "https://example.com"
    assert adapter.can_handle(page, "https://example.com") is False


def test_lever_adapter_can_handle():
    adapter = LeverAdapter()
    page = MagicMock()
    page.url = "https://jobs.lever.co/netflix/67890"
    page.locator.return_value.count.return_value = 0

    assert adapter.can_handle(page, "https://jobs.lever.co/netflix/67890") is True
    
    page.url = "https://example.com"
    assert adapter.can_handle(page, "https://example.com") is False


def test_smartrecruiters_adapter_can_handle():
    adapter = SmartRecruitersAdapter()
    page = MagicMock()
    page.url = "https://jobs.smartrecruiters.com/AcmeCorp/112233"
    page.locator.return_value.count.return_value = 0

    assert adapter.can_handle(page, "https://jobs.smartrecruiters.com/AcmeCorp/112233") is True
    
    page.url = "https://example.com"
    assert adapter.can_handle(page, "https://example.com") is False


def test_phenom_adapter_can_handle():
    adapter = PhenomAdapter()
    page = MagicMock()
    page.url = "https://careers.mastercard.com/us/en/job/R-12345"
    page.locator.return_value.count.return_value = 0

    assert adapter.can_handle(page, "https://careers.mastercard.com/us/en/job/R-12345") is True
    
    page.url = "https://example.com"
    assert adapter.can_handle(page, "https://example.com") is False


def test_get_adapter_dispatch():
    page = MagicMock()
    page.url = "https://example.com/careers"
    page.locator.return_value.count.return_value = 0

    # Greenhouse
    gh_adapter = get_adapter(page, "https://boards.greenhouse.io/airbnb/jobs/123")
    assert isinstance(gh_adapter, GreenhouseAdapter)

    # Lever
    lever_adapter = get_adapter(page, "https://jobs.lever.co/twitch/456")
    assert isinstance(lever_adapter, LeverAdapter)

    # SmartRecruiters
    sr_adapter = get_adapter(page, "https://jobs.smartrecruiters.com/Visa/789")
    assert isinstance(sr_adapter, SmartRecruitersAdapter)

    # Phenom
    phenom_adapter = get_adapter(page, "https://careers.mastercard.com/job/R-100")
    assert isinstance(phenom_adapter, PhenomAdapter)

    # Fallback Generic
    generic_adapter = get_adapter(page, "https://some-company.com/job/apply")
    assert isinstance(generic_adapter, GenericAdapter)


def test_adapter_fill_remaining_fields_collects_unknown_and_uses_answers():
    adapter = GreenhouseAdapter()
    page = MagicMock()
    page.evaluate.return_value = [
        {
            "aa": "aa0",
            "kind": "text",
            "label": "In which country do you currently work?*",
            "required": True,
            "options": [],
            "has_value": False,
        },
        {
            "aa": "aa1",
            "kind": "text",
            "label": "Tell us your favorite distributed systems paper*",
            "required": True,
            "options": [],
            "has_value": False,
        },
    ]
    filled = []
    unknown = []
    profile = {"country": "India"}
    answers = {"in which country do you currently work": "India"}
    adapter.fill_remaining_fields(page, {"company": "Canonical", "role": "Engineer"}, profile, answers, filled, unknown)

    assert "In which country do you currently work?*" in filled
    assert len(unknown) == 1
    assert unknown[0]["label"] == "Tell us your favorite distributed systems paper*"


def test_generic_adapter_skips_hidden_and_auth_submit_buttons():
    adapter = GenericAdapter()
    page = MagicMock()

    hidden_signin = MagicMock()
    hidden_signin.is_visible.return_value = False

    visible_signin = MagicMock()
    visible_signin.is_visible.return_value = True
    visible_signin.get_attribute.side_effect = lambda attr: {"id": "btn_submit_auth", "class": "", "value": "Sign In"}.get(attr, "")
    visible_signin.evaluate.return_value = "BUTTON"
    visible_signin.inner_text.return_value = "Sign In"

    role_loc = MagicMock()
    role_loc.count.return_value = 2
    role_loc.nth.side_effect = [hidden_signin, visible_signin]

    alt_loc = MagicMock()
    alt_loc.count.return_value = 0

    page.get_by_role.return_value = role_loc
    page.locator.return_value = alt_loc

    res = adapter.submit(page)
    assert res.success is False
    assert res.status == "FAILED"
    assert "Visible application submit button not found" in (res.error or "")
    hidden_signin.click.assert_not_called()
    visible_signin.click.assert_not_called()
