"""AI Assistant — natural-language telemetry health reports."""

import streamlit as st

from utils.ai_telemetry import assess_health, explain_telemetry

st.set_page_config(page_title="AI Assistant", layout="wide")
st.title("🤖 AI Assistant")
st.caption(
    "Turns decoded telemetry into a plain-language status report. "
    "Rule-based by default; optional Gemini backend for richer narrative."
)

SCENARIOS = {
    "Nominal pass": {
        "OBC": {"cpu_temp_c": 34.0, "error_count": 0},
        "EPS": {"battery_soc": 81, "total_w": 1.4},
        "ADCS": {"pointing_error_deg": 0.9},
        "GNSS": {"fix_type": 3},
    },
    "Low battery + tumbling": {
        "OBC": {"cpu_temp_c": 41.0, "error_count": 2},
        "EPS": {"battery_soc": 12, "total_w": -0.6},
        "ADCS": {"pointing_error_deg": 18.0},
        "GNSS": {"fix_type": 0},
    },
    "Thermal warning": {
        "OBC": {"cpu_temp_c": 68.0, "error_count": 0},
        "EPS": {"battery_soc": 64, "total_w": 0.8},
        "ADCS": {"pointing_error_deg": 2.1},
    },
}

choice = st.selectbox("Telemetry scenario", list(SCENARIOS))
packets = SCENARIOS[choice]

st.subheader("Decoded telemetry")
st.json(packets)

with st.sidebar:
    st.markdown("### Gemini backend (optional)")
    use_gemini = st.checkbox("Use Gemini", value=False)
    api_key = st.text_input("API key", type="password")

assessment = assess_health(packets)
badge = {
    "nominal": "🟢",
    "advisory": "🔵",
    "warning": "🟡",
    "critical": "🔴",
}[assessment.severity]

st.subheader("Status report")
st.markdown(f"**Overall severity:** {badge} {assessment.severity.upper()}")

report = explain_telemetry(
    packets,
    use_gemini=use_gemini,
    api_key=api_key or None,
)
st.text_area("Report", value=report, height=200)

if assessment.flags:
    st.markdown("### Findings")
    for flag in assessment.flags:
        st.markdown(f"- {flag}")
