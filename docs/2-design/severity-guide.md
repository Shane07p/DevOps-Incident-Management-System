# Severity Guide

Severity levels define the impact of an incident and determine the response and resolution targets.

## SEV1 — Critical

Total or near-total service outage affecting all or most users. Business-critical operations are
stopped. Requires immediate response from all available responders.

**Examples:** payment service fully down, authentication unreachable for all users, data loss in
progress.

## SEV2 — High

Significant degradation of a core service. A large portion of users are affected or a critical
business function is unavailable. Requires urgent attention.

**Examples:** checkout timeouts affecting 30 % of users, API error rate above 10 %, payments slow
but not fully down.

## SEV3 — Moderate

Partial or intermittent degradation. A minority of users are affected, or a non-critical feature is
unavailable. Requires a prompt fix within business hours.

**Examples:** occasional 5xx errors on a secondary endpoint, dashboard loading slowly, one region
degraded while others are healthy.

## SEV4 — Low

Cosmetic or minor issue with negligible user impact. No data loss or availability risk.

**Examples:** typo in an error message, non-critical widget failing to render, a background job
running slightly slower than usual.

## Triage keyword reference

The `/triage` endpoint uses deterministic, case-insensitive matching of whole words and phrases.
It suggests a severity for the responder to review.

| Severity | Phrases | Single terms |
| --- | --- | --- |
| SEV1 | total outage, 0% success, service unavailable, all users, fully down, critical failure, payment fully, 100% error, complete failure, data loss | outage, down, unavailable, unreachable |
| SEV2 | partial outage, high error rate, elevated latency, most users, checkout fail, payment fail, auth fail | timeout, degraded, majority, slow, 50%, gateway, significant, urgent |
| SEV3 | some users, non-critical, one region, few users | intermittent, flapping, minority, occasional, partial, sporadic |
| SEV4 | slow render, not urgent, ui issue, low priority, background job | cosmetic, typo, minor |

The rules check SEV1, SEV2 and SEV4 phrases in that order, then SEV1 and SEV2 terms.
If at least half of the classified similar incidents were SEV1 or SEV2, the hint is SEV2.
Otherwise the rules check SEV3 phrases and terms, then SEV4 terms. The default is SEV3.
