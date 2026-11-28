"""
graph_analysis.py
-----------------
Stage 6-7 of the pipeline: "Construct Propagation Graph" → "Trace Patient Zero"

Discrete Mathematics concept: GRAPH THEORY

This module builds a directed graph (digraph) from the file-sharing
network data and performs graph analysis to identify the original
source of a shared file — the "Patient Zero."

Key concepts used:
    - Directed Graph: G = (V, E) where V = users, E = sharing events
    - In-degree: number of incoming edges (received the file from others)
    - Out-degree: number of outgoing edges (shared the file with others)
    - Source node: a node with in-degree 0 and out-degree > 0
      (originated the file, never received it from anyone else)

Graph traversal walks the propagation network backward from every
recipient to locate its original source — the "Patient Zero."
"""

import pandas as pd
import networkx as nx


def load_network_data(file_path):
    """
    Reads the sharing network CSV file.
    """
    data = pd.read_csv(file_path)
    return data


def create_graph(data):
    """
    Creates a directed graph from the sharing data.

    Each row in the data represents an edge:
        sender → receiver  (a directed sharing event)
    """
    graph = nx.DiGraph()

    for _, row in data.iterrows():
        sender = row["sender"]
        receiver = row["receiver"]

        graph.add_edge(sender, receiver)

    return graph


def calculate_degrees(graph):
    """
    Calculates the in-degree and out-degree of every user.

    In graph theory:
        - in_degree(v)  = |{u : (u, v) ∈ E}|  (edges coming IN)
        - out_degree(v) = |{u : (v, u) ∈ E}|  (edges going OUT)
    """
    degree_data = {}

    for node in graph.nodes():
        degree_data[node] = {
            "in_degree": graph.in_degree(node),
            "out_degree": graph.out_degree(node)
        }

    return degree_data


def find_source(graph):
    """
    Finds possible source users (Patient Zero candidates).

    A possible source has:
    - no incoming connections (in_degree == 0)
    - at least one outgoing connection (out_degree > 0)

    In graph theory terms, these are source nodes of the DAG — nodes
    with no predecessors that initiated the propagation.
    """
    possible_sources = []

    for node in graph.nodes():

        if (
            graph.in_degree(node) == 0
            and graph.out_degree(node) > 0
        ):
            possible_sources.append(node)

    return possible_sources


def get_propagation_paths(graph, source):
    """
    Trace all propagation paths from a source node using BFS.

    Returns a dict mapping each reachable node to its shortest path
    from the source.
    """
    paths = {}
    for target in graph.nodes():
        if target != source:
            try:
                path = nx.shortest_path(graph, source, target)
                paths[target] = path
            except nx.NetworkXNoPath:
                pass
    return paths


def analyze_network(file_path, file_hash=None):
    """
    Performs the complete graph analysis.

    Returns:
        graph: The NetworkX DiGraph object
        result: A dictionary with analysis results
    """

    data = pd.read_csv(file_path, dtype=str, keep_default_na=False)
    if file_hash is not None:
        data = data[data["file_id"].str.lower() == file_hash.lower()] if file_hash else data.iloc[:0]

    graph = create_graph(data)

    degrees = calculate_degrees(graph)

    sources = find_source(graph)

    # Get propagation paths from the primary source
    propagation_paths = {}
    for source in sources:
        for target, path in get_propagation_paths(graph, source).items():
            if target not in propagation_paths or len(path) < len(propagation_paths[target]):
                propagation_paths[target] = path

    result = {
        "number_of_users": graph.number_of_nodes(),
        "number_of_connections": graph.number_of_edges(),
        "degree_data": degrees,
        "possible_sources": sources,
        "propagation_paths": propagation_paths,
    }

    return graph, result


if __name__ == "__main__":

    file_path = "data/sharing_network.csv"

    graph, result = analyze_network(file_path)

    print("\n===== NETWORK ANALYSIS =====")

    print(
        "Number of users:",
        result["number_of_users"]
    )

    print(
        "Number of connections:",
        result["number_of_connections"]
    )

    print("\nDegree Information:")

    for user, degree in result["degree_data"].items():

        print(
            user,
            "-> In-degree:",
            degree["in_degree"],
            "Out-degree:",
            degree["out_degree"]
        )

    print(
        "\nPossible Patient Zero:",
        result["possible_sources"]
    )

    if result["propagation_paths"]:
        print("\nPropagation Paths:")
        for target, path in result["propagation_paths"].items():
            print(f"  → {target}: {' → '.join(path)}")