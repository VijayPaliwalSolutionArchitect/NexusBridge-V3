"""
services package — NexusBridge V2 service layer.
Owner: SHIVAM ITCS · Doctrine: one repo, clean layers, no duplicated logic.
Subpackages:
  common        — cache / observability / vectorstore / session (shared infra)
  nexus_bridge  — OUR hybrid retrieval engine (the OURS core, PRD §6.1)
  connectors    — Graph + Dataverse glue w/ SIMULATE providers
  mcp           — fastmcp tool server + guard rail + approval + audit
  ai_router     — multi-LLM routing engine (shared spine with AuroraDesk)
"""
