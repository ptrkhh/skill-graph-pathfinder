"""Neo4j connection and fixed, parameterised queries."""

import os

from dotenv import load_dotenv
from neo4j import GraphDatabase, Query

from .models import CourseRecord, Role, SkillRecord
from .progress import progress


def connect():
    load_dotenv()
    password = os.environ.get("NEO4J_PASSWORD")
    if not password:
        raise ValueError("Set NEO4J_PASSWORD in .env or the environment")
    return GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.environ.get("NEO4J_USER", "neo4j"), password),
        connection_timeout=10,
        max_transaction_retry_time=10,
    )


class GraphStore:
    def __init__(self, driver):
        self.driver = driver

    def _read(self, query, *, label="Reading from Neo4j", **parameters):
        with progress(label):
            records, _, _ = self.driver.execute_query(
                Query(query, timeout=15),
                parameters_=parameters,
                database_="neo4j",
                routing_="r",
            )
        return [r.data() for r in records]

    def catalog(self) -> dict:
        result = {"skills": [], "roles": []}
        for row in self._read(
            """MATCH (n) WHERE n:Skill OR n:JobRole
                RETURN labels(n) AS labels, n.id AS id, n.name AS name ORDER BY n.id""",
            label="Loading skill and role names from Neo4j",
        ):
            kind = "skills" if "Skill" in row["labels"] else "roles"
            result[kind].append({"id": row["id"], "name": row["name"]})
        if not result["skills"] or not result["roles"]:
            raise ValueError(
                "Graph is empty or incomplete; run python3 -m skillgraph.cli ingest first"
            )
        return result

    def learning_context(self, role_id: str) -> dict:
        rows = self._read(
            """MATCH (role:JobRole {id: $role_id})
            OPTIONAL MATCH (skill:Skill)-[:REQUIRED_BY]->(role)
            RETURN properties(role) AS role, collect(skill.id) AS required""",
            label="Loading role requirements from Neo4j",
            role_id=role_id,
        )
        if not rows:
            raise ValueError(f"Unknown role: {role_id}")
        context = rows[0]
        context["role"] = Role.model_validate(context["role"])
        context["skills"] = {
            r["skill"]["id"]: SkillRecord.model_validate(r["skill"])
            for r in self._read(
                "MATCH (s:Skill) RETURN properties(s) AS skill",
                label="Loading skills from Neo4j",
            )
        }
        context["prerequisites"] = [
            (r["source"], r["target"])
            for r in self._read(
                "MATCH (a:Skill)-[:PREREQUISITE_OF]->(b:Skill) RETURN a.id AS source, b.id AS target",
                label="Loading prerequisites from Neo4j",
            )
        ]
        context["courses"] = {}
        for row in self._read(
            """MATCH (c:Course)-[:TEACHES]->(s:Skill)
                RETURN s.id AS skill_id, properties(c) AS course""",
            label="Loading courses from Neo4j",
        ):
            context["courses"].setdefault(row["skill_id"], []).append(
                CourseRecord.model_validate(row["course"])
            )
        return context

    def transferability(self, source: str, target: str) -> dict:
        if source == target:
            raise ValueError("Choose two different economies")
        rows = self._read(
            """
            MATCH (s:Skill {economy: $source})<-[:CONTAINS]-(t:SkillTrack)
                  <-[:HAS_TRACK]-(:Sector {economy: $target})
            RETURN properties(s) AS skill, {type: 'track', id: t.id, name: t.name} AS evidence
            UNION ALL
            MATCH (s:Skill {economy: $source})-[:REQUIRED_BY]->(r:JobRole)
                  -[:IN_SECTOR]->(:Sector {economy: $target})
            RETURN properties(s) AS skill, {type: 'role', id: r.id, name: r.name} AS evidence
            """,
            label="Finding transferable skills in Neo4j",
            source=source,
            target=target,
        )
        found = {}
        for row in rows:
            skill = SkillRecord.model_validate(row["skill"])
            item = found.setdefault(skill.id, {**skill.model_dump(), "evidence": []})
            item["evidence"].append(row["evidence"])
        for item in found.values():
            item["evidence"].sort(key=lambda e: (e["type"], e["id"]))
        ranking = {"High": 0, "Medium": 1, "Low": 2}
        return {
            "source_economy": source,
            "target_economy": target,
            "skills": sorted(
                found.values(),
                key=lambda s: (
                    ranking[s["transferability"]],
                    not s["sdfe_priority"],
                    s["id"],
                ),
            ),
            "note": "Ranked by transferability, SDFE priority, then ID."
            if found
            else "No recorded bridge in this dataset; this does not prove transfer is impossible.",
        }
