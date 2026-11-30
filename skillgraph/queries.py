"""Deterministic recommendations over facts retrieved from Neo4j."""

from graphlib import TopologicalSorter
from heapq import heappop, heappush
from typing import get_args

from .models import Difficulty


def learning_plan(context: dict, current: list[str]) -> dict:
    skills = context["skills"]
    known, required = set(current), set(context["required"])
    unknown = known - skills.keys()
    if unknown:
        raise ValueError(f"Unknown skill IDs: {', '.join(sorted(unknown))}")
    prerequisites = {id: set() for id in skills}
    for before, after in context["prerequisites"]:
        prerequisites[after].add(before)

    needed = required - known
    pending = list(needed)
    while pending:
        for parent in prerequisites[pending.pop()] - known - needed:
            needed.add(parent)
            pending.append(parent)

    sorter = TopologicalSorter({id: prerequisites[id] & needed for id in needed})
    sorter.prepare()
    ready, steps = [], []
    while sorter.is_active():
        for id in sorter.get_ready():
            skill = skills[id]
            difficulty_rank = get_args(Difficulty).index(skill.difficulty)
            heappush(ready, (not skill.sdfe_priority, difficulty_rank, id))
        _, _, id = heappop(ready)
        skill = skills[id]
        steps.append(
            {
                "rank": len(steps) + 1,
                "id": id,
                "name": skill.name,
                "requirement": "role" if id in required else "prerequisite",
                "difficulty": skill.difficulty,
                "sdfe_priority": skill.sdfe_priority,
                "prerequisite_ids": sorted(prerequisites[id]),
                "priority_reason": "Ready after earlier steps; "
                + (
                    f"SDFE priority, {skill.difficulty} difficulty, then ID."
                    if skill.sdfe_priority
                    else f"non-SDFE priority, {skill.difficulty} difficulty, then ID."
                ),
                "courses": [
                    c.model_dump()
                    for c in sorted(
                        context["courses"].get(id, []),
                        key=lambda c: (c.duration_hours, c.id),
                    )
                ],
            }
        )
        sorter.done(id)
    return {
        "role": context["role"].model_dump(),
        "current_skill_ids": sorted(known),
        "status": "no_requirements_recorded"
        if not required
        else "gaps"
        if steps
        else "complete",
        "definition": "Necessary missing skills, respecting all prerequisites; not a minimum study-time estimate.",
        "steps": steps,
    }
