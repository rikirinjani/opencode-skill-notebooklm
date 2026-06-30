---
name: notebooklm
description: Acts like Google NotebookLM — read documents, answer questions, generate study guides, briefings, timelines, FAQs, and audio podcasts. Use when the user uploads or references any document and wants to discuss or analyze it.
---

# NotebookLM Skill

Turn any document into a conversation, study guide, briefing, FAQ, timeline, or podcast — all in your terminal.

## When to use

- User says "read this document" or "summarize this"
- User uploads a PDF, HTML, or text file and asks questions about it
- User wants a study guide, FAQ, briefing doc, or timeline from a document
- User wants a podcast/audio overview of a document

## How it works

The agent reads the file directly using its file tools. For structured outputs that need LLM calls (study guide, FAQ, briefing, timeline, podcast script), the agent can either:

1. **Do it in-line** — reads the document, generates the output using its own LLM, and presents it to the user
2. **Use the included Python scripts** for specific features if the user has them set up

## Scripts (optional)

The `scripts/` directory contains standalone Python tools:

| Script | Purpose |
|--------|---------|
| `localnote.py` | Multi-format generator: study, faq, brief, timeline, podcast, multi-source |
| `podcast.py` | Generate 2-host WAV podcast from any document |

**Setup:**
```bash
pip install pdfplumber
set DEEPSEEK_KEY=sk-your-key
```

## Features

### Document Q&A
Drop any `.pdf`, `.html`, `.txt` in the workspace. The agent reads and discusses it naturally with source-grounded answers.

### Podcast Generator
```bash
python scripts/podcast.py document.pdf
```
Generates a 2-host conversation (David + Zira) using Windows SAPI TTS → `podcast_output.wav`

### Study Guide / FAQ / Briefing / Timeline / Multi-Source
```bash
python scripts/localnote.py study doc.pdf
python scripts/localnote.py faq doc.html
python scripts/localnote.py brief doc.pdf
python scripts/localnote.py timeline doc.txt
python scripts/localnote.py multi a.pdf b.html
```

## Requirements
- Python 3.12+ (for scripts)
- `pip install pdfplumber` (for PDF support)
- `DEEPSEEK_KEY` environment variable (for DeepSeek API)
- Windows (for SAPI TTS in podcast)
