"""app — NexusBridge V2 FastAPI service.

Owns HTTP + orchestration. All intelligence lives in services/: nexus_bridge
(engine), connectors, mcp (write path), ai_router (LLM routing). This app is
the thinnest shell that holds them together and enforces tenant context on
every request (deps.py).
"""
