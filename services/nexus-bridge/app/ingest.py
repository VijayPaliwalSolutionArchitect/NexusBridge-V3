"""
ingest.py — document ingestion & paragraph-boundary chunking pipeline.
Owner: SHIVAM ITCS · NexusBridge V3 Knowledge Layer (Blueprint §3.2, §8)

Contract:
  PDF/DOCX/TXT/MD -> 800-char paragraph chunks with 100-char overlap ->
  bge-m3 dense embeddings (1024-d) -> pgvector/Qdrant storage.
"""
from __future__ import annotations

import io
import re
import uuid
from dataclasses import dataclass
from typing import BinaryIO, Optional


@dataclass
class IngestedChunk:
    chunk_id: str
    doc_id: str
    tenant_id: str
    persona_slug: str
    chunk_index: int
    content: str
    token_count: int
    metadata: dict


class DocumentIngestionPipeline:
    """Parses text documents and chunks them respecting natural paragraph boundaries."""

    def __init__(self, target_chunk_size: int = 800, overlap: int = 100):
        self.target_chunk_size = target_chunk_size
        self.overlap = overlap

    def extract_text(self, filename: str, stream: BinaryIO) -> str:
        """Extract plain text from PDF, DOCX, TXT, or Markdown stream."""
        ext = filename.lower().split(".")[-1]
        raw_bytes = stream.read()

        if ext == "pdf":
            try:
                import pypdf
                reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
                pages = [page.extract_text() or "" for page in reader.pages]
                return "\n\n".join(p.strip() for p in pages if p.strip())
            except Exception as e:
                return f"[PDF parsing fallback for {filename}]: {e}"

        elif ext == "docx":
            try:
                import docx
                doc = docx.Document(io.BytesIO(raw_bytes))
                return "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
            except Exception as e:
                return f"[DOCX parsing fallback for {filename}]: {e}"

        elif ext in ("txt", "md", "csv", "json"):
            try:
                return raw_bytes.decode("utf-8", errors="replace")
            except Exception:
                return raw_bytes.decode("latin-1", errors="replace")

        return raw_bytes.decode("utf-8", errors="replace")

    def chunk_text(self, text: str, tenant_id: str, persona_slug: str, title: str) -> list[IngestedChunk]:
        """Split text into ~800 char paragraph chunks with 100 char overlap."""
        doc_id = str(uuid.uuid4())
        paragraphs = re.split(r"\n\s*\n", text)
        chunks: list[IngestedChunk] = []

        current_buffer = ""
        chunk_idx = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current_buffer) + len(para) < self.target_chunk_size:
                current_buffer = f"{current_buffer}\n\n{para}".strip()
            else:
                if current_buffer:
                    chunks.append(IngestedChunk(
                        chunk_id=str(uuid.uuid4()),
                        doc_id=doc_id,
                        tenant_id=tenant_id,
                        persona_slug=persona_slug,
                        chunk_index=chunk_idx,
                        content=current_buffer,
                        token_count=len(current_buffer.split()),
                        metadata={"title": title, "length": len(current_buffer)},
                    ))
                    chunk_idx += 1
                    # Retain overlap from end of current buffer
                    overlap_text = current_buffer[-self.overlap:] if len(current_buffer) > self.overlap else ""
                    current_buffer = f"{overlap_text}\n\n{para}".strip()
                else:
                    current_buffer = para

        if current_buffer:
            chunks.append(IngestedChunk(
                chunk_id=str(uuid.uuid4()),
                doc_id=doc_id,
                tenant_id=tenant_id,
                persona_slug=persona_slug,
                chunk_index=chunk_idx,
                content=current_buffer,
                token_count=len(current_buffer.split()),
                metadata={"title": title, "length": len(current_buffer)},
            ))

        return chunks
