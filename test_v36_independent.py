"""Independent reference checks for the educational routing model."""
import math
import unittest
from command_model import model_graph, costs, route, mc

class IndependentRoutingTests(unittest.TestCase):
    def test_reference_bellman_ford(self):
        g = model_graph()
        for goal in g.nodes:
            for severity in (1, 3, 5):
                for closed in (set(), {g.edges[0].id}, {e.id for e in g.edges if e.v == goal}):
                    weighted = costs(g, goal, severity=severity, closed=closed)
                    adj, _ = weighted
                    for start in g.nodes:
                        dist = dict.fromkeys(g.nodes, math.inf)
                        dist[start] = 0
                        for _ in range(len(g.nodes)-1):
                            for u, items in adj.items():
                                for e, t, r, c in items:
                                    dist[e.v] = min(dist[e.v], dist[u]+c)
                        for mode in ('astar', 'dijkstra'):
                            result = route(g, weighted, start, goal, mode)
                            self.assertEqual(result['found'], math.isfinite(dist[goal]))
                            if result['found']:
                                self.assertAlmostEqual(result['cost'], dist[goal], places=8)
                                self.assertFalse(any(e.id in closed for e in result['edges']))

    def test_reproducible_monte_carlo(self):
        g = model_graph()
        params = dict(severity=3, kind='Deprem', alpha=.35, beta=.4, gamma=.55)
        a = mc(g, 'M1', 'T1', params, 100, seed=2026)
        self.assertEqual(a, mc(g, 'M1', 'T1', params, 100, seed=2026))
        self.assertTrue(all(row['match'] for row in a))

if __name__ == '__main__':
    unittest.main()
