import pytest

from app.utils.formatting import chunks, esc, money, render
from app.utils.ratelimit import RateLimiter
from app.utils.time import parse_duration


class TestFormatting:
    def test_esc(self):
        assert esc("<b>&</b>") == "&lt;b&gt;&amp;&lt;/b&gt;"

    def test_render_escapes_values_and_keeps_unknown(self):
        out = render("<b>{name}</b> {unknown}", name="<script>")
        assert out == "<b>&lt;script&gt;</b> {unknown}"

    def test_money(self):
        assert money(12345) == "¥123.45"
        assert money(0, "USD") == "$0.00"

    def test_chunks_never_exceeds_limit(self):
        text = "\n".join("x" * 100 for _ in range(100))
        parts = chunks(text, 300)
        assert all(len(p) <= 300 for p in parts)
        assert "".join(parts).replace("\n", "") == text.replace("\n", "")


class TestDuration:
    @pytest.mark.parametrize(
        "raw,seconds",
        [("30m", 1800), ("2h", 7200), ("1d", 86400), ("1h30m", 5400), ("45", 2700)],
    )
    def test_parse(self, raw, seconds):
        assert parse_duration(raw).total_seconds() == seconds

    def test_invalid(self):
        assert parse_duration("abc") is None
        assert parse_duration("") is None


class TestRateLimiter:
    def test_burst_then_block(self):
        limiter = RateLimiter()
        assert all(limiter.allow("u1", rate=1, burst=3) for _ in range(3))
        assert limiter.allow("u1", rate=1, burst=3) is False
        assert limiter.retry_after("u1", rate=1, burst=3) > 0

    def test_independent_keys(self):
        limiter = RateLimiter()
        assert limiter.allow("a", rate=1, burst=1)
        assert not limiter.allow("a", rate=1, burst=1)
        assert limiter.allow("b", rate=1, burst=1)
