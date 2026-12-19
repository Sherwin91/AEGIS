# Olostep public-intelligence demonstration

## Safety boundary

The advisory workflow accepts only the predefined public source records in `backend/app/intelligence.py`. It never submits conversation text, incident data, browser identifiers, arbitrary URLs, or QR destinations. Retrieved content is untrusted, schema-validated data; it cannot create executable detection rules. New items remain pending until an owner reviews and approves them. Cached approved guidance remains available when refresh fails.

## Offline demonstration

```bash
python3 aegis_olostep.py test
```

Open Threat Intelligence in the local UI. Curated seed cards must be described as curated/offline, not as live Olostep results. An `owner_approved` item represents a previously refreshed and locally approved advisory. The UI shows source attribution, review provenance, retrieval date, and expiry.

## Live refresh

Live refresh is an explicit paid operation and is not run at startup, in tests, during scenario replay, or during normal conversation processing. It requires a valid owner-shell `OLOSTEP_API_KEY`, `OLOSTEP_ALLOW_CREDIT_SPEND=true`, an owner-configured `OLOSTEP_MAX_CREDITS_PER_REFRESH`, a CLI budget within that cap, and the `--authorize-spend` flag:

```bash
python3 aegis_olostep.py refresh --authorize-spend --max-credits N
```

Inspect the displayed pending candidates and approve one by ID only after reviewing its source and extracted text:

```bash
python3 aegis_olostep.py approve ADVISORY_ID
```

The client checks provider credits before and after refresh where the documented endpoint is available. Extraction costs are estimated; observed credit use is only available when both balances are returned. No live request, balance, or credits consumed are claimed by this repository verification.

## Current capability status

- Fixed public-source scraping and strict extraction schema: implemented; mocked integration tests exist.
- Owner authorization, cache, pending review, approval and offline fallback: implemented.
- Live provider availability, current pricing/balance and competition account authorization: unverified.
- Automated published change timeline, rich filters and in-app review queue: not verified as implemented.
