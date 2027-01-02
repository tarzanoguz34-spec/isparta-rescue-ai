"""Educational single-edge closure sensitivity; not observed road damage."""
from command_model import costs, route

def critical_roads(graph, start, goal, params, closed=()):
    """Exact single-edge sensitivity for the selected optimal route.
    Edges outside that route cannot increase its optimal cost when removed.
    """
    closed = set(closed)
    baseline = route(graph, costs(graph, goal, closed=closed, **params), start, goal)
    if not baseline['found']:
        return {'baseline': baseline, 'roads': [], 'status': 'unreachable'}
    rows = []
    for edge in baseline['edges']:
        alternative = route(graph, costs(graph, goal, closed=closed | {edge.id}, **params), start, goal)
        delta = max(0., alternative['cost'] - baseline['cost']) if alternative['found'] else None
        rows.append({'edge_id': edge.id, 'geometry': edge.geometry,
                     'reachable': alternative['found'], 'cost_increase': delta,
                     'eta_change': alternative['eta'] - baseline['eta'] if alternative['found'] else None})
    rows.sort(key=lambda r: (not r['reachable'], r['cost_increase'] or 0), reverse=True)
    return {'baseline': baseline, 'roads': rows, 'status': 'ok'}
