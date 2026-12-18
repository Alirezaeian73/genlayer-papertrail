# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import re


MAX_RESPONSE_LENGTH = 16000


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _clean_doi(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("DOI must be text")

    doi = value.strip()
    lower_doi = doi.lower()

    if lower_doi.startswith("https://doi.org/"):
        doi = doi[len("https://doi.org/"):]
    elif lower_doi.startswith("http://doi.org/"):
        doi = doi[len("http://doi.org/"):]
    elif lower_doi.startswith("doi:"):
        doi = doi[4:]

    doi = doi.strip()
    if len(doi) > 200 or re.fullmatch(
        r"10\.\d{4,9}/[A-Za-z0-9._;()/:-]+",
        doi,
    ) is None:
        raise gl.vm.UserError(
            "Enter a valid DOI, such as 10.48550/arxiv.1706.03762"
        )

    return doi.lower()


def _extract_authors(authorships):
    if not isinstance(authorships, list):
        return None

    names = []
    for authorship in authorships[:10]:
        if not isinstance(authorship, dict):
            return None

        author = authorship.get("author")
        if not isinstance(author, dict):
            return None

        name = author.get("display_name")
        if not isinstance(name, str) or not name.strip():
            return None

        names.append(name.strip())

    return names


def _extract_work(payload_text: str, requested_doi: str):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    returned_doi = payload.get("doi")
    if not isinstance(returned_doi, str):
        return None

    doi_match = re.search(
        r"10\.\d{4,9}/[A-Za-z0-9._;()/:-]+$",
        returned_doi.strip(),
        re.IGNORECASE,
    )
    if doi_match is None:
        return None

    canonical_doi = doi_match.group(0).lower()
    if canonical_doi != requested_doi:
        return None

    openalex_id = payload.get("id")
    title = payload.get("title")
    publication_year = payload.get("publication_year")
    work_type = payload.get("type")

    if (
        not isinstance(openalex_id, str)
        or not openalex_id.startswith("https://openalex.org/")
    ):
        return None

    if not isinstance(title, str) or not title.strip():
        return {
            "status": "DATA_INCOMPLETE",
            "doi": requested_doi,
        }

    if (
        isinstance(publication_year, bool)
        or not isinstance(publication_year, int)
        or publication_year < 1000
        or publication_year > 2100
    ):
        return {
            "status": "DATA_INCOMPLETE",
            "doi": requested_doi,
        }

    if not isinstance(work_type, str) or not work_type.strip():
        return {
            "status": "DATA_INCOMPLETE",
            "doi": requested_doi,
        }

    authors = _extract_authors(payload.get("authorships", []))
    if authors is None:
        return None

    primary_location = payload.get("primary_location")
    venue = ""
    if primary_location is not None:
        if not isinstance(primary_location, dict):
            return None
        source = primary_location.get("source")
        if source is not None:
            if not isinstance(source, dict):
                return None
            venue_name = source.get("display_name", "")
            if not isinstance(venue_name, str):
                return None
            venue = venue_name.strip()

    return {
        "status": "OK",
        "doi": requested_doi,
        "openalex_id": openalex_id,
        "title": title.strip(),
        "publication_year": publication_year,
        "work_type": work_type.strip(),
        "authors": authors,
        "venue": venue,
    }


class PaperTrail(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_work(self, doi: str) -> u256:
        doi = _clean_doi(doi)

        source_url = (
            "https://api.openalex.org/works/https://doi.org/"
            + doi
            + "?select=id,doi,title,publication_year,type,authorships,primary_location"
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            work = _extract_work(response_text, doi)
            if work is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            if work.get("status") == "OK":
                work["source_sha256"] = hashlib.sha256(
                    response_text.encode("utf-8")
                ).hexdigest()

            return _json(work)

        principle = (
            "Independently inspect the returned OpenAlex work JSON. Both results "
            "must agree on status and requested DOI. For status OK, require exact "
            "agreement on DOI, OpenAlex work ID, title, publication year, work type, "
            "author names, and venue. Ignore response hash differences only when "
            "all required bibliographic fields agree. Do not infer or invent "
            "bibliographic information."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        openalex_id = ""
        title = ""
        publication_year = None
        work_type = ""
        authors = []
        venue = ""
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "DATA_INCOMPLETE"
                and observed.get("doi") == doi
            ):
                status = "DATA_INCOMPLETE"

            elif (
                observed_status == "OK"
                and observed.get("doi") == doi
                and isinstance(observed.get("openalex_id"), str)
                and observed.get("openalex_id").startswith(
                    "https://openalex.org/"
                )
                and isinstance(observed.get("title"), str)
                and bool(observed.get("title").strip())
                and isinstance(observed.get("publication_year"), int)
                and not isinstance(observed.get("publication_year"), bool)
                and isinstance(observed.get("work_type"), str)
                and isinstance(observed.get("authors"), list)
                and all(
                    isinstance(name, str)
                    for name in observed.get("authors")
                )
                and isinstance(observed.get("venue"), str)
            ):
                status = "RECORDED"
                openalex_id = observed.get("openalex_id", "")
                title = observed.get("title", "")
                publication_year = observed.get("publication_year")
                work_type = observed.get("work_type", "")
                authors = observed.get("authors", [])
                venue = observed.get("venue", "")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "doi": doi,
            "openalex_id": openalex_id,
            "title": title,
            "publication_year": publication_year,
            "work_type": work_type,
            "authors": authors,
            "venue": venue,
            "source_name": "OpenAlex",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "OpenAlex is an open scholarly metadata catalog. Metadata may be "
                "incomplete, corrected, or edition-specific. This record is "
                "informational and is not proof of peer review, authorship, or "
                "publication status."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
