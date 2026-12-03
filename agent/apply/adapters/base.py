"""Base class and common types for ATS portal automation adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FormFillResult:
    """Outcome of attempting to fill an application form."""
    unknown: List[Dict[str, Any]] = field(default_factory=list)
    filled: List[str] = field(default_factory=list)
    status: str = "READY"
    error: Optional[str] = None


@dataclass
class SubmissionResult:
    """Outcome of attempting to submit an application form."""
    success: bool
    status: str
    confirmation_id: Optional[str] = None
    confirmation_text: Optional[str] = None
    error: Optional[str] = None


class BasePortalAdapter(ABC):
    """Abstract base class for portal-specific application drivers."""

    name: str = "base"

    @abstractmethod
    def can_handle(self, page: Any, url: str) -> bool:
        """Determine whether this adapter should handle the current page and URL."""
        pass

    def navigate_to_form(self, page: Any, url: str) -> bool:
        """Optional hook to click 'Apply' buttons or navigate landing pages to reach the actual form."""
        return True

    @abstractmethod
    def fill(
        self,
        page: Any,
        job: Dict[str, Any],
        profile: Dict[str, Any],
        answers: Dict[str, Any],
    ) -> FormFillResult:
        """Fill application inputs using profile data and custom answers."""
        pass

    @abstractmethod
    def submit(self, page: Any) -> SubmissionResult:
        """Execute form submission and return verified submission status."""
        pass

    def verify_confirmation(self, page: Any, timeout: int = 20) -> Tuple[bool, Optional[str]]:
        """Verify whether the employer portal displayed authentic submission confirmation."""
        return False, None

    def _resolve_resume(self, job: Dict[str, Any]) -> Optional[Path]:
        """Resolve a valid local resume PDF path using auto_apply's cross-OS resolver."""
        from agent.apply.auto_apply import resolve_resume_path
        return resolve_resume_path(job)

    def fill_remaining_fields(
        self,
        page: Any,
        job: Dict[str, Any],
        profile: Dict[str, Any],
        answers: Dict[str, Any],
        filled: List[str],
        unknown: List[Dict[str, Any]],
    ) -> None:
        """Scan remaining visible/required form fields using shared rules + custom_answers.json and collect unknowns."""
        import re as _re
        from agent.apply.auto_apply import EXTRACT_JS, fill_field, resolve

        try:
            fields = page.evaluate(EXTRACT_JS)
        except Exception:
            return

        if not isinstance(fields, list):
            return

        already_uploaded_resume = any("resume" in str(lbl).lower() for lbl in filled)

        for f in fields:
            label = (f.get("label") or "").strip()
            kind = f.get("kind", "text")

            if f.get("has_value"):
                continue

            if kind == "file":
                is_cover = bool(_re.search(r"cover", label, _re.I))
                if is_cover:
                    cov = job.get("cover")
                    if cov and Path(cov).exists():
                        try:
                            page.locator(f'[data-aa="{f["aa"]}"]').set_input_files(str(Path(cov).resolve()))
                            filled.append(label or "Cover Letter")
                        except Exception:
                            pass
                elif not already_uploaded_resume:
                    res_p = self._resolve_resume(job)
                    if res_p and res_p.exists():
                        try:
                            page.locator(f'[data-aa="{f["aa"]}"]').set_input_files(str(res_p.resolve()))
                            filled.append(label or "Resume Upload")
                            already_uploaded_resume = True
                        except Exception:
                            pass
                    elif f.get("required"):
                        unknown.append({"label": label or "Resume Upload", "options": []})
                continue

            value = resolve(f, profile, answers)
            if value is not None:
                ok = fill_field(page, f, value)
                if ok:
                    filled.append(label or f.get("aa", "field"))
                elif f.get("required"):
                    opts = [o.get("label", o) if isinstance(o, dict) else str(o) for o in f.get("options", [])]
                    unknown.append({"label": label, "options": opts})
            elif f.get("required"):
                opts = [o.get("label", o) if isinstance(o, dict) else str(o) for o in f.get("options", [])]
                unknown.append({"label": label, "options": opts})
