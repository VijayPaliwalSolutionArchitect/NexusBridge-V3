# NexusBridge V3 — Hybrid RAG Architecture & RAGFlow-Informed Build

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Component:** `services/nexus-bridge` & `services/nexus_bridge`  
> **Key References:** BAAI `bge-m3`, `bge-reranker-v2-m3`, RAGFlow DeepDoc Chunking  

---

## 1. Why Hybrid Retrieval Matters

Naive RAG pipelines that rely exclusively on dense vector embeddings suffer from well-documented failure modes in enterprise environments:
1. **Keyword Blindness:** Dense embeddings struggle with exact alphanumeric strings like product serial numbers, invoice IDs (`INV-2026-992`), or executive names (`Vijay Paliwal`).
2. **Context Dilution:** Splitting documents strictly by token counts breaks tables, legal paragraphs, and financial balance sheets across arbitrary boundaries.
3. **Cross-Source Asymmetry:** SharePoint document text, Outlook email threads, and Dynamics 365 Dataverse relational records have distinct schemas and token distributions.

NexusBridge V3 solves these challenges using an advanced **Hybrid Retrieval & Rerank Architecture** inspired by the best patterns in RAGFlow and BAAI research.

---

## 2. The 5-Stage Retrieval Pipeline

```
Raw Documents (PDF / DOCX / TXT / MD)
  │
  ├─► Stage 1: Paragraph-Aware Chunking (800-char window, 100-char overlap)
  │
  ├─► Stage 2: Dual Indexing
  │      ├─► Dense Index: bge-m3 (1024-dim dense vectors) → Qdrant / pgvector
  │      └─► Sparse Index: BM25 token index → In-memory / PostgreSQL FTS
  │
  ├─► Stage 3: Multi-Leg Parallel Retrieval
  │      ├─► Leg A: Dense semantic search (top 20)
  │      ├─► Leg B: Sparse keyword search (top 20)
  │      ├─► Leg C: Live Graph connector (SharePoint/OneDrive)
  │      └─► Leg D: Live Dataverse connector (Leads/Accounts)
  │
  ├─► Stage 4: Reciprocal Rank Fusion (RRF with k = 60)
  │
  ├─► Stage 5: Cross-Encoder Reranking (bge-reranker-v2-m3)
  │
  └─► Grounding Check & Citation Card Generation
```

---

## 3. Mathematical Formulation of Reciprocal Rank Fusion (RRF)

Rather than attempting to normalize and calibrate disparate score distributions (cosine similarity vs BM25 log-odds scores), NexusBridge uses Reciprocal Rank Fusion:

$$RRF\_Score(d \in D) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$

Where:
- $M$ is the set of retrieval systems (dense semantic leg, sparse lexical leg, connector leg).
- $r_m(d)$ is the rank of document $d$ in system $m$ (1-indexed).
- $k$ is the smoothing constant, set to $k = 60$ (the empirically optimal constant identified by Cormack et al.).

RRF rewards documents that rank consistently high across multiple independent retrieval methods while preventing outliers from skewing the final candidate pool.

---

## 4. Chunking Strategy: What We Adopted & What We Trimmed

From RAGFlow and modern document intelligence practices:
- **Adopted:** Paragraph-aware boundary detection. Chunks never split mid-sentence or mid-financial metric.
- **Adopted:** Preserved document metadata (`title`, `source`, `department`, `page_number`, `author`) attached directly to each vector payload.
- **Trimmed:** Heavy OCR deep-learning models (like PaddleOCR/LayoutLM). For corporate M365 environments, native text extraction from DOCX, PDF, and XLSX yields 10x faster ingestion with zero GPU requirements in local simulation mode.

---

## 5. Provenance & Citation Card Grounding

Every claim made by the Copilot generator must be grounded in an extracted chunk.
When an answer is synthesized:
1. Candidate source excerpts are mapped to inline bracketed markers: `[Doc: d1]`, `[Lead: lead-1]`.
2. Each marker is backed by a structured `SourceCard` object containing:
   - `id`: Unique chunk/record identifier.
   - `title`: Human-readable document name.
   - `source`: `"sharepoint"`, `"onedrive"`, `"dataverse"`, or `"exchange"`.
   - `path`: URL or repository breadcrumb.
   - `excerpt`: The exact 100-200 character supporting sentence.
   - `relevance`: The calculated fusion/rerank relevance score ($0.0 \dots 1.0$).
