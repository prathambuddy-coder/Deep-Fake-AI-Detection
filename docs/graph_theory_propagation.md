# Part 3 — Graph Theory (Propagation Module)

## 1. Why Graph Theory Applies Here

Once a file is identified as tampered/deepfake, the next critical
question is: **who started it?** The file-sharing network forms a
natural **directed graph** where users are nodes and sharing events
are edges. Graph theory provides the tools to trace the propagation
chain back to its origin — the **Patient Zero**.

## 2. Graph Definitions

### Directed Graph (Digraph)
```
G = (V, E)
```
- **V** (Vertices): The set of users in the sharing network
- **E** (Edges): The set of directed sharing events
- Each edge (u, v) ∈ E means "user u shared the file with user v"

### Example from Our Data
```
V = {User_A, User_B, User_C, User_D, User_E, User_F}

E = {(User_A, User_B), (User_A, User_C), (User_B, User_D),
     (User_C, User_E), (User_D, User_F)}
```

Visual representation:
```
         User_A
        /      \
    User_B    User_C
      |          |
    User_D    User_E
      |
    User_F
```

## 3. Key Graph Concepts Used

### Degree (In-degree and Out-degree)
For a directed graph:
- **In-degree** of node v: `deg⁻(v) = |{u : (u, v) ∈ E}|`
  Number of edges coming INTO the node (received file from others)
- **Out-degree** of node v: `deg⁺(v) = |{u : (v, u) ∈ E}|`
  Number of edges going OUT of the node (shared file with others)

| User   | In-degree | Out-degree | Interpretation             |
|--------|-----------|------------|----------------------------|
| User_A | 0         | 2          | Source — never received     |
| User_B | 1         | 1          | Relay — received & shared   |
| User_C | 1         | 1          | Relay — received & shared   |
| User_D | 1         | 1          | Relay — received & shared   |
| User_E | 1         | 0          | Leaf — received, didn't share |
| User_F | 1         | 0          | Leaf — received, didn't share |

### Source Node (Patient Zero)
A **source node** is a vertex with:
```
deg⁻(v) = 0   AND   deg⁺(v) > 0
```

In plain terms: a user who **never received** the file from anyone
else but **did share** it with others. This user originated the file.

### Shortest Path (BFS Traversal)
To trace how the file propagated, we use **Breadth-First Search (BFS)**
from the Patient Zero node. This gives us the shortest propagation
path from the source to every other user.

## 4. Patient Zero Identification Algorithm

```
function find_source(G):
    sources = []
    for each node v in G.V:
        if deg⁻(v) == 0 AND deg⁺(v) > 0:
            sources.append(v)
    return sources
```

This is a linear-time algorithm: O(|V|) — it simply checks each
node's in-degree and out-degree.

## 5. Propagation Path Tracing

Once Patient Zero is identified, we trace all propagation paths
using BFS:

```
function get_propagation_paths(G, source):
    paths = {}
    for each target in G.V - {source}:
        if path exists from source to target:
            paths[target] = shortest_path(G, source, target)
    return paths
```

For our example data:
```
Patient Zero: User_A

Propagation Paths:
  → User_B: User_A → User_B
  → User_C: User_A → User_C
  → User_D: User_A → User_B → User_D
  → User_E: User_A → User_C → User_E
  → User_F: User_A → User_B → User_D → User_F
```

## 6. Mapping to Code

| Math Concept          | Code                                          |
|-----------------------|-----------------------------------------------|
| Graph G = (V, E)      | `nx.DiGraph()` + `graph.add_edge(u, v)`       |
| In-degree deg⁻(v)     | `graph.in_degree(node)`                       |
| Out-degree deg⁺(v)    | `graph.out_degree(node)`                      |
| Source node            | `find_source(graph)` → list of Patient Zeros  |
| BFS shortest path     | `nx.shortest_path(graph, source, target)`     |
| Adjacency list        | Built internally by NetworkX                  |

## 7. Data Format

The sharing network is stored as a CSV file (`sharing_network.csv`):

```csv
sender,receiver,file_id,timestamp
User_A,User_B,001,10:00
User_A,User_C,001,10:05
User_B,User_D,001,10:10
User_C,User_E,001,10:15
User_D,User_F,001,10:20
```

Each row represents a directed edge: sender → receiver.

## 8. Test Coverage

`test_graph.py` verifies:
- **Graph creation**: Correct number of nodes (6) and edges (5)
- **Degree calculation**: User_A has in_degree=0, out_degree=2
- **Patient Zero**: User_A is correctly identified as the source
- **Propagation paths**: Paths from User_A reach all other nodes

## 9. Visualization

The `visualization.py` module renders the directed graph using
matplotlib with:
- Normal users shown in teal
- Patient Zero highlighted in red
- Directed arrows showing propagation direction
- Dark theme for visual clarity
