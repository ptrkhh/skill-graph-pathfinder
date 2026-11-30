"""A CLI whose factual answers are rendered directly from graph query results."""

import argparse
import json
import sys
from pathlib import Path

from .progress import progress


def render(result: dict) -> str:
    if "learner" in result:
        who = result["learner"]
        rest = {k: v for k, v in result.items() if k != "learner"}
        known = ", ".join(result["current_skill_ids"]) or "none"
        return (
            f"Learner: {who['name']} ({who['id']}) — {who['description']}\n"
            f"Note: {who['note']}\nKnown skills: {known}\n\n" + render(rest)
        )
    if "parsed_request" in result:
        return (
            "Parsed request: "
            + json.dumps(result["parsed_request"], ensure_ascii=False)
            + "\n\n"
            + render(result["result"])
        )
    if "message" in result:
        return result["message"]
    if "directions" in result:
        return "\n\n".join(render(item) for item in result["directions"])
    if "nodes" in result:
        return f"Graph ready: {result['nodes']} entities, {result['relationships']} relationships."
    if "source_economy" in result:
        lines = [
            f"Transfer from {result['source_economy']} to {result['target_economy']}",
            result["note"],
        ]
        for skill in result["skills"]:
            lines.append(
                f"- {skill['id']} {skill['name']} ({skill['transferability']} transferability)"
            )
            lines.extend(
                f"  Evidence: {e['type']} {e['id']} {e['name']}"
                for e in skill["evidence"]
            )
        return "\n".join(lines)
    title = {"gaps": "Skill gaps", "role_skills": "Skill requirements"}.get(
        result.get("query"), "Learning path"
    )
    lines = [f"{title} for {result['role']['name']}"]
    if result["status"] == "no_requirements_recorded":
        return (
            lines[0]
            + "\nNo requirements recorded; insufficient data to assess readiness."
        )
    if result["status"] == "complete":
        return lines[0] + "\nNo missing skills among the recorded requirements."
    if result.get("definition"):
        lines.append(result["definition"])
    for step in result["steps"]:
        lines.append(
            f"{step['rank']}. {step['id']} {step['name']} [{step['requirement']}]"
        )
        lines.append("   " + step["priority_reason"])
        if step["prerequisite_ids"]:
            lines.append("   Prerequisites: " + ", ".join(step["prerequisite_ids"]))
        for course in step["courses"]:
            lines.append(
                f"   Course: {course['id']} {course['name']} — {course['provider']}, {course['duration_hours']} h"
            )
        if not step["courses"]:
            lines.append("   No course in the supplied dataset.")
    return "\n".join(lines)


def _parser():
    parser = argparse.ArgumentParser(
        description="SkillsFuture graph: explainable paths, gaps, and natural-language queries"
    )
    parser.add_argument("--json", action="store_true", help="Print structured results")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest", help="Validate and import the JSON snapshot").add_argument(
        "dataset", nargs="?", default="skillsfuture_dataset.json"
    )
    for name in ("path", "gaps"):
        p = sub.add_parser(name)
        selection = p.add_mutually_exclusive_group(required=True)
        selection.add_argument("--profile", help="Supplied learner ID, e.g. LP-02")
        selection.add_argument("--role", help="Target role ID, e.g. ROL-02")
        p.add_argument(
            "--skills",
            nargs="*",
            help="Acquired skill IDs; pass an empty list for no acquired skills",
        )
    p = sub.add_parser("transfer")
    p.add_argument("--source", required=True, choices=["Digital", "Care", "Green"])
    p.add_argument("--target", required=True, choices=["Digital", "Care", "Green"])
    p.add_argument("--both", action="store_true", help="Evaluate both directions")
    sub.add_parser(
        "ask", help="Parse a plain-English question with Gemini"
    ).add_argument("question")
    return parser


def _transfer(graph, source, target, both):
    results = [graph.transferability(source, target)]
    if both:
        results.append(graph.transferability(target, source))
    return {"directions": results}


def _ask(graph, question):
    catalog = graph.catalog()
    with progress("Loading Gemini SDK"):
        from .llm import parse_question

    from .queries import learning_plan

    intent = parse_question(question, catalog)
    if intent.action in {"clarify", "unsupported"}:
        result = {"status": intent.action, "message": intent.message}
    elif intent.action == "transferability":
        result = _transfer(
            graph, intent.source_economy, intent.target_economy, intent.bidirectional
        )
    else:
        result = learning_plan(
            graph.learning_context(intent.role_id), intent.current_skill_ids or []
        )
        result["query"] = intent.action
    return {"parsed_request": intent.model_dump(exclude_none=True), "result": result}


def main(argv=None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command in {"path", "gaps"}:
        if args.role and args.skills is None:
            parser.error(
                "--role requires --skills; use --skills with no IDs for an empty skill list"
            )
        if args.profile and args.skills is not None:
            parser.error("Use either --profile or --role with --skills")
    with progress("Loading Neo4j driver"):
        from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired

    with progress("Loading graph tools"):
        from .database import GraphStore, connect
        from .ingest import ingest
        from .queries import learning_plan

    try:
        with connect() as driver:
            graph = GraphStore(driver)
            if args.command == "ingest":
                result = ingest(driver, json.loads(Path(args.dataset).read_text()))
            elif args.command in {"path", "gaps"}:
                role, current = args.role, args.skills
                if args.profile:
                    data = json.loads(Path("skillsfuture_dataset.json").read_text())
                    learner = next(
                        (
                            p
                            for p in data["sample_learner_profiles"]
                            if p["id"] == args.profile
                        ),
                        None,
                    )
                    if learner is None:
                        raise ValueError(f"Unknown learner profile: {args.profile}")
                    role, current = learner["target_role"], learner["current_skills"]
                result = learning_plan(graph.learning_context(role), current)
                result["query"] = args.command
                if args.profile:
                    result["learner"] = {
                        k: learner[k] for k in ("id", "name", "description", "note")
                    }
            elif args.command == "transfer":
                result = _transfer(graph, args.source, args.target, args.both)
            else:
                result = _ask(graph, args.question)
        print(
            json.dumps(result, indent=2, ensure_ascii=False)
            if args.json
            else render(result)
        )
        return 0
    except (ServiceUnavailable, SessionExpired):
        print(
            "Error: Neo4j is unavailable; check Docker health and NEO4J_URI.",
            file=sys.stderr,
        )
    except Neo4jError as error:
        print(
            f"Error: Neo4j request failed ({error.code}); check credentials and database setup.",
            file=sys.stderr,
        )
    except (ValueError, OSError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
