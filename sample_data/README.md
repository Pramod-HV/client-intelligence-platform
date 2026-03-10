# Sample Data

Place your past project documents here for RAG ingestion.

## Supported formats:
- `.md` - Markdown files
- `.txt` - Plain text files
- `.json` / `.jsonl` - JSON document arrays

## Ingestion commands:

```bash
# Ingest built-in samples
python backend/rag/ingest.py --sample

# Ingest from directory
python backend/rag/ingest.py --data-dir ./sample_data/projects

# Ingest from JSON
python backend/rag/ingest.py --from-json ./sample_data/projects.json
```

## JSON format:
```json
[
  {
    "title": "Project Name",
    "content": "Full project description, outcomes, lessons learned...",
    "source": "projects/project-name.md",
    "metadata": {
      "industry": "Retail",
      "budget_usd": "150000",
      "timeline_weeks": "26"
    }
  }
]
```
