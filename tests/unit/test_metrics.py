from provengo.observability import metrics


def test_metrics_render_exposes_series():
    metrics.executions_total.labels("wf-test", "COMPLETED").inc()
    metrics.provider_requests.labels("llama", "ok").inc()
    body, content_type = metrics.render()
    text = body.decode()
    assert "provengo_executions_total" in text
    assert "provengo_provider_requests_total" in text
    assert "text/plain" in content_type
