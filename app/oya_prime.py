"""OYA PRIME orchestration layer.

OYA PRIME is the internal coordinator behind the single public OYA CORE identity.
This first layer performs lightweight task routing without loading another model.
It deliberately keeps expert model names out of user-facing labels.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable, Optional


PUBLIC_MODEL_NAME = "OYA CORE 1.0"


@dataclass(frozen=True)
class TaskPlan:
    """A small, inspectable plan for routing one user request."""

    expert: str
    use_studio_tools: bool
    needs_web_research: bool
    public_model: str = PUBLIC_MODEL_NAME


_STUDIO_TERMS = re.compile(
    r"\b(roblox|studio|workspace|luau|localscript|serverscript|"
    r"script|part|model|remoteevent|remotefunction|datastore)\b",
    re.IGNORECASE,
)
_WEB_TERMS = re.compile(
    r"\b(güncel|guncel|latest|son sürüm|son surum|dokümantasyon|"
    r"dokumantasyon|api referansı|api referansi|webde ara|internette ara|"
    r"araştır|arastir|kaynak bul)\b",
    re.IGNORECASE,
)


class OyaPrime:
    """Coordinates specialist capabilities while exposing one OYA identity.

    Network research is represented as a plan flag only. A real internet
    provider must be explicitly configured by the application; this class
    never silently sends prompts or private project data to a remote service.
    """

    public_model_name = PUBLIC_MODEL_NAME

    def plan(
        self,
        prompt: str,
        mode: str = "auto",
        online_available: bool = False,
    ) -> TaskPlan:
        text = (prompt or "").strip()
        normalized_mode = (mode or "auto").strip().lower()

        if normalized_mode in {"studio", "roblox", "kodlama / roblox"}:
            expert = "roblox"
        elif normalized_mode in {"general", "genel sohbet"}:
            expert = "general"
        else:
            expert = "roblox" if _STUDIO_TERMS.search(text) else "general"

        # Research is opt-in by task intent and only possible when the app
        # later supplies a real, configured online research provider.
        needs_web = bool(online_available and _WEB_TERMS.search(text))
        return TaskPlan(
            expert=expert,
            use_studio_tools=(expert == "roblox"),
            needs_web_research=needs_web,
        )

    def run(
        self,
        prompt: str,
        handlers: dict[str, Callable[[str], str]],
        mode: str = "auto",
        online_available: bool = False,
    ) -> str:
        plan = self.plan(prompt, mode=mode, online_available=online_available)
        handler = handlers.get(plan.expert)
        if handler is None:
            raise RuntimeError(f"OYA PRIME için '{plan.expert}' uzmanı hazır değil.")
        return handler(prompt)
