from pulseops.probes import check_http, check_tcp


def test_http_success_measures_latency(http_url):
    result = check_http(http_url + "/", 3)
    assert result.ok
    assert result.latency_ms > 0
    assert result.message == "HTTP 200"


def test_http_error_status_is_failure(http_url):
    result = check_http(http_url + "/error", 3)
    assert not result.ok
    assert result.latency_ms is None
    assert result.message == "HTTP 500"


def test_http_timeout(http_url):
    result = check_http(http_url + "/slow", 0.2)
    assert not result.ok
    assert result.message == "timeout"


def test_http_connection_failure(closed_port):
    # Windows retries a refused connect for about 2 s, so allow more than that.
    result = check_http(f"http://127.0.0.1:{closed_port}/", 5)
    assert not result.ok
    assert result.message == "connection failed"


def test_tcp_success(tcp_port):
    result = check_tcp("127.0.0.1", tcp_port, 3)
    assert result.ok
    assert result.latency_ms >= 0


def test_tcp_refused(closed_port):
    result = check_tcp("127.0.0.1", closed_port, 5)
    assert not result.ok
    assert result.message == "connection refused"


def test_tcp_name_resolution_failure():
    # ".invalid" is reserved and never resolves.
    result = check_tcp("no-such-host.invalid", 80, 3)
    assert not result.ok
    assert result.message == "name resolution failed"
