"""SIMULATE providers for the NexusBridge API (PRD §10 demo mode).
Owner: SHIVAM ITCS · Doctrine: every external dependency has a faithful
in-process stand-in so `SIMULATE=1 uvicorn app.main:app` runs the full product
with no network and no credentials. The consensus seam is: same call shape,
deterministic output, no real side effects. Prod swaps these for real
integrations (Entra OIDC, MS Graph, Dataverse Web API, provider LLM pools) by
config change alone — never by editing a router.
"""
