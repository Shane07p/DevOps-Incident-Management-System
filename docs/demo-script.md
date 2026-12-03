# Demo script

The 10-minute live demo of Settle on the deployed app, step by step: who presents, how long each step takes,
what to do, and what the audience should see. The presenter of each step is the member who built that part
(see the [sprint records](3-project-management/sprints/README.md)). The night before, follow the
[demo-day checklist](demo-day-checklist.md); this script starts 30 minutes before the demo.

- App: https://dev-ops-incident-management-system.vercel.app
- Status page: https://dev-ops-incident-management-system.vercel.app/status/ followed by the org's slug
- Demo data: the demo org on the deployed app. The steps below need an Admin, an Engineer and a Viewer
  account; a `checkout` service on the status page, with on-call shifts and an escalation policy; the org's
  Grafana connected, with the demo shop sending logs and metrics; and a few resolved incidents for history
  search and insights. Check each of these the day before. Passwords are shared in the team channel, never
  in this repository.

## 30 minutes before

| When | Who | Do | Check |
| --- | --- | --- | --- |
| T−30 | Shane | Run `scripts/demo-warmup.sh` against production ([checklist](demo-day-checklist.md#t-24-hours-day-before-verification)) | Backend, AI service and demo shop answer `/health` with 200 |
| T−25 | Shane | Reset the demo shop: `curl -X POST "$DEMO_SHOP_URL/faults/reset" -H "Authorization: Bearer $DEMO_SHOP_CONTROL_TOKEN"` | `GET /faults` shows every switch off |
| T−20 | Shane | Open three browser windows, signed in as Admin, Engineer and Viewer; open the org's status page in a fourth | Each lands on Home; the status page shows every service Operational |
| T−15 | Dhruva | Open Grafana Cloud's alert rules for the demo shop | Rules are Normal |
| T−3 | Dhruva | Switch on the error spike (see below) | Checkout errors climb in Grafana within a minute; the rule fires about two minutes later |

```bash
curl -X POST "$DEMO_SHOP_URL/faults/error_spike" \
  -H "Authorization: Bearer $DEMO_SHOP_CONTROL_TOKEN" -H "Content-Type: application/json" \
  -d '{"enabled": true}'
```

## The demo (10 minutes)

| Time | Who | Do | Show |
| --- | --- | --- | --- |
| 0:00–1:00 | Shane | Open the landing page, sign in as Admin, open Home | What Settle is for; Home lists open incidents first, each with its SLA clock |
| 1:00–2:00 | Utsav B | Services → `checkout`: SLA targets per severity, on-call now and next, escalation levels; Service map → select `payments` | Targets are copied onto each incident; blast radius lists every service that depends on payments |
| 2:00–3:00 | Dhruva | Alerts inbox; open the incident Grafana opened for checkout | The Grafana alert opened one incident and repeats joined it (same correlation key), shown as Attached |
| 3:00–4:30 | Shlok, Het | As Engineer, Acknowledge; change severity with a reason; give Comms to another member; add a comment | Engineer becomes Lead; the response clock stops, the resolution clock keeps running; every change lands on the timeline |
| 4:30–6:00 | Dhruva, Himanshu | On the incident: logs and metrics for checkout around the incident; Investigate; accept one suggested action and reject another; Similar incidents | Hypotheses cite the real error logs and the error-rate jump; the decisions are recorded with who and when; nothing changes the incident by itself |
| 6:00–7:00 | Bhakti | Post a public update (draft it with AI, then edit); switch to the status page window | The customer sees Checkout degraded with the update, and none of the internal notes |
| 7:00–8:30 | Shane | Switch the fault off (`"enabled": false`); move the incident to Investigating, Identified, Monitoring, Resolved with a recovery note; try to Close | Close is refused: a SEV1 or SEV2 needs a reviewed postmortem |
| 8:30–9:15 | Bhakti, Shlok | Write the postmortem (or draft it with AI) and add a follow-up; a different member marks it reviewed; Close | The gate opens only after someone other than the author reviews |
| 9:15–10:00 | Het, Manan | Insights for 30 days; as Viewer, open the incident; as Admin, open the Audit log | MTTA, MTTR and SLA breaches; the Viewer sees everything and can change nothing; every change is audited |

Then the walk through the repository: issues per task, milestones per sprint, pull requests with reviews, and
CI on every pull request (Shane).

## If something fails

| Problem | What to do |
| --- | --- |
| The first request takes a minute | Render is cold-starting; the warm-up should prevent it. Keep talking through Home while it loads |
| Grafana has not opened the incident by 2:00 | Declare it by hand from Incidents → Declare incident (`checkout`, SEV2) and continue; mention the alert path in words |
| The AI investigation answers 503 | Say that the AI service is optional and the page keeps working, then move to the public update |
| Email does not arrive | Email is sent only for orgs listed in `MAIL_ALLOWED_ORGS`; the bell shows the same notification |

## Rehearsal

A rehearsal runs this script end to end on the deployed app, with the times taken and anything that broke,
written below.

| Date | Run by | Took | What broke | Fixed or noted |
| --- | --- | --- | --- | --- |
