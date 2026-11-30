# Problem: a mini skill & competency graph with a natural-language front end

Imagine an AI-powered personalised learning platform for adult learners. A core component is a **Unified Skill & Competency Graph**: a knowledge graph mapping relationships between skills, job roles, industry sectors, and learning pathways. It powers recommendations, learner profiling, and adaptive learning-path generation.

**Goal:** ingest SkillsFuture Skills Framework data into a graph, expose an intelligent query interface, and layer natural-language querying on top via an LLM.

Timebox: about a week.

## Data

`skillsfuture_dataset.json`: 8 sectors, 12 skill tracks, 52 skills, 18 job roles, 30 courses, 116 edges, 3 sample learner profiles, and 5 sample natural-language queries. Derived from publicly available SkillsFuture Skills Framework data, the SDFE 2025 report, and the MySkillsFuture Course Directory. It may be extended, but is sufficient as-is.

## Part A: Data modelling & ingestion

1. Design a graph schema covering Industry Sectors, Skill Tracks / Clusters, individual Skills, Job Roles, and Courses / Learning Resources.
2. Load the JSON into a graph database or in-memory graph (Neo4j preferred; NetworkX or any graph DB is fine).
3. At least these relationships: Sector `HAS` Skill Track, Skill Track `CONTAINS` Skill, Skill `REQUIRED_BY` Job Role, Skill `PREREQUISITE_OF` Skill, Course `TEACHES` Skill.

## Part B: Query interface

A CLI, notebook, or REST API supporting:

1. **Learning Path:** given current skills and a target role, a recommended sequence of skills to acquire, respecting prerequisites.
2. **Gap Analysis:** given a learner profile and a target role, skill gaps ranked by priority, with relevant courses for each gap.

## Part C: LLM integration

Natural-language queries for three templates:

1. "What skills do I need to become a [target role]?"
2. "I know [skill list]. What's the fastest path to [target role]?"
3. "Which [economy] skills are most transferable to [other economy]?"

Any LLM. The interesting parts: prompt design, integration architecture, and bridging natural language to structured graph queries. A clean pattern is LLM for intent parsing, structured query against the graph, then LLM to format the response.

## Part D: Visualisation (optional)

A simple web view of the graph: force-directed graph, click-to-expand explorer, or a skill demand/transferability dashboard.

## Outputs

- Clean, modular source code.
- README: setup, architecture overview, design decisions; runnable within 15 minutes.
- Ingestion scripts, a working query interface with examples for both query types, and all 3 NL templates with example inputs/outputs.
- A short design write-up: schema choices, trade-offs, and how it would scale to the full SkillsFuture framework (38 sectors, 119+ job roles, 80+ skills).

## Focus areas

| Area | Weight |
|---|---|
| Graph data modelling | 20% |
| Code quality | 15% |
| Query logic & algorithms | 20% |
| Interface design | 15% |
| LLM integration | 20% |
| Visualisation (bonus) | 10% |

Python preferred. Quality over quantity: A + B + C done well beats a shallow attempt at everything. Document assumptions.
