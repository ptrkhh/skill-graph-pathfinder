# skill-graph-pathfinder

A weekend experiment: turn a curated slice of Singapore's public SkillsFuture Skills Framework into a Neo4j skill graph, then ask it career questions in plain English. Problem statement: [`PROBLEM.md`](PROBLEM.md).

## Mini Skill & Competency Graph

A Python CLI for the SkillsFuture dataset: prerequisite-aware learning paths, ranked skill gaps with courses, and three natural-language query templates. Neo4j supplies the facts; Gemini parses the question; Python produces the answer.

## Run locally

Requirements: Python 3.11+, pip, and Docker with Compose. Tested with WSL Python 3.13 and Docker Desktop. Run commands from this repository's root. The first Docker image download depends on your connection.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
test -e .env || cp .env.example .env
```

Edit `.env`: choose a local `NEO4J_PASSWORD` of at least eight characters, and set `GEMINI_API_KEY` to a [Gemini API key](https://ai.google.dev/gemini-api/docs/api-key). Keep `GEMINI_MODEL=gemini-3.5-flash-lite`, or choose another model supporting structured output. The CLI loads `.env` automatically. Only `ask` needs Gemini. `.env` is ignored by Git; never commit credentials.

```bash
docker compose up -d --wait
python3 -m skillgraph.cli ingest
# Graph ready: 120 entities, 255 relationships.

python3 -m skillgraph.cli path --profile LP-02
python3 -m skillgraph.cli gaps --profile LP-03
```
Neo4j Browser is at <http://localhost:7474>; sign in as `neo4j` using your local database password. Ports bind to localhost. `docker compose stop` stops the database and keeps its data. Reimporting this snapshot is safe; the importer never deletes existing data. Changing `.env` does not change a password already stored in the database volume.

## Query examples

The sample learner IDs are `LP-01`, `LP-02`, and `LP-03`. To supply your own acquired skills, use IDs from the dataset. Pass an empty `--skills` list explicitly if you have none.

```bash
python3 -m skillgraph.cli path --role ROL-02 --skills SKL-01 SKL-03
python3 -m skillgraph.cli gaps --role ROL-16 --skills SKL-02 SKL-03 SKL-27 SKL-29
python3 -m skillgraph.cli transfer --source Green --target Digital
python3 -m skillgraph.cli --json gaps --profile LP-02

python3 -m skillgraph.cli ask "What skills do I need to become a Data Scientist?"
python3 -m skillgraph.cli ask "I know Python and SQL. What's the fastest path to AI Engineer?"
python3 -m skillgraph.cli ask "Which Green skills are most transferable to Digital?"
```

Put `--json` before the subcommand. Natural-language output shows the parsed request so a mistaken interpretation is visible. The [recording](recording.mp4) shows both query types and all three natural-language templates, including their inputs and outputs.

Startup, Neo4j queries/imports, and Gemini calls print progress and elapsed times to stderr. Each step reports completion or failure, while stdout contains only the answer or JSON. Gemini is loaded only for `ask`.

## How it works

- [ingest.py](skillgraph/ingest.py): validates types, references, sector consistency, and cycles before an atomic data import.
- [database.py](skillgraph/database.py): fixed, parameterised Cypher for requirements, prerequisites, courses, and transfer evidence.
- [queries.py](skillgraph/queries.py): prerequisite closure and deterministic topological ordering.
- [llm.py](skillgraph/llm.py): one structured-output call, followed by local schema and entity validation. No generated Cypher or code is executed.
- [cli.py](skillgraph/cli.py): command parsing, dispatch, and factual rendering.

## Checks

```bash
python3 -m pytest -q                    # local tests; external checks skip
NEO4J_TEST=1 python3 -m pytest -q        # includes real database checks
```

Integration tests use this exercise's database and import the supplied snapshot. They check repeat imports, fixture queries, transfer evidence, and CLI behavior. Mocked tests do not count as provider verification. Python dependencies are listed in `requirements.txt`; pip resolves compatible transitive versions during installation. The source runs directly from this directory; no package installation or `pyproject.toml` is needed. The Neo4j image is pinned in `compose.yaml`.

If startup fails, inspect `docker compose ps` and `docker compose logs neo4j`; wait for healthy status before ingestion. For connection failures check `NEO4J_URI`; for Gemini errors check key access, model availability, and quota. Do not paste credentials or a full environment dump into an issue.
