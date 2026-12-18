import importlib.util
import json
import sys
import types
from pathlib import Path


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_contract_path = (
    Path(__file__).resolve().parents[1]
    / "contracts"
    / "paper_trail.py"
)

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _spec = importlib.util.spec_from_file_location(
        "paper_trail_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


def _work():
    return {
        "id": "https://openalex.org/W2626778328",
        "doi": "https://doi.org/10.48550/arxiv.1706.03762",
        "title": "Attention Is All You Need",
        "publication_year": 2017,
        "type": "conference-paper",
        "authorships": [
            {"author": {"display_name": "Ashish Vaswani"}},
            {"author": {"display_name": "Noam Shazeer"}},
        ],
        "primary_location": {
            "source": {
                "display_name": "Neural Information Processing Systems"
            }
        },
    }


def test_clean_doi_normalizes_case():
    assert _contract._clean_doi(
        "10.48550/arXiv.1706.03762"
    ) == "10.48550/arxiv.1706.03762"


def test_clean_doi_strips_url_and_prefix():
    expected = "10.48550/arxiv.1706.03762"

    assert _contract._clean_doi(
        "https://doi.org/10.48550/arxiv.1706.03762"
    ) == expected

    assert _contract._clean_doi(
        "doi:10.48550/arxiv.1706.03762"
    ) == expected


def test_clean_doi_rejects_invalid_values():
    for value in (
        "",
        "10.1/no",
        "https://evil.example/10.1234/abc",
        "10.1234/has space",
    ):
        try:
            _contract._clean_doi(value)
        except _UserError:
            pass
        else:
            raise AssertionError(f"Invalid DOI was accepted: {value!r}")


def test_extract_work_reads_openalex_metadata():
    result = _contract._extract_work(
        json.dumps(_work()),
        "10.48550/arxiv.1706.03762",
    )

    assert result == {
        "status": "OK",
        "doi": "10.48550/arxiv.1706.03762",
        "openalex_id": "https://openalex.org/W2626778328",
        "title": "Attention Is All You Need",
        "publication_year": 2017,
        "work_type": "conference-paper",
        "authors": ["Ashish Vaswani", "Noam Shazeer"],
        "venue": "Neural Information Processing Systems",
    }


def test_extract_work_rejects_doi_mismatch():
    assert _contract._extract_work(
        json.dumps(_work()),
        "10.1234/different",
    ) is None


def test_extract_work_reports_missing_title_as_incomplete():
    work = _work()
    work["title"] = " "

    assert _contract._extract_work(
        json.dumps(work),
        "10.48550/arxiv.1706.03762",
    ) == {
        "status": "DATA_INCOMPLETE",
        "doi": "10.48550/arxiv.1706.03762",
    }


def test_extract_work_reports_invalid_year_as_incomplete():
    work = _work()
    work["publication_year"] = None

    result = _contract._extract_work(
        json.dumps(work),
        "10.48550/arxiv.1706.03762",
    )

    assert result["status"] == "DATA_INCOMPLETE"


def test_extract_work_allows_missing_optional_authors_and_venue():
    work = _work()
    work.pop("primary_location")
    work["authorships"] = []

    result = _contract._extract_work(
        json.dumps(work),
        "10.48550/arxiv.1706.03762",
    )

    assert result["status"] == "OK"
    assert result["authors"] == []
    assert result["venue"] == ""


def test_extract_work_rejects_malformed_authorship():
    work = _work()
    work["authorships"] = [{"author": {}}]

    assert _contract._extract_work(
        json.dumps(work),
        "10.48550/arxiv.1706.03762",
    ) is None


def test_extract_work_rejects_malformed_json_and_wrong_shape():
    assert _contract._extract_work(
        "{bad json",
        "10.48550/arxiv.1706.03762",
    ) is None

    assert _contract._extract_work(
        "[]",
        "10.48550/arxiv.1706.03762",
    ) is None


def test_extract_work_rejects_oversized_response():
    assert _contract._extract_work(
        "x" * 16001,
        "10.48550/arxiv.1706.03762",
    ) is None
