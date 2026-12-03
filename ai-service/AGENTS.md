# AI service rules

Python with FastAPI, running models through Ollama by default. The project-wide rules are in the root
`AGENTS.md`; setup is in `README.md`. Run `pytest` before every pull request.

- **Suggest, never act.** The service returns suggestions and evidence. It never writes to the
  database and never changes an incident's status, SLA, or escalation.
- **Only the backend calls it.** The app must keep working when the service is down or slow, so
  every call has a timeout (`OLLAMA_TIMEOUT`).
- **Hosted chat is demo-only** (D37, NFR-12.1). Ollama is the default and provides all embeddings.
  Groq chat accepts only the explicitly configured demo org through the authenticated backend.
- **Credentials stay in the backend.** The Grafana token never reaches this service; it gets
  logs and metrics through the backend, or recorded fixtures in tests.
- **Pin exact versions** in `requirements.txt` (`==`), so builds repeat and Dependabot can track
  them.
- **CI has no model.** Tests use stubs or recorded data and mock HTTP calls to model providers.
- **Evidence comes from the recordings.** Tools and tests read the demo-shop recordings in
  `data/fixtures/scenarios/SCN-0X/`, never values typed into the code: data written to match the
  expected answer cannot catch a wrong one (`docs/lessons.md`, #215, #224).
