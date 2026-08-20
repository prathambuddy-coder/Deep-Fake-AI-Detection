"""
visualization.py
----------------
Stage 7 of the pipeline: "Construct Propagation Graph" (visual output)

Draws the file-sharing network as a directed graph, highlighting
Patient Zero in a distinct color.
"""

import os
import networkx as nx
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for saving to file
import matplotlib.pyplot as plt

from modules.graph.graph_analysis import analyze_network


def draw_graph(graph, patient_zero=None, save_path=None):
    """
    Draws the file-sharing network.

    Parameters:
        graph: NetworkX DiGraph
        patient_zero: The identified source node (highlighted in red)
        save_path: If provided, saves the figure to this path instead
                   of displaying it.
    """

    plt.figure(figsize=(12, 8))
    plt.style.use("dark_background")

    # Position the nodes
    position = nx.spring_layout(graph, seed=42, k=2)

    # Draw normal users
    normal_nodes = [
        node for node in graph.nodes()
        if node != patient_zero
    ]

    nx.draw_networkx_nodes(
        graph,
        position,
        nodelist=normal_nodes,
        node_size=2000,
        node_color="#00d4aa",
        edgecolors="#ffffff",
        linewidths=2,
    )

    # Draw Patient Zero separately (highlighted)
    if patient_zero is not None and patient_zero in graph.nodes():

        nx.draw_networkx_nodes(
            graph,
            position,
            nodelist=[patient_zero],
            node_size=2800,
            node_color="#ff4444",
            edgecolors="#ffffff",
            linewidths=3,
        )

    # Draw user names
    nx.draw_networkx_labels(
        graph,
        position,
        font_size=10,
        font_color="white",
        font_weight="bold",
    )

    # Draw arrows
    nx.draw_networkx_edges(
        graph,
        position,
        arrows=True,
        arrowsize=25,
        edge_color="#888888",
        width=2,
        connectionstyle="arc3,rad=0.1",
    )

    title = "File Sharing Network — Propagation Graph"
    if patient_zero:
        title += f"\nPatient Zero: {patient_zero}"
    plt.title(title, fontsize=14, color="white", pad=20)

    plt.axis("off")
    plt.tight_layout()

    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        plt.savefig(save_path, dpi=150, bbox_inches="tight",
                    facecolor="#1a1a2e", edgecolor="none")
        print(f"Graph saved to: {save_path}")
    else:
        plt.show()

    plt.close()


if __name__ == "__main__":

    file_path = "data/sharing_network.csv"

    graph, result = analyze_network(file_path)

    sources = result["possible_sources"]

    if len(sources) > 0:

        patient_zero = sources[0]

    else:

        patient_zero = None

    print("Possible Patient Zero:", patient_zero)

    draw_graph(
        graph,
        patient_zero,
        save_path="outputs/sharing_network_graph.png"
    )