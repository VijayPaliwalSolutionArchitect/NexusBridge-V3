"""api — FastAPI routers for the NexusBridge workspace + admin surfaces.

One file per surface (copilot/documens, saved queries, approvals, governance,
admin) keeps the dependency graph flat and the routes greppable. All routers
are mounted in app.main under the /v1 prefix.
"""
