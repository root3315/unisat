"""AI Telemetry Explainer — natural-language health reports.

Turns decoded subsystem telemetry into a concise operator-facing
assessment. A deterministic rule-based engine is the default backend so
the module works fully offline; an optional Google Gemini backend can
produce richer narrative text when an API key is configured. Any Gemini
failure degrades gracefully back to the rule-based summary, so a missing
key or network outage never breaks the ground station.
"""

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


class AITelemetryError(Exception):
    """Base error for the AI telemetry module."""


class GeminiBackendError(AITelemetryError):
    """Raised when the optional Gemini backend cannot be reached."""


# Severity ladder, ordered from healthy to most severe.
SEVERITY_ORDER = ("nominal", "advisory", "warning", "critical")


@dataclass
class HealthAssessment:
    """Structured result of a rule-based telemetry assessment."""

    severity: str = "nominal"
    flags: list[str] = field(default_factory=list)

    def escalate(self, level: str, message: str) -> None:
        """Record a flag and raise severity to ``level`` if higher."""
        self.flags.append(message)
        if SEVERITY_ORDER.index(level) > SEVERITY_ORDER.index(self.severity):
            self.severity = level


def _assess_eps(values: Mapping[str, Any], out: HealthAssessment) -> None:
    """Apply electrical power subsystem thresholds."""
    soc = values.get("battery_soc")
    if isinstance(soc, (int, float)):
        if soc < 15:
            out.escalate("critical", f"Battery SOC critical: {soc:.0f}%")
        elif soc < 30:
            out.escalate("warning", f"Battery SOC low: {soc:.0f}%")
    power = values.get("total_w")
    if isinstance(power, (int, float)) and power < 0:
        out.escalate("advisory", f"Net power negative: {power:.1f} W")


def _assess_obc(values: Mapping[str, Any], out: HealthAssessment) -> None:
    """Apply on-board computer thresholds."""
    temp = values.get("cpu_temp_c")
    if isinstance(temp, (int, float)):
        if temp > 75:
            out.escalate("critical", f"OBC temperature high: {temp:.0f} C")
        elif temp > 60:
            out.escalate("warning", f"OBC temperature elevated: {temp:.0f} C")
    errors = values.get("error_count")
    if isinstance(errors, int) and errors > 0:
        out.escalate("advisory", f"OBC error count: {errors}")


def _assess_adcs(values: Mapping[str, Any], out: HealthAssessment) -> None:
    """Apply attitude determination and control thresholds."""
    err = values.get("pointing_error_deg")
    if isinstance(err, (int, float)):
        if err > 15:
            out.escalate("critical", f"Pointing error severe: {err:.1f} deg")
        elif err > 5:
            out.escalate("warning", f"Pointing error high: {err:.1f} deg")


def _assess_gnss(values: Mapping[str, Any], out: HealthAssessment) -> None:
    """Apply navigation thresholds."""
    if values.get("fix_type") == 0:
        out.escalate("advisory", "GNSS has no position fix")


_ASSESSORS = {
    "EPS": _assess_eps,
    "OBC": _assess_obc,
    "ADCS": _assess_adcs,
    "GNSS": _assess_gnss,
}


def assess_health(
    packets: Mapping[str, Mapping[str, Any]],
) -> HealthAssessment:
    """Run rule-based health checks over decoded telemetry.

    Args:
        packets: Mapping of subsystem name (e.g. ``"EPS"``) to its
            decoded field dictionary.

    Returns:
        A :class:`HealthAssessment` with overall severity and flags.
    """
    result = HealthAssessment()
    for subsystem, values in packets.items():
        assessor = _ASSESSORS.get(subsystem)
        if assessor is not None:
            assessor(values, result)
    return result


def _rule_based_text(assessment: HealthAssessment) -> str:
    """Render a deterministic summary from an assessment."""
    if assessment.severity == "nominal":
        return "All monitored subsystems nominal. No anomalies detected."
    header = f"Overall status: {assessment.severity.upper()}."
    bullets = "\n".join(f"- {flag}" for flag in assessment.flags)
    return f"{header}\n{bullets}"


def _build_prompt(
    packets: Mapping[str, Mapping[str, Any]],
    assessment: HealthAssessment,
) -> str:
    """Compose the Gemini prompt from telemetry and rule findings."""
    return (
        "You are a satellite ground-station operator assistant. Given the "
        "decoded telemetry and rule-based findings below, write a concise "
        "(<=120 word) plain-language status report and recommend the next "
        "operator action.\n\n"
        f"Telemetry: {dict(packets)}\n"
        f"Rule severity: {assessment.severity}\n"
        f"Rule flags: {assessment.flags}\n"
    )


def _gemini_explain(prompt: str, api_key: str, model: str) -> str:
    """Call Gemini; raise :class:`GeminiBackendError` on any failure."""
    try:
        import google.generativeai as genai  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise GeminiBackendError(
            "google-generativeai is not installed"
        ) from exc
    try:  # pragma: no cover - requires network and credentials
        genai.configure(api_key=api_key)
        response = genai.GenerativeModel(model).generate_content(prompt)
        return str(response.text).strip()
    except Exception as exc:  # pragma: no cover - network/credential errors
        raise GeminiBackendError(str(exc)) from exc


def explain_telemetry(
    packets: Mapping[str, Mapping[str, Any]],
    *,
    use_gemini: bool = False,
    api_key: Optional[str] = None,
    model: str = "gemini-2.0-flash",
) -> str:
    """Produce a natural-language health report for telemetry.

    The rule-based backend is always computed first. When ``use_gemini``
    is set and an ``api_key`` is supplied, a richer narrative is requested
    from Gemini; any backend error falls back to the rule-based text.

    Args:
        packets: Mapping of subsystem name to decoded field dictionary.
        use_gemini: Enable the optional Gemini narrative backend.
        api_key: Gemini API key; required when ``use_gemini`` is true.
        model: Gemini model identifier.

    Returns:
        A human-readable status report string.
    """
    assessment = assess_health(packets)
    fallback = _rule_based_text(assessment)
    if not use_gemini or not api_key:
        return fallback
    try:
        prompt = _build_prompt(packets, assessment)
        return _gemini_explain(prompt, api_key, model)
    except GeminiBackendError:
        return fallback
