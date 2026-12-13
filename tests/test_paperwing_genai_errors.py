"""A refused request's error body, however Google wraps it, becomes a GeminiError with its message (houyi-long v1's
beat 46 failed on "'list' object has no attribute 'get'" instead), and nothing is recorded as paid."""
import pytest

from paperwing.genai import Client, GeminiError, Ledger


class _Resp:
    def __init__(self, status, body=None, text=""):
        self.status_code, self._body, self.text = status, body, text

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class _Session:
    def __init__(self, resp):
        self.resp, self.posts = resp, 0

    def post(self, *a, **k):
        self.posts += 1
        return self.resp


ERR = {"code": 400, "status": "INVALID_ARGUMENT",
       "message": "Interpolation duration 12 seconds exceeds maximum duration 10 seconds"}


@pytest.mark.parametrize("body", [{"error": ERR}, [{"error": ERR}]])
def test_a_refusal_reads_its_message_whether_or_not_it_is_wrapped_in_a_list(tmp_path, body):
    ledger = Ledger(str(tmp_path / "spend.json"))
    ai = Client(api_key="test", ledger=ledger, session=_Session(_Resp(400, body)), log=lambda *a: None)
    with pytest.raises(GeminiError) as e:
        ai.interactions_create({"model": "gemini-omni-1.2-flash", "response_format": {"duration": "12s"}})
    assert "400 INVALID_ARGUMENT" in str(e.value) and "exceeds maximum duration" in str(e.value)
    assert ledger.total == 0


@pytest.mark.parametrize("body", [[], ["odd"], {"error": "quota"}, {"something": 1}])
def test_an_unusual_error_body_still_fails_as_a_gemini_error(tmp_path, body):
    ai = Client(api_key="test", ledger=Ledger(str(tmp_path / "spend.json")),
                session=_Session(_Resp(400, body, text="raw text")), log=lambda *a: None)
    with pytest.raises(GeminiError) as e:
        ai.generate_content("gemini-4-hydrogen", "hi")
    assert str(e.value).startswith("400")
