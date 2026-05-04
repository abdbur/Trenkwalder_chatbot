# Trenkwalder Chatbot

RAG + tool-calling chatbot. Answers from internal docs (PDF / MD / TXT)
and fetches dynamic per-user data (vacation balance, manager) from a
mock HR service. GPT-4o for chat + tool calling, OpenAI
`text-embedding-3-small` + Chroma for retrieval.

## Run

```bash
make install                       # one-time: venv + deps
cp .env.example .env               # paste your OPENAI_API_KEY
make index                         # embed data/docs/ into .chroma/
make chat                          # open the REPL
```

REPL: `/whoami`, `/vacation`, `:reset`, `:q`.

## Demo script

Four questions exercising every routing path:

```text
What's our parental leave policy?
How many vacation days do I have left?
What's our parental leave policy and how many vacation days do I have?
What's the weather today?
```

Expected: policy-only call → personal-only call → both tools in
parallel → no tool call (polite decline).

## Verify

```bash
make eval                          # 14 end-to-end cases; ≥80% threshold
```
tool-calling chat over indexed docs and mock HR
## Layout

```
src/
  config.py        Settings dataclass — single source of truth
  prompts.py       SYSTEM_PROMPT (LLM-facing rules)
  tool_schemas.py  TOOLS (LLM-facing contract)
  messages.py      user-facing copy
  services.py      mock HR adapter (real HRIS later, same signature)
  loaders.py       per-format document loaders + Document
  retrieval.py     chunker + Chroma + search
  tools.py         dispatch + tag-wrapping formatters
  router.py        tool-calling loop
  cli.py           REPL
data/
  docs/            source corpus (handbook.md, faq.txt, *.pdf, …)
  mock/            employees.json
evals/
  cases.yaml       end-to-end test cases
  run.py           runner
```

Dependency rule: `cli → router → tools → (retrieval | services) → loaders`.
