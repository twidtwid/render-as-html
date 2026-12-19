# Topology — inline service graph

Load before implementing or changing the topology primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/05-topology.html`.

- **Pick when:** connections are the point and the node count is ≤30 (≤10 sits comfortably inline; 10–30 still works when hand-positioned).
- **Required:** hand-positioned coordinates (force-directed wiggle earns its place at 30+ nodes); mono uppercase node labels; paper-card node fill with a cluster-colored dot (never fill the node with the category color, because that does not scale as clusters grow); edges meet rect boundaries via center-offset clipping; a right-rail inspector matching the editorial-shape entity pattern.
- **Interaction:** Nodes respond to Enter and Space as well as taps. Click a node to focus its neighborhood (dim others, light direct edges, update the inspector); search ochre-highlights matches independently of focus; `× clear focus` resets.
- **Avoid:** force-directed simulations on small graphs; edges drawn center-to-center poking through node rects; SVG with no surrounding tile chrome.
