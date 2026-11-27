"""Find compatible local tools that can produce requested scientific artifact types."""
from heapq import heappop, heappush


def find_routes(registry, inputs, targets, *, max_steps=4, limit=4, requirements=None):
    """Rank routes by the registry's declared cost, quality and reproducibility policy."""
    if not 1 <= max_steps <= 8 or not 1 <= limit <= 20:
        raise ValueError("max_steps must be 1–8 and limit must be 1–20")
    have, wanted = frozenset(inputs), frozenset(targets)
    if not wanted:
        raise ValueError("At least one target type is required")
    tools = {item["id"]: item for item in registry.discover(requirements) if item["eligible"]}
    needed = set(wanted - have)
    while True:
        expanded = needed | {kind for tool in tools.values() if needed.intersection(tool["output_types"])
                             for kind in tool.get("required_input_types", tool["input_types"]) if kind not in have}
        if expanded == needed:
            break
        needed = expanded
    tools = {key: tool for key, tool in tools.items() if needed.intersection(tool["output_types"])}
    queue = [(0, 0, (), have)]
    results = []
    visited = {}
    examined = 0
    while queue and len(results) < limit and examined < 10000:
        cost, length, route, available = heappop(queue)
        examined += 1
        key = (length, available)
        if visited.get(key, 0) >= limit:
            continue
        visited[key] = visited.get(key, 0) + 1
        if wanted <= available:
            results.append({"capabilities": list(route), "policy_cost": round(cost, 6),
                            "available_types": sorted(available),
                            "steps": [{"capability": name,
                                       "required_types": tools[name].get("required_input_types", tools[name]["input_types"]),
                                       "output_types": tools[name]["output_types"],
                                       "method_candidates": tools[name]["methods"]}
                                      for name in route]})
            continue
        if length >= max_steps:
            continue
        for key, tool in tools.items():
            produced = set(tool["output_types"]) - available
            requires = set(tool.get("required_input_types", tool["input_types"]))
            if produced and requires <= available:
                heappush(queue, (cost + 1.001 - tool["declared_policy_score"],
                                 length + 1, (*route, key), available | produced))
    return {"input_types": sorted(have), "target_types": sorted(wanted), "routes": results,
            "search_truncated": bool(queue) and examined >= 10000}
