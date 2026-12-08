from impact_agent import (
    RiskBreakdown,
    compute_heuristic_report,
    find_cross_module_impacts,
    parse_block_threshold,
    render_markdown,
)


def test_empty_diff_has_zero_low_risk_report():
    report = compute_heuristic_report([], [], [], "")

    assert report.overall_risk_score == 0
    assert report.risk_level == "LOW RISK"
    assert report.threshold_reached is False
    assert sum(report.breakdown.model_dump().values()) == report.overall_risk_score


def test_block_threshold_must_be_within_score_range():
    import argparse
    import pytest

    assert parse_block_threshold("85") == 85
    with pytest.raises(argparse.ArgumentTypeError):
        parse_block_threshold("101")


def test_reference_scanner_finds_changed_symbol_and_skips_comments():
    from impact_agent import SymbolChange

    changed = SymbolChange(
        file_path="src/auth.py",
        language="python",
        symbol_name="validate_session",
        change_type="signature_changed",
        existing_signature="def validate_session(token)",
        modified_signature="def validate_session(token, strict=False)",
        diff_summary="Signature changed",
    )
    impacts = find_cross_module_impacts(
        [changed],
        {
            "src/payments.py": "user = validate_session(token)\n",
            "src/docs.py": "# validate_session(token) is documented here\n",
        },
    )

    assert [(item.caller_file, item.line_number) for item in impacts] == [
        ("src/payments.py", 1)
    ]


def test_report_keeps_deterministic_score_and_escapes_untrusted_markdown():
    report = compute_heuristic_report([], [], [], "")
    untrusted = report.model_copy(
        update={
            "summary": "<img src=x onerror=alert(1)> `injected`",
            "recommended_actions": ["Review `src/<unsafe>.py`"],
        }
    )

    markdown = render_markdown(untrusted)

    assert report.overall_risk_score == 0
    assert "&lt;img src=x onerror=alert&#40;1&#41;&gt;" in markdown
    assert "&#96;injected&#96;" in markdown
    assert "<img src=x" not in markdown


def test_ai_enrichment_preserves_deterministic_breakdown(monkeypatch):
    import impact_agent

    baseline = compute_heuristic_report([], [], [], "")
    ai_response = baseline.model_copy(
        update={
            "overall_risk_score": 100,
            "risk_level": "CRITICAL RISK",
            "breakdown": RiskBreakdown(
                blast_radius=40,
                contract_api_stability=25,
                logic_state_complexity=20,
                test_coverage_gap=15,
            ),
            "summary": "AI summary",
        }
    )

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [
                    {"content": {"parts": [{"text": ai_response.model_dump_json()}]}}
                ]
            }

    def fake_post(url, **kwargs):
        assert url.endswith("/gemini-2.5-flash:generateContent")
        assert kwargs["headers"]["x-goog-api-key"] == "test-key"
        return Response()

    monkeypatch.setenv("AGENT_API_KEY", "test-key")
    monkeypatch.setenv("AGENT_PROVIDER", "gemini")
    monkeypatch.setenv("AGENT_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(impact_agent.requests, "post", fake_post)

    report = impact_agent.enrich_with_ai_if_configured(baseline, "diff", 85)

    assert report is not None
    assert report.overall_risk_score == baseline.overall_risk_score
    assert report.breakdown == baseline.breakdown
    assert report.risk_level == baseline.risk_level
    assert report.summary == "AI summary"


def test_gemini_failure_is_not_silently_reported_as_static(monkeypatch):
    import impact_agent
    import requests

    baseline = compute_heuristic_report([], [], [], "")
    monkeypatch.setenv("AGENT_API_KEY", "test-key")
    monkeypatch.setenv("AGENT_PROVIDER", "gemini")

    def fail_post(*args, **kwargs):
        raise requests.Timeout("provider timed out")

    monkeypatch.setattr(impact_agent.requests, "post", fail_post)

    try:
        impact_agent.enrich_with_ai_if_configured(baseline, "diff", 85)
    except RuntimeError as exc:
        assert "no report was produced" in str(exc)
    else:
        raise AssertionError("AI provider failure should be explicit")


def test_pr_report_comment_is_updated_instead_of_duplicated(monkeypatch):
    import impact_agent

    calls = []

    class Response:
        def __init__(self, value=None):
            self.value = value

        def raise_for_status(self):
            pass

        def json(self):
            return self.value

    def fake_get(url, **kwargs):
        calls.append(("get", url))
        return Response([{"body": "<!-- code-change-impact-agent -->", "url": "comment-url"}])

    def fake_patch(url, **kwargs):
        calls.append(("patch", url))
        return Response()

    def fail_post(*args, **kwargs):
        raise AssertionError("An existing agent comment should be updated.")

    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setattr(impact_agent.requests, "get", fake_get)
    monkeypatch.setattr(impact_agent.requests, "patch", fake_patch)
    monkeypatch.setattr(impact_agent.requests, "post", fail_post)

    impact_agent.post_github_pr_comment("owner/repo", 12, "report body")

    assert [call[0] for call in calls] == ["get", "patch"]
