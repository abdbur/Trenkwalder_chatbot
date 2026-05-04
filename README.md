# Trenkwalder Chatbot

RAG + tool-calling chatbot. Answers from internal docs (PDF / TXT / MD)
and fetches dynamic data (vacation balance, manager) from a mock HR
service.

## Run

```bash
make install
cp .env.example .env       # paste your OPENAI_API_KEY
make chat
```

## Layout

```
src/
  config.py      .env-loaded settings, single source of truth
  services.py    in-process mock HR (real HRIS later — same signature)
  cli.py         REPL
data/
  docs/          source corpus (handbook.md, faq.txt, *.pdf, ...)
  mock/          employees.json fixture
```
