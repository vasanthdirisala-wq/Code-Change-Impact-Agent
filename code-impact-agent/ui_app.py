#!/usr/bin/env python3
"""Local Streamlit interface for the Code Change Impact Agent."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

import streamlit as st
import plotly.graph_objects as go
from pydantic import ValidationError

from schemas import ImpactReport

ANALYZER_PATH = Path(__file__).with_name("impact_agent.py")
DEFAULT_REPOSITORY = str(Path(__file__).resolve().parents[1])


def run_analysis(
    repository_path: str,
    base_ref: str,
    head_ref: str,
    threshold: int,
    gemini_api_key: Optional[str] = None,
    gemini_model: str = "gemini-2.5-flash",
) -> ImpactReport:
    repository = Path(repository_path).expanduser().resolve()
    if not repository.is_dir():
        raise ValueError(f"Repository folder does not exist: {repository}")
    if not base_ref.strip() or not head_ref.strip():
        raise ValueError("Both base and head Git refs are required.")
    if not 0 <= threshold <= 100:
        raise ValueError("Risk threshold must be between 0 and 100.")

    env = os.environ.copy()
    env.pop("AGENT_API_KEY", None)
    env.pop("AGENT_PROVIDER", None)
    env.pop("AGENT_MODEL", None)
    env["PYTHONIOENCODING"] = "utf-8"
    if gemini_api_key:
        env["AGENT_API_KEY"] = gemini_api_key
        env["AGENT_PROVIDER"] = "gemini"
        env["AGENT_MODEL"] = gemini_model

    with tempfile.TemporaryDirectory(prefix="impact-agent-ui-") as output_dir:
        report_path = Path(output_dir) / "impact-report.json"
        command = [
            sys.executable,
            str(ANALYZER_PATH),
            "--repo",
            str(repository),
            "--base",
            base_ref.strip(),
            "--head",
            head_ref.strip(),
            "--block-threshold",
            str(threshold),
            "--json-out",
            str(report_path),
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=300,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Analysis exceeded the 5-minute time limit.") from exc
        except OSError as exc:
            raise RuntimeError("Unable to start the analyzer. Check the Python installation.") from exc

        if result.returncode != 0:
            details = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(details or f"Analyzer exited with status {result.returncode}.")
        if not report_path.is_file():
            raise RuntimeError("Analyzer completed without producing a JSON report.")
        try:
            return ImpactReport.model_validate_json(report_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, json.JSONDecodeError) as exc:
            raise RuntimeError("Analyzer produced a report that could not be validated.") from exc


def render_report(report: ImpactReport, threshold: int) -> None:
    risk_colors = {
        "LOW RISK": "#16a34a",
        "MEDIUM RISK": "#ca8a04",
        "HIGH RISK": "#ea580c",
        "CRITICAL RISK": "#dc2626",
    }
    gauge = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=report.overall_risk_score,
            number={"suffix": " / 100", "font": {"size": 34, "color": "#0f172a"}},
            title={"text": "Overall impact score"},
            gauge={
                "axis": {"range": [0, 100], "dtick": 20, "tickcolor": "#64748b"},
                "bar": {"color": risk_colors[report.risk_level], "thickness": 0.3},
                "bgcolor": "white",
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 30], "color": "#dcfce7"},
                    {"range": [30, 60], "color": "#fef9c3"},
                    {"range": [60, 85], "color": "#ffedd5"},
                    {"range": [85, 100], "color": "#fee2e2"},
                ],
                "threshold": {
                    "line": {"color": "#0f172a", "width": 4},
                    "thickness": 0.8,
                    "value": threshold,
                },
            },
        )
    )
    gauge.update_layout(
        height=280,
        margin={"l": 24, "r": 24, "t": 52, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)",
    )

    gauge_col, status_col = st.columns([1.4, 1])
    gauge_col.plotly_chart(gauge, use_container_width=True, config={"displayModeBar": False})
    status_col.metric("Risk level", report.risk_level)
    if report.threshold_reached:
        status_col.warning("Threshold reached. Review carefully; this local UI does not block merges.")
    else:
        status_col.success("Below the configured threshold.")
    status_col.caption("The black marker on the gauge shows your configured threshold.")

    st.subheader("Summary")
    st.text(report.summary)
    st.caption(f"Analysis mode: {report.analysis_mode}")

    st.subheader("Risk breakdown")
    dimensions = [
        ("Blast radius", report.breakdown.blast_radius, 40),
        ("Contract / API stability", report.breakdown.contract_api_stability, 25),
        ("Logic / state complexity", report.breakdown.logic_state_complexity, 20),
        ("Test coverage gap", report.breakdown.test_coverage_gap, 15),
    ]
    labels = [dimension[0] for dimension in dimensions]
    points = [dimension[1] for dimension in dimensions]
    maxima = [dimension[2] for dimension in dimensions]
    percentages = [round(point / maximum * 100, 1) for point, maximum in zip(points, maxima)]
    breakdown = go.Figure()
    breakdown.add_trace(
        go.Bar(
            y=labels,
            x=[100] * len(labels),
            orientation="h",
            marker_color="#e2e8f0",
            hoverinfo="skip",
            showlegend=False,
        )
    )
    breakdown.add_trace(
        go.Bar(
            y=labels,
            x=percentages,
            orientation="h",
            marker_color=risk_colors[report.risk_level],
            text=[f"{point} / {maximum}" for point, maximum in zip(points, maxima)],
            textposition="inside",
            insidetextanchor="middle",
            customdata=[[point, maximum] for point, maximum in zip(points, maxima)],
            hovertemplate="%{y}: %{customdata[0]} / %{customdata[1]} points<extra></extra>",
            showlegend=False,
        )
    )
    breakdown.update_layout(
        barmode="overlay",
        height=250,
        margin={"l": 8, "r": 20, "t": 16, "b": 36},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis={
            "range": [0, 100],
            "ticksuffix": "%",
            "title": "Share of each category's maximum risk points",
            "gridcolor": "#e2e8f0",
        },
        yaxis={"autorange": "reversed"},
        showlegend=False,
    )
    st.plotly_chart(breakdown, use_container_width=True, config={"displayModeBar": False})

    st.subheader("Changed symbols")
    if report.changed_symbols:
        st.dataframe(
            [symbol.model_dump() for symbol in report.changed_symbols],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("No supported symbol-level changes were detected.")

    st.subheader("Impacted modules")
    if report.impacted_modules:
        st.dataframe(
            [impact.model_dump() for impact in report.impacted_modules],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("No likely external references were found.")

    st.subheader("Recommended actions")
    for action in report.recommended_actions:
        st.text(f"- {action}")

    st.download_button(
        "Download JSON report",
        data=report.model_dump_json(indent=2),
        file_name="impact-report.json",
        mime="application/json",
    )


st.set_page_config(page_title="Code Change Impact Agent", layout="wide")
st.title("Code Change Impact Agent")
st.caption("Analyze a local Git repository and review its cross-module impact score.")

with st.form("impact-analysis"):
    repository_path = st.text_input("Local Git repository folder", value=DEFAULT_REPOSITORY)
    base_col, head_col = st.columns(2)
    base_ref = base_col.text_input("Base ref", value="origin/main", help="For example: origin/main")
    head_ref = head_col.text_input("Head ref", value="WORKTREE", help="Use WORKTREE to include local uncommitted changes.")
    threshold = st.slider("Risk threshold", min_value=0, max_value=100, value=85)
    use_gemini = st.checkbox("Use Gemini semantic enrichment (optional)")
    gemini_api_key = st.text_input(
        "Gemini API key",
        type="password",
        disabled=not use_gemini,
        help="Used only for this analysis; it is not saved by this app.",
    )
    gemini_model = st.text_input("Gemini model", value="gemini-2.5-flash", disabled=not use_gemini)
    submitted = st.form_submit_button("Analyze changes", type="primary")

if submitted:
    st.session_state.pop("impact_report", None)
    if use_gemini and not gemini_api_key.strip():
        st.error("Enter a Gemini API key or turn off Gemini enrichment.")
    else:
        try:
            with st.spinner("Analyzing the repository changes..."):
                st.session_state["impact_report"] = run_analysis(
                    repository_path=repository_path,
                    base_ref=base_ref,
                    head_ref=head_ref,
                    threshold=threshold,
                    gemini_api_key=gemini_api_key.strip() if use_gemini else None,
                    gemini_model=gemini_model.strip() or "gemini-2.5-flash",
                )
                st.session_state["impact_threshold"] = threshold
        except (RuntimeError, ValueError) as exc:
            st.error("Analysis failed.")
            with st.expander("Error details"):
                st.code(str(exc))

if st.session_state.get("impact_report") is not None:
    render_report(
        st.session_state["impact_report"],
        st.session_state.get("impact_threshold", 85),
    )
