from modo_mcp.classifier import classify_scene
from modo_mcp.models import Edge, Node, SceneGraph


def classified(graph, node_id):
    return next(item for item in classify_scene(graph) if item.node_id == node_id)


def test_hidden_curve_driving_mesh_is_skeleton_and_input():
    graph = SceneGraph(
        scene_name="test",
        scene_path=None,
        nodes=[
            Node(
                id="curve",
                name="Footprint_Guide",
                type="curve",
                viewport_visible=False,
                render_visible=False,
            ),
            Node(
                id="assembly",
                name="Building",
                type="assembly",
            ),
            Node(
                id="mesh",
                name="Building_Final",
                type="mesh",
                assembly_ids=["assembly"],
                viewport_visible=True,
                render_visible=True,
            ),
        ],
        edges=[
            Edge("curve", "mesh", "channel"),
        ],
    )
    result = classified(graph, "curve")
    assert "skeleton_geometry" in result.roles
    assert "source_geometry" in result.roles
    assert "assembly_input" in result.roles


def test_terminal_visible_mesh_is_output():
    graph = SceneGraph(
        scene_name="test",
        scene_path=None,
        nodes=[
            Node(id="source", name="Source", type="curve"),
            Node(
                id="result",
                name="Result_Final",
                type="mesh",
                viewport_visible=True,
                render_visible=True,
            ),
        ],
        edges=[Edge("source", "result", "channel")],
    )
    result = classified(graph, "result")
    assert "output_geometry" in result.roles
    assert "display_geometry" in result.roles


def test_middle_mesh_is_intermediate():
    graph = SceneGraph(
        scene_name="test",
        scene_path=None,
        nodes=[
            Node(id="a", name="A", type="curve"),
            Node(id="b", name="B", type="mesh"),
            Node(id="c", name="C", type="mesh"),
        ],
        edges=[Edge("a", "b", "channel"), Edge("b", "c", "channel")],
    )
    assert "intermediate_geometry" in classified(graph, "b").roles

