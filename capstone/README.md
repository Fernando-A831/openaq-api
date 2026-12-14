# CST499 capstone: hardening OpenAQ API error handling

Fernando Alvarado · CSUMB CST499 · Fall 2026

This fork holds the evidence for my capstone: work on invalid-input handling in the
OpenAQ v3 API ([openaq/openaq-api](https://github.com/openaq/openaq-api)). None of these
branches have been submitted upstream yet.

## The sweep: bad input to all 39 v3 endpoints

![Before: 30 crashes and 6 bad values reaching the database out of 485 bad requests. After: all 485 return a proper 422.](before-after.svg)

`count_500s.py` sends 485 bad requests (bad bbox, coordinates, radius, limit, page, ids,
dates, iso, ...) to every v3 endpoint, with the database stubbed out. Run on the
`release-2026-12-02` branch (Dec 2, 2026):

| result                         | before | after |
|--------------------------------|-------:|------:|
| 500 crash                      |     30 |     0 |
| bad value reached the database |      6 |     0 |
| proper 422                     |    449 |   485 |

- Before: [`count_500s_before.csv`](count_500s_before.csv). After (all my fixes plus the
  shared-path change from #406): [`count_500s_after.csv`](count_500s_after.csv).
- All 30 crashes had the same cause as
  [#388](https://github.com/openaq/openaq-api/issues/388): errors from custom validators
  carry a raw `ValueError` that can't be turned into JSON. They hit 3 endpoints
  (/locations, /parameters, /providers), 10 each.
- On Dec 4 the maintainer merged [#417](https://github.com/openaq/openaq-api/pull/417),
  which fixes #388 in the same shared base class.

Run it from the repo root: `DOTENV=local python capstone/count_500s.py out.csv`

## Branches

All branches start from `release-2026-12-02`.

| branch | what it does |
|--------|--------------|
| [`fix/iso-validation`](https://github.com/Fernando-A831/openaq-api/tree/fix/iso-validation) | `iso=USA` or `iso=123` went to the database and came back as an empty result. Now it's a 422 asking for a 2-letter country code. |
| [`fix/pydantic-212-path-params`](https://github.com/Fernando-A831/openaq-api/tree/fix/pydantic-212-path-params) | The Int32 change (#413) crashed app startup on Pydantic 2.12+. Tested on 2.11, 2.12 and 2.13. (Upstream later moved to 2.14 another way.) |
| [`fix/release-stale-tests`](https://github.com/Fernando-A831/openaq-api/tree/fix/release-stale-tests) | The unit test file failed to load after a rename, so 0 tests ran. Also fixes a stale ORDER BY test. |
| [`fix/date-test-expectations`](https://github.com/Fernando-A831/openaq-api/tree/fix/date-test-expectations) | Builds on the branch above and fixes 5 date tests with wrong expectations. 88/88 pass. |
| [`fix/ci-test-workflow`](https://github.com/Fernando-A831/openaq-api/tree/fix/ci-test-workflow) | CI installed a file deleted in Feb 2025, so 0 of 7 runs passed. It now installs from poetry.lock. |

`test_validation_errors.py` is my route-level regression test for #388. It calls the real
/v3 routes, not a toy app.
