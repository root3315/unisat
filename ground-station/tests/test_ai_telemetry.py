"""Tests for the AI telemetry explainer."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.ai_telemetry import (
    AITelemetryError,
    GeminiBackendError,
    assess_health,
    explain_telemetry,
)


def test_nominal_when_all_healthy():
    packets = {
        "EPS": {"battery_soc": 82, "total_w": 1.5},
        "OBC": {"cpu_temp_c": 35.0, "error_count": 0},
        "ADCS": {"pointing_error_deg": 0.8},
        "GNSS": {"fix_type": 3},
    }
    result = assess_health(packets)
    assert result.severity == "nominal"
    assert result.flags == []


def test_critical_battery_escalates():
    result = assess_health({"EPS": {"battery_soc": 9}})
    assert result.severity == "critical"
    assert any("Battery SOC critical" in f for f in result.flags)


def test_warning_does_not_override_critical():
    packets = {
        "EPS": {"battery_soc": 9},  # critical
        "ADCS": {"pointing_error_deg": 7.0},  # warning
    }
    result = assess_health(packets)
    assert result.severity == "critical"
    assert len(result.flags) == 2


def test_advisory_for_no_gnss_fix():
    result = assess_health({"GNSS": {"fix_type": 0}})
    assert result.severity == "advisory"


def test_unknown_subsystem_ignored():
    result = assess_health({"MYSTERY": {"foo": 1}})
    assert result.severity == "nominal"


def test_explain_nominal_text():
    text = explain_telemetry({"OBC": {"cpu_temp_c": 30.0}})
    assert "nominal" in text.lower()


def test_explain_lists_flags():
    text = explain_telemetry({"OBC": {"cpu_temp_c": 80.0}})
    assert "CRITICAL" in text
    assert "temperature" in text.lower()


def test_gemini_disabled_returns_rule_based():
    text = explain_telemetry(
        {"EPS": {"battery_soc": 9}}, use_gemini=True, api_key=None
    )
    assert "CRITICAL" in text


def test_gemini_missing_library_falls_back():
    # No real key/library available offline; must not raise.
    text = explain_telemetry(
        {"EPS": {"battery_soc": 9}},
        use_gemini=True,
        api_key="dummy-key",
    )
    assert "CRITICAL" in text


def test_exception_hierarchy():
    assert issubclass(GeminiBackendError, AITelemetryError)
