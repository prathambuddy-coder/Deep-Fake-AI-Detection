"""
test_graph.py
-------------
Tests for graph_analysis.py.

Covers:
    - Graph creation from CSV
    - Degree calculation
    - Patient Zero identification
    - Propagation paths

Run with:
    pytest modules/graph/test_graph.py -v
or directly:
    python -m modules.graph.test_graph
"""

from modules.graph.graph_analysis import (
    load_network_data,
    create_graph,
    calculate_degrees,
    find_source,
    get_propagation_paths,
)


DATA_PATH = "data/sharing_network.csv"


def test_graph_creation():

    data = load_network_data(DATA_PATH)

    graph = create_graph(data)

    assert graph.number_of_nodes() == 6
    assert graph.number_of_edges() == 5

    print("Graph creation test passed!")


def test_degree_calculation():

    data = load_network_data(DATA_PATH)

    graph = create_graph(data)

    degrees = calculate_degrees(graph)

    assert degrees["User_A"]["in_degree"] == 0
    assert degrees["User_A"]["out_degree"] == 2

    print("Degree calculation test passed!")


def test_patient_zero():

    data = load_network_data(DATA_PATH)

    graph = create_graph(data)

    sources = find_source(graph)

    assert "User_A" in sources

    print("Patient Zero test passed!")


def test_propagation_paths():

    data = load_network_data(DATA_PATH)

    graph = create_graph(data)

    sources = find_source(graph)

    assert len(sources) > 0

    paths = get_propagation_paths(graph, sources[0])

    # User_A → User_B → User_D → User_F  (3 hops)
    assert "User_F" in paths
    assert paths["User_F"][0] == "User_A"

    print("Propagation paths test passed!")


if __name__ == "__main__":

    test_graph_creation()

    test_degree_calculation()

    test_patient_zero()

    test_propagation_paths()

    print("\nAll graph tests passed successfully!")