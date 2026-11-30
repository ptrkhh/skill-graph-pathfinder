"""Validate the provided snapshot and import it without deleting graph data."""

from graphlib import TopologicalSorter

from .models import Dataset
from .progress import progress

LABELS = {
    "sectors": "Sector",
    "skill_tracks": "SkillTrack",
    "skills": "Skill",
    "job_roles": "JobRole",
    "courses": "Course",
}
EDGE_TYPES = {
    "sector_has_track": ("HAS_TRACK", "sectors", "skill_tracks"),
    "skill_required_by_role": ("REQUIRED_BY", "skills", "job_roles"),
    "skill_prerequisite_of": ("PREREQUISITE_OF", "skills", "skills"),
}


def validate_dataset(data: dict) -> None:
    Dataset.model_validate(data)
    indexes = {kind: {n["id"]: n for n in data[kind]} for kind in LABELS}
    ids = [n["id"] for kind in LABELS for n in data[kind]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate entity IDs")

    def reference(value, kind):
        if value not in indexes[kind]:
            raise ValueError(f"Unknown {kind} reference: {value}")

    for kind, field, target_kind, many in [
        ("skill_tracks", "sector_id", "sectors", False),
        ("job_roles", "sector_id", "sectors", False),
        ("skills", "track_ids", "skill_tracks", True),
        ("courses", "skill_ids", "skills", True),
        ("sample_learner_profiles", "current_skills", "skills", True),
        ("sample_learner_profiles", "target_role", "job_roles", False),
    ]:
        for node in data.get(kind, []):
            values = node[field] if many else [node[field]]
            for value in values:
                reference(value, target_kind)

    for kind, (_, source_kind, target_kind) in EDGE_TYPES.items():
        pairs = [(e["source"], e["target"]) for e in data["edges"][kind]]
        if len(pairs) != len(set(pairs)):
            raise ValueError(f"Duplicate relationships in {kind}")
        for source, target in pairs:
            reference(source, source_kind)
            reference(target, target_kind)

    embedded = {(t["sector_id"], t["id"]) for t in data["skill_tracks"]}
    explicit = {(e["source"], e["target"]) for e in data["edges"]["sector_has_track"]}
    if embedded != explicit:
        raise ValueError("Sector-track relationships disagree with track sector_id")
    for role in data["job_roles"]:
        if role["economy"] != indexes["sectors"][role["sector_id"]]["economy"]:
            raise ValueError(f"Role economy disagrees with its sector: {role['id']}")
    prerequisites = {s: set() for s in indexes["skills"]}
    for edge in data["edges"]["skill_prerequisite_of"]:
        prerequisites[edge["target"]].add(edge["source"])
    TopologicalSorter(prerequisites).prepare()


def ingest(driver, data: dict) -> dict[str, int]:
    validate_dataset(data)
    with progress("Preparing Neo4j schema"):
        driver.execute_query(
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
            database_="neo4j",
        )
    edges = {
        rel: [
            {
                "source": e["source"],
                "target": e["target"],
                "properties": {"note": e["note"]} if e.get("note") else {},
            }
            for e in data["edges"][kind]
        ]
        for kind, (rel, _, _) in EDGE_TYPES.items()
    }
    edges["CONTAINS"] = [
        {"source": t, "target": s["id"], "properties": {}}
        for s in data["skills"]
        for t in s["track_ids"]
    ]
    edges["TEACHES"] = [
        {"source": c["id"], "target": s, "properties": {}}
        for c in data["courses"]
        for s in c["skill_ids"]
    ]
    edges["IN_SECTOR"] = [
        {"source": r["id"], "target": r["sector_id"], "properties": {}}
        for r in data["job_roles"]
    ]

    def write(tx):
        # shortcut: snapshot upserts retain removed edges; add reconciliation only for changing datasets.
        for kind, label in LABELS.items():
            rows = [
                {k: v for k, v in n.items() if not isinstance(v, (dict, list))}
                for n in data[kind]
            ]
            tx.run(
                f"UNWIND $rows AS row MERGE (n:Entity:{label} {{id: row.id}}) SET n += row",
                rows=rows,
            ).consume()
        for rel, rows in edges.items():
            tx.run(
                f"""UNWIND $rows AS row
                MATCH (a:Entity {{id: row.source}}), (b:Entity {{id: row.target}})
                MERGE (a)-[r:{rel}]->(b) SET r += row.properties""",
                rows=rows,
            ).consume()
        nodes = tx.run("MATCH (n:Entity) RETURN count(n) AS n").single()["n"]
        relationships = tx.run(
            "MATCH (:Entity)-[r]->(:Entity) RETURN count(r) AS n"
        ).single()["n"]
        return {"nodes": nodes, "relationships": relationships}

    with progress("Writing dataset to Neo4j"):
        with driver.session(database="neo4j") as session:
            return session.execute_write(write)
