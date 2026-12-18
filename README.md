# PaperTrail

PaperTrail creates an on-chain bibliographic record for a scholarly work identified by DOI, using metadata from OpenAlex.

It records catalog metadata only. It does not verify peer review, authorship, or publication status.

## How it works

1. The caller provides a DOI.
2. The contract normalizes and validates the DOI format.
3. The contract retrieves the corresponding work from OpenAlex.
4. Independent evaluations compare the DOI, OpenAlex ID, title, publication year, work type, authors, and venue.
5. The contract stores the result, source URL, and response SHA-256 on-chain.

## Possible results

- `RECORDED`: Work metadata was found and stored.
- `DATA_INCOMPLETE`: The returned record did not include required bibliographic fields.
- `SOURCE_UNAVAILABLE`: OpenAlex could not be reached.
- `UNCLEAR`: The response could not be reliably interpreted.

## Contract interface

### `record_work(doi)`

Fetches and stores a bibliographic record. The function returns the record ID.

Example input:

    doi: 10.48550/arxiv.1706.03762

A DOI URL or `doi:` prefix is also accepted.

### `get_record(record_id)`

Returns the stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source

OpenAlex Works API:

`https://api.openalex.org/works/https://doi.org/{doi}`

OpenAlex is an open scholarly metadata catalog. Metadata may be incomplete or corrected over time.

## Deployment and live check

- Contract address: [`0xF753b9cD7b1A82F5eBe40ce4E94B4F55325E21d2`](https://explorer-studio.genlayer.com/address/0xF753b9cD7b1A82F5eBe40ce4E94B4F55325E21d2)
- Deployment transaction: [`0x08132e686b94e9476fb3eb73000396eb98c54caed813d2718c6ea999c103a895`](https://explorer-studio.genlayer.com/tx/0x08132e686b94e9476fb3eb73000396eb98c54caed813d2718c6ea999c103a895)
- Live record transaction: [`0x1c630d97c3b2e70278c6e1da688513390cab526552518abb40cc8e265dbab59d`](https://explorer-studio.genlayer.com/tx/0x1c630d97c3b2e70278c6e1da688513390cab526552518abb40cc8e265dbab59d)

The live example recorded DOI `10.48550/arxiv.1706.03762` as *Attention Is All You Need*, a conference paper published in 2017. OpenAlex returned eight author names and the venue Neural Information Processing Systems. The record ID is `0`. The response SHA-256 is `1f60d3a7b3a9ea5c52d8f0e4d064735185a257766dd1796534ce0d288a963dad`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

PaperTrail is an informational metadata demonstration. OpenAlex data may be incomplete, corrected, or edition-specific. A record is not proof of peer review, authorship, or publication status.
