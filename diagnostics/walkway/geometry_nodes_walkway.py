"""Build a live procedural walkway as a Blender Geometry Nodes asset.

Run from Blender's Scripting workspace (Blender 4.0+). The script creates an
editable curve named ``Walkway_Path`` and installs a Geometry Nodes modifier on
it. Re-running the script replaces the node group but preserves the path.

The assembly has two interchangeable path sources:

* Curve / Mesh mode uses every spline in the host curve, or every selected
  edge chain when the modifier is installed on a mesh.
* Point A-B mode creates one straight span between two editable empties.

All visible planks, stringers, joists,
railings, handrails, endpoint supports, and optional braces are evaluated by
Geometry Nodes; Python is only used to construct the reusable node graph.
"""

import bpy


GROUP_NAME = "GN_Shantypunk_Walkway"
MODIFIER_NAME = "Shantypunk Walkway"
OBJECT_NAME = "Walkway_Path"
COLLECTION_NAME = "Walkway"
POINT_A_NAME = "Walkway_Point_A"
POINT_B_NAME = "Walkway_Point_B"

# 1.1: fixed endpoint-support start/end detection to use per-spline
# Spline Parameter Factor instead of a global point index, so Start/End
# Supports place correctly on every path when the host has multiple
# splines or multiple edge chains, not just the first one.
#
# 1.2: fixed orientation across planks/stringers/joists/posts/supports.
# Curve to Points' native Rotation aligns local Z to the curve tangent,
# but every box was dimensioned assuming local Z was "up" - planks lay on
# their side, posts and endpoint supports pointed along the path instead
# of standing upright. Planks/stringers/joists now use an explicit
# tangent+lateral rotation (path_rotation) with matching box axes; posts
# and endpoint supports now use identity rotation (they should stay
# upright regardless of path tilt) with world-space lateral/vertical
# placement instead of a rotation-dependent local axis.
VERSION = "1.2"


def interface_socket(group, name, socket_type, default=None, minimum=None,
                     maximum=None, description=""):
    socket = group.interface.new_socket(
        name=name, in_out="INPUT", socket_type=socket_type
    )
    if default is not None:
        socket.default_value = default
    if minimum is not None:
        socket.min_value = minimum
    if maximum is not None:
        socket.max_value = maximum
    if hasattr(socket, "force_non_field"):
        socket.force_non_field = True
    socket.description = description
    return socket


def node(nodes, node_type, name, x, y):
    item = nodes.new(node_type)
    item.name = name
    item.label = name
    item.location = (x, y)
    return item


def math_node(nodes, operation, name, x, y, value=None):
    item = node(nodes, "ShaderNodeMath", name, x, y)
    item.operation = operation
    if value is not None:
        item.inputs[1].default_value = value
    return item


def vector(nodes, name, x, y):
    return node(nodes, "ShaderNodeCombineXYZ", name, x, y)


def switch_geometry(nodes, links, name, geometry, enabled, x, y):
    item = node(nodes, "GeometryNodeSwitch", name, x, y)
    item.input_type = "GEOMETRY"
    links.new(enabled, item.inputs["Switch"])
    links.new(geometry, item.inputs["True"])
    return item.outputs["Output"]


def join_geometry(nodes, links, name, sockets, x, y):
    item = node(nodes, "GeometryNodeJoinGeometry", name, x, y)
    for socket in sockets:
        links.new(socket, item.inputs["Geometry"])
    return item.outputs["Geometry"]


def set_material(nodes, links, name, geometry, material, x, y):
    item = node(nodes, "GeometryNodeSetMaterial", name, x, y)
    item.inputs["Material"].default_value = material
    links.new(geometry, item.inputs["Geometry"])
    return item.outputs["Geometry"]


def ensure_material(name, color, metallic=0.0, roughness=0.6):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = (*color, 1.0)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
    return material


def curve_points(nodes, links, geometry, spacing, name, x, y, mode="LENGTH"):
    points = node(nodes, "GeometryNodeCurveToPoints", name, x, y)
    points.mode = mode
    links.new(geometry, points.inputs["Curve"])
    if mode == "LENGTH":
        links.new(spacing, points.inputs["Length"])
    return points


def cube_instance(nodes, links, points, size_xyz, rotation_socket, name, x, y):
    """Instance a box on curve points. rotation_socket is either an explicit
    path-following rotation (see path_rotation in make_group) or None, which
    leaves the instance's Rotation input unconnected/identity - correct for
    elements (posts, supports) that must stand upright regardless of the
    path's local tilt rather than follow the curve tangent."""
    size = vector(nodes, name + " Size", x, y - 160)
    for axis, socket in zip("XYZ", size_xyz):
        links.new(socket, size.inputs[axis])

    cube = node(nodes, "GeometryNodeMeshCube", name + " Source", x + 200, y - 160)
    links.new(size.outputs["Vector"], cube.inputs["Size"])

    instance = node(nodes, "GeometryNodeInstanceOnPoints", name, x + 420, y + 40)
    links.new(points.outputs["Points"], instance.inputs["Points"])
    if rotation_socket is not None:
        links.new(rotation_socket, instance.inputs["Rotation"])
    links.new(cube.outputs["Mesh"], instance.inputs["Instance"])
    return instance


def shift_lateral_local(nodes, links, geometry, lateral_socket, name, x, y):
    """Sideways shift in the instance's OWN rotated frame. Only valid for
    path_rotation-based instances, where local X is defined to equal the
    path's lateral vector (see path_rotation in make_group)."""
    translation = vector(nodes, name + " Vector", x, y - 120)
    links.new(lateral_socket, translation.inputs["X"])
    translate = node(nodes, "GeometryNodeTranslateInstances", name, x + 200, y)
    links.new(geometry, translate.inputs["Instances"])
    links.new(translation.outputs["Vector"], translate.inputs["Translation"])
    translate.inputs["Local Space"].default_value = True
    return translate.outputs["Instances"]


def offset_world_lateral(nodes, links, geometry, lateral_vector_socket,
                         distance_socket, name, x, y):
    """World-space offset along the shared lateral vector, scaled by distance.
    Used for identity-rotation elements (posts/supports), where there is no
    reliable local axis to shift along."""
    scaled = node(nodes, "ShaderNodeVectorMath", name + " Scaled", x, y - 120)
    scaled.operation = "SCALE"
    links.new(lateral_vector_socket, scaled.inputs[0])
    links.new(distance_socket, scaled.inputs["Scale"])
    translate = node(nodes, "GeometryNodeTranslateInstances", name, x + 200, y)
    links.new(geometry, translate.inputs["Instances"])
    links.new(scaled.outputs["Vector"], translate.inputs["Translation"])
    translate.inputs["Local Space"].default_value = False
    return translate.outputs["Instances"]


def lift_world_z(nodes, links, geometry, z_socket, name, x, y):
    """World-space vertical offset - unambiguous regardless of any instance's
    rotation, unlike a local-space Z shift would be."""
    translation = vector(nodes, name + " Vector", x, y - 120)
    links.new(z_socket, translation.inputs["Z"])
    translate = node(nodes, "GeometryNodeTranslateInstances", name, x + 200, y)
    links.new(geometry, translate.inputs["Instances"])
    links.new(translation.outputs["Vector"], translate.inputs["Translation"])
    translate.inputs["Local Space"].default_value = False
    return translate.outputs["Instances"]


def make_group():
    old = bpy.data.node_groups.get(GROUP_NAME)
    if old:
        bpy.data.node_groups.remove(old, do_unlink=True)

    group = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    if hasattr(group, "is_modifier"):
        group.is_modifier = True
    group.interface.new_socket(
        name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"
    )
    group.interface.new_socket(
        name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"
    )

    # Path source
    interface_socket(
        group, "Use Point A-B", "NodeSocketBool", False,
        description="Use the two point objects instead of all curves/edge chains in the host object"
    )
    interface_socket(
        group, "Point A", "NodeSocketObject",
        description="Start object for Point A-B mode"
    )
    interface_socket(
        group, "Point B", "NodeSocketObject",
        description="End object for Point A-B mode"
    )

    # Deck
    interface_socket(group, "Deck Width", "NodeSocketFloat", 2.8575, 0.3, 20.0)
    interface_socket(group, "Plank Run", "NodeSocketFloat", 0.18, 0.03, 2.0)
    interface_socket(group, "Plank Gap", "NodeSocketFloat", 0.025, 0.0, 1.0)
    interface_socket(group, "Plank Thickness", "NodeSocketFloat", 0.0508, 0.005, 0.5)
    interface_socket(group, "Plank Delete", "NodeSocketFloat", 0.0, 0.0, 1.0)
    interface_socket(group, "Plank Jitter", "NodeSocketFloat", 0.012, 0.0, 0.25)
    interface_socket(group, "Plank Rotation", "NodeSocketFloat", 0.02618, 0.0, 0.5)
    interface_socket(group, "Seed", "NodeSocketInt", 401, 0, 100000)

    # Structure
    interface_socket(group, "Joists", "NodeSocketBool", True)
    interface_socket(group, "Joist Spacing", "NodeSocketFloat", 1.8288, 0.1, 20.0)
    interface_socket(group, "Joist Width", "NodeSocketFloat", 0.10, 0.01, 1.0)
    interface_socket(group, "Joist Depth", "NodeSocketFloat", 0.20, 0.01, 2.0)
    interface_socket(group, "Side Stringers", "NodeSocketBool", True)
    interface_socket(group, "Center Stringer", "NodeSocketBool", True)
    interface_socket(group, "Stringer Width", "NodeSocketFloat", 0.1524, 0.01, 1.0)
    interface_socket(group, "Stringer Depth", "NodeSocketFloat", 0.254, 0.01, 2.0)
    interface_socket(group, "Stringer Inset", "NodeSocketFloat", 0.32, 0.0, 5.0)

    # Railings
    interface_socket(group, "Left Railing", "NodeSocketBool", True)
    interface_socket(group, "Right Railing", "NodeSocketBool", True)
    interface_socket(group, "Railing Height", "NodeSocketFloat", 1.3716, 0.1, 4.0)
    interface_socket(group, "Post Size", "NodeSocketFloat", 0.0762, 0.01, 0.5)
    interface_socket(group, "Post Spacing", "NodeSocketFloat", 1.2192, 0.1, 20.0)
    interface_socket(group, "Handrail Width", "NodeSocketFloat", 0.0762, 0.01, 0.5)
    interface_socket(group, "Handrail Thickness", "NodeSocketFloat", 0.0381, 0.01, 0.5)

    # Supports
    interface_socket(group, "Start Supports", "NodeSocketBool", True)
    interface_socket(group, "End Supports", "NodeSocketBool", True)
    interface_socket(group, "Support Width", "NodeSocketFloat", 0.3048, 0.03, 2.0)
    interface_socket(group, "Support Drop", "NodeSocketFloat", 3.6322, 0.1, 20.0)
    interface_socket(group, "Horizontal Braces", "NodeSocketBool", False)

    nodes, links = group.nodes, group.links
    group_in = node(nodes, "NodeGroupInput", "Walkway Controls", -1800, 200)
    group_out = node(nodes, "NodeGroupOutput", "Walkway Output", 2100, 200)
    # A mesh host is interpreted as edge curves. A curve host passes through
    # directly. Joining both makes the same group useful on either object type;
    # the inapplicable conversion contributes empty geometry.
    mesh_to_curve = node(nodes, "GeometryNodeMeshToCurve", "Mesh Edges To Curves",
                         -1800, 1460)
    links.new(group_in.outputs["Geometry"], mesh_to_curve.inputs["Mesh"])
    host_paths = node(nodes, "GeometryNodeJoinGeometry", "All Host Paths",
                      -1580, 1420)
    links.new(group_in.outputs["Geometry"], host_paths.inputs["Geometry"])
    links.new(mesh_to_curve.outputs["Curve"], host_paths.inputs["Geometry"])

    point_a = node(nodes, "GeometryNodeObjectInfo", "Point A Location", -1800, 1260)
    point_b = node(nodes, "GeometryNodeObjectInfo", "Point B Location", -1800, 1100)
    point_a.transform_space = "ORIGINAL"
    point_b.transform_space = "ORIGINAL"
    links.new(group_in.outputs["Point A"], point_a.inputs["Object"])
    links.new(group_in.outputs["Point B"], point_b.inputs["Object"])
    ab_line = node(nodes, "GeometryNodeCurvePrimitiveLine", "Point A-B Span",
                   -1570, 1180)
    ab_line.mode = "POINTS"
    links.new(point_a.outputs["Location"], ab_line.inputs["Start"])
    links.new(point_b.outputs["Location"], ab_line.inputs["End"])

    path_switch = node(nodes, "GeometryNodeSwitch", "Path Mode", -1350, 1320)
    path_switch.input_type = "GEOMETRY"
    links.new(group_in.outputs["Use Point A-B"], path_switch.inputs["Switch"])
    links.new(host_paths.outputs["Geometry"], path_switch.inputs["False"])
    links.new(ab_line.outputs["Curve"], path_switch.inputs["True"])
    source_curve = path_switch.outputs["Output"]

    zero = math_node(nodes, "MULTIPLY", "Zero", -1580, -1450, 0.0)
    links.new(group_in.outputs["Deck Width"], zero.inputs[0])
    half = {}
    for label in ("Deck Width", "Plank Thickness", "Joist Depth", "Stringer Depth",
                  "Railing Height", "Support Drop", "Support Width"):
        half[label] = math_node(nodes, "MULTIPLY", "Half " + label,
                                -1570, -1050 - 55 * len(half), 0.5)
        links.new(group_in.outputs[label], half[label].inputs[0])
    negative_deck_half = math_node(nodes, "MULTIPLY", "Left Deck Edge", -1570, -1500, -1.0)
    links.new(half["Deck Width"].outputs[0], negative_deck_half.inputs[0])

    # --- Shared path frame ---------------------------------------------
    # Curve to Points' native Rotation output aligns an instance's local Z
    # axis with the curve tangent (the same convention curve-bevel objects
    # use: profile flat, extrusion along Z). Path-following elements
    # (planks/stringers/joists) need that, so this builds it explicitly:
    # Z locked to tangent, then X locked to a world-up-derived lateral
    # vector so the frame doesn't twist along a sloped/3D path. Posts and
    # endpoint supports deliberately do NOT use this rotation elsewhere in
    # this function - they stay upright (identity rotation) regardless of
    # local path tilt, like real fence posts/pilings, and use the same
    # lateral_normal vector below for sideways placement instead of a
    # (rotation-dependent) local axis.
    tangent = node(nodes, "GeometryNodeInputTangent", "Path Tangent", -1580, 900)
    world_up = vector(nodes, "World Up", -1580, 780)
    world_up.inputs["Z"].default_value = 1.0
    lateral_cross = node(nodes, "ShaderNodeVectorMath", "Lateral Cross", -1380, 900)
    lateral_cross.operation = "CROSS_PRODUCT"
    links.new(tangent.outputs["Tangent"], lateral_cross.inputs[0])
    links.new(world_up.outputs["Vector"], lateral_cross.inputs[1])
    lateral_normal = node(nodes, "ShaderNodeVectorMath", "Lateral Normalized", -1180, 900)
    lateral_normal.operation = "NORMALIZE"
    links.new(lateral_cross.outputs["Vector"], lateral_normal.inputs[0])

    align_forward = node(nodes, "FunctionNodeAlignEulerToVector",
                         "Align Forward To Tangent", -980, 900)
    align_forward.axis = 'Z'
    align_forward.pivot_axis = 'AUTO'
    align_forward.inputs["Factor"].default_value = 1.0
    links.new(tangent.outputs["Tangent"], align_forward.inputs["Vector"])
    align_lateral = node(nodes, "FunctionNodeAlignEulerToVector",
                         "Lock Lateral Twist", -780, 900)
    align_lateral.axis = 'X'
    align_lateral.pivot_axis = 'Z'
    align_lateral.inputs["Factor"].default_value = 1.0
    links.new(align_forward.outputs["Rotation"], align_lateral.inputs["Rotation"])
    links.new(lateral_normal.outputs["Vector"], align_lateral.inputs["Vector"])
    path_rotation = align_lateral.outputs["Rotation"]

    plank_pitch = math_node(nodes, "ADD", "Plank Pitch", -1570, 650)
    links.new(group_in.outputs["Plank Run"], plank_pitch.inputs[0])
    links.new(group_in.outputs["Plank Gap"], plank_pitch.inputs[1])
    plank_points = curve_points(
        nodes, links, source_curve, plank_pitch.outputs[0],
        "Plank Distribution", -1360, 650
    )
    # Box axes for path-following elements: X = lateral (width), Y =
    # thickness/depth (whichever cross-axis is left - a symmetric box
    # dimension, so its exact sign doesn't matter), Z = run/segment length,
    # aligned to the tangent by path_rotation.
    plank = cube_instance(
        nodes, links, plank_points,
        (group_in.outputs["Deck Width"], group_in.outputs["Plank Thickness"],
         group_in.outputs["Plank Run"]),
        path_rotation, "Planks", -1120, 650
    )
    keep = node(nodes, "FunctionNodeRandomValue", "Seeded Plank Keep", -900, 990)
    keep.data_type = "BOOLEAN"
    links.new(group_in.outputs["Seed"], keep.inputs["Seed"])
    links.new(group_in.outputs["Plank Delete"], keep.inputs["Probability"])
    # Random boolean is used as deletion, so invert it for the instance selection.
    invert = node(nodes, "FunctionNodeBooleanMath", "Keep Existing Planks", -680, 990)
    invert.operation = "NOT"
    links.new(keep.outputs["Value"], invert.inputs[0])
    links.new(invert.outputs["Boolean"], plank.inputs["Selection"])

    plank_lifted = lift_world_z(
        nodes, links, plank.outputs["Instances"],
        half["Plank Thickness"].outputs[0], "Lift Planks To Deck Height", -950, 800
    )

    jitter = node(nodes, "FunctionNodeRandomValue", "Plank Position Jitter", -660, 820)
    jitter.data_type = "FLOAT_VECTOR"
    links.new(group_in.outputs["Seed"], jitter.inputs["Seed"])
    # X = lateral, Y = vertical (never sinks below deck), Z = along-path -
    # matches the X=lateral/Y=vertical/Z=tangent box frame above.
    jitter.inputs["Min"].default_value = (-1.0, 0.0, -1.0)
    jitter.inputs["Max"].default_value = (1.0, 1.0, 1.0)
    scale_jitter = node(nodes, "ShaderNodeVectorMath", "Scale Position Jitter", -440, 820)
    scale_jitter.operation = "SCALE"
    links.new(jitter.outputs["Value"], scale_jitter.inputs[0])
    links.new(group_in.outputs["Plank Jitter"], scale_jitter.inputs["Scale"])
    move_planks = node(nodes, "GeometryNodeTranslateInstances", "Jitter Planks", -210, 710)
    links.new(plank_lifted, move_planks.inputs["Instances"])
    links.new(scale_jitter.outputs["Vector"], move_planks.inputs["Translation"])

    random_rotation = node(nodes, "FunctionNodeRandomValue", "Plank Rotation Jitter",
                           -430, 610)
    random_rotation.data_type = "FLOAT_VECTOR"
    links.new(group_in.outputs["Seed"], random_rotation.inputs["Seed"])
    neg_rotation = math_node(nodes, "MULTIPLY", "Negative Rotation", -650, 510, -1.0)
    links.new(group_in.outputs["Plank Rotation"], neg_rotation.inputs[0])
    min_rot = vector(nodes, "Minimum Rotation", -430, 500)
    max_rot = vector(nodes, "Maximum Rotation", -430, 410)
    # Yaw jitter rotates around the box's own vertical axis, which is local Y
    # in this frame (Z is taken by the path tangent).
    links.new(neg_rotation.outputs[0], min_rot.inputs["Y"])
    links.new(group_in.outputs["Plank Rotation"], max_rot.inputs["Y"])
    links.new(min_rot.outputs["Vector"], random_rotation.inputs["Min"])
    links.new(max_rot.outputs["Vector"], random_rotation.inputs["Max"])
    rotate_planks = node(nodes, "GeometryNodeRotateInstances", "Rotate Planks", 20, 710)
    links.new(move_planks.outputs["Instances"], rotate_planks.inputs["Instances"])
    links.new(random_rotation.outputs["Value"], rotate_planks.inputs["Rotation"])

    # Segmented stringers follow the curve closely and retain rectangular stock.
    segment_length = math_node(nodes, "MULTIPLY", "Structure Segment Length",
                               -1390, 250, 0.98)
    segment_length.inputs[0].default_value = 0.25
    stringer_points = curve_points(
        nodes, links, source_curve, segment_length.outputs[0],
        "Stringer Distribution", -1180, 260
    )
    stringer = cube_instance(
        nodes, links, stringer_points,
        (group_in.outputs["Stringer Width"], group_in.outputs["Stringer Depth"],
         segment_length.outputs[0]),
        path_rotation, "Stringer Segments", -940, 270
    )
    negative_stringer_drop = math_node(nodes, "MULTIPLY", "Stringer Below Deck",
                                       -520, 120, -1.0)
    links.new(half["Stringer Depth"].outputs[0], negative_stringer_drop.inputs[0])
    edge_offset = math_node(nodes, "SUBTRACT", "Stringer Edge Offset", -730, 120)
    links.new(half["Deck Width"].outputs[0], edge_offset.inputs[0])
    links.new(group_in.outputs["Stringer Inset"], edge_offset.inputs[1])
    negative_edge = math_node(nodes, "MULTIPLY", "Left Stringer Offset",
                              -520, 30, -1.0)
    links.new(edge_offset.outputs[0], negative_edge.inputs[0])
    left_stringer = shift_lateral_local(
        nodes, links, stringer.outputs["Instances"], negative_edge.outputs[0],
        "Place Left Stringer", -300, 270
    )
    left_stringer = lift_world_z(
        nodes, links, left_stringer, negative_stringer_drop.outputs[0],
        "Drop Left Stringer", -140, 270
    )
    right_stringer = shift_lateral_local(
        nodes, links, stringer.outputs["Instances"], edge_offset.outputs[0],
        "Place Right Stringer", -300, 30
    )
    right_stringer = lift_world_z(
        nodes, links, right_stringer, negative_stringer_drop.outputs[0],
        "Drop Right Stringer", -140, 30
    )
    side_stringers = join_geometry(
        nodes, links, "Join Side Stringers", (left_stringer, right_stringer), 120, 170
    )
    side_stringers = switch_geometry(
        nodes, links, "Side Stringer Toggle", side_stringers,
        group_in.outputs["Side Stringers"], 320, 170
    )
    center_stringer = lift_world_z(
        nodes, links, stringer.outputs["Instances"], negative_stringer_drop.outputs[0],
        "Drop Center Stringer", -80, -190
    )
    center_stringer = switch_geometry(
        nodes, links, "Center Stringer Toggle", center_stringer,
        group_in.outputs["Center Stringer"], 320, -170
    )

    joist_points = curve_points(
        nodes, links, source_curve, group_in.outputs["Joist Spacing"],
        "Joist Distribution", -1120, -430
    )
    joists = cube_instance(
        nodes, links, joist_points,
        (group_in.outputs["Deck Width"], group_in.outputs["Joist Depth"],
         group_in.outputs["Joist Width"]),
        path_rotation, "Joists", -870, -430
    )
    negative_joist_drop = math_node(nodes, "MULTIPLY", "Joists Below Deck",
                                    -440, -560, -1.0)
    links.new(half["Joist Depth"].outputs[0], negative_joist_drop.inputs[0])
    placed_joists = lift_world_z(
        nodes, links, joists.outputs["Instances"], negative_joist_drop.outputs[0],
        "Drop Joists", -220, -430
    )
    placed_joists = switch_geometry(
        nodes, links, "Joist Toggle", placed_joists,
        group_in.outputs["Joists"], 120, -420
    )

    # Posts stand upright (identity rotation - see note above) and use the
    # shared lateral_normal vector for sideways placement.
    post_points = curve_points(
        nodes, links, source_curve, group_in.outputs["Post Spacing"],
        "Railing Post Distribution", 390, 1000
    )
    posts = cube_instance(
        nodes, links, post_points,
        (group_in.outputs["Post Size"], group_in.outputs["Post Size"],
         group_in.outputs["Railing Height"]),
        None, "Railing Posts", 630, 1000
    )
    posts_lifted = lift_world_z(
        nodes, links, posts.outputs["Instances"], half["Railing Height"].outputs[0],
        "Lift Posts To Deck Height", 630, 900
    )
    left_posts = offset_world_lateral(
        nodes, links, posts_lifted, lateral_normal.outputs["Vector"],
        negative_deck_half.outputs[0], "Place Left Posts", 1060, 1040
    )
    right_posts = offset_world_lateral(
        nodes, links, posts_lifted, lateral_normal.outputs["Vector"],
        half["Deck Width"].outputs[0], "Place Right Posts", 1060, 840
    )

    # Build continuous rails from offset copies of the path. This avoids the
    # gaps and crosswise pieces caused by approximating a rail with short cubes.
    left_lateral = node(nodes, "ShaderNodeVectorMath", "Left Rail Lateral", 990, 650)
    left_lateral.operation = "SCALE"
    links.new(lateral_normal.outputs["Vector"], left_lateral.inputs[0])
    links.new(negative_deck_half.outputs[0], left_lateral.inputs["Scale"])
    right_lateral = node(nodes, "ShaderNodeVectorMath", "Right Rail Lateral", 990, 510)
    right_lateral.operation = "SCALE"
    links.new(lateral_normal.outputs["Vector"], right_lateral.inputs[0])
    links.new(half["Deck Width"].outputs[0], right_lateral.inputs["Scale"])
    rail_height = vector(nodes, "Rail Height Offset", 990, 390)
    links.new(group_in.outputs["Railing Height"], rail_height.inputs["Z"])

    left_offset = node(nodes, "ShaderNodeVectorMath", "Left Rail Offset", 1190, 650)
    left_offset.operation = "ADD"
    links.new(left_lateral.outputs["Vector"], left_offset.inputs[0])
    links.new(rail_height.outputs["Vector"], left_offset.inputs[1])
    right_offset = node(nodes, "ShaderNodeVectorMath", "Right Rail Offset", 1190, 510)
    right_offset.operation = "ADD"
    links.new(right_lateral.outputs["Vector"], right_offset.inputs[0])
    links.new(rail_height.outputs["Vector"], right_offset.inputs[1])

    left_rail_curve = node(nodes, "GeometryNodeSetPosition", "Offset Left Rail",
                           1390, 650)
    right_rail_curve = node(nodes, "GeometryNodeSetPosition", "Offset Right Rail",
                            1390, 510)
    links.new(source_curve, left_rail_curve.inputs["Geometry"])
    links.new(source_curve, right_rail_curve.inputs["Geometry"])
    links.new(left_offset.outputs["Vector"], left_rail_curve.inputs["Offset"])
    links.new(right_offset.outputs["Vector"], right_rail_curve.inputs["Offset"])

    rail_radius = math_node(nodes, "MULTIPLY", "Handrail Radius", 1190, 350, 0.5)
    links.new(group_in.outputs["Handrail Width"], rail_radius.inputs[0])
    rail_profile = node(nodes, "GeometryNodeCurvePrimitiveCircle",
                        "Handrail Profile", 1400, 350)
    rail_profile.mode = "RADIUS"
    rail_profile.inputs["Resolution"].default_value = 8
    links.new(rail_radius.outputs[0], rail_profile.inputs["Radius"])
    left_rails = node(nodes, "GeometryNodeCurveToMesh", "Continuous Left Handrail",
                      1590, 650)
    right_rails = node(nodes, "GeometryNodeCurveToMesh", "Continuous Right Handrail",
                       1590, 510)
    links.new(left_rail_curve.outputs["Geometry"], left_rails.inputs["Curve"])
    links.new(right_rail_curve.outputs["Geometry"], right_rails.inputs["Curve"])
    links.new(rail_profile.outputs["Curve"], left_rails.inputs["Profile Curve"])
    links.new(rail_profile.outputs["Curve"], right_rails.inputs["Profile Curve"])
    left_railing = join_geometry(
        nodes, links, "Join Left Railing",
        (left_posts, left_rails.outputs["Mesh"]), 1770, 900
    )
    right_railing = join_geometry(
        nodes, links, "Join Right Railing",
        (right_posts, right_rails.outputs["Mesh"]), 1770, 650
    )
    left_railing = switch_geometry(
        nodes, links, "Left Railing Toggle", left_railing,
        group_in.outputs["Left Railing"], 1950, 900
    )
    right_railing = switch_geometry(
        nodes, links, "Right Railing Toggle", right_railing,
        group_in.outputs["Right Railing"], 1950, 650
    )

    # Two endpoint samples per spline/path. Endpoint Distribution generates
    # them via COUNT mode, which Curve to Points evaluates per spline - so
    # each path in a multi-curve or multi-edge-chain host gets its own pair.
    endpoint_points = curve_points(
        nodes, links, source_curve, zero.outputs[0],
        "Endpoint Distribution", 420, -720, mode="COUNT"
    )
    endpoint_points.inputs["Count"].default_value = 2
    # Identity rotation (like posts) - supports drop straight down regardless
    # of local path tilt, and use lateral_normal for sideways placement.
    endpoint_posts = cube_instance(
        nodes, links, endpoint_points,
        (group_in.outputs["Support Width"], group_in.outputs["Support Width"],
         group_in.outputs["Support Drop"]),
        None, "Endpoint Supports", 670, -720
    )
    negative_support_drop = math_node(nodes, "MULTIPLY", "Supports Below Deck",
                                      880, -970, -1.0)
    links.new(half["Support Drop"].outputs[0], negative_support_drop.inputs[0])
    support_edge = math_node(nodes, "SUBTRACT", "Support Edge Offset", 880, -1080)
    links.new(half["Deck Width"].outputs[0], support_edge.inputs[0])
    links.new(half["Support Width"].outputs[0], support_edge.inputs[1])
    negative_support_edge = math_node(nodes, "MULTIPLY", "Left Support Edge",
                                      1080, -1080, -1.0)
    links.new(support_edge.outputs[0], negative_support_edge.inputs[0])
    left_supports = offset_world_lateral(
        nodes, links, endpoint_posts.outputs["Instances"], lateral_normal.outputs["Vector"],
        negative_support_edge.outputs[0], "Place Left Supports", 1100, -720
    )
    left_supports = lift_world_z(
        nodes, links, left_supports, negative_support_drop.outputs[0],
        "Drop Left Supports", 1280, -720
    )
    right_supports = offset_world_lateral(
        nodes, links, endpoint_posts.outputs["Instances"], lateral_normal.outputs["Vector"],
        support_edge.outputs[0], "Place Right Supports", 1100, -900
    )
    right_supports = lift_world_z(
        nodes, links, right_supports, negative_support_drop.outputs[0],
        "Drop Right Supports", 1280, -900
    )
    supports = join_geometry(
        nodes, links, "Join Endpoint Supports", (left_supports, right_supports),
        1500, -800
    )
    # Endpoint toggles use Spline Parameter's Factor (0 at the start of a
    # spline, 1 at its end) rather than a global point index. A global index
    # only identifies point 0 as "the" start, which breaks as soon as the
    # host has more than one spline/path - Factor is evaluated per spline,
    # so every path's own start and end are identified correctly.
    spline_param = node(nodes, "GeometryNodeSplineParameter", "Endpoint Spline Factor", 860, -650)
    is_start = node(nodes, "FunctionNodeCompare", "Is Start Endpoint", 1070, -570)
    is_start.data_type = "FLOAT"
    is_start.operation = "LESS_THAN"
    is_start.inputs[1].default_value = 0.5
    links.new(spline_param.outputs["Factor"], is_start.inputs[0])
    start_and = node(nodes, "FunctionNodeBooleanMath", "Start Enabled", 1280, -540)
    start_and.operation = "AND"
    links.new(is_start.outputs["Result"], start_and.inputs[0])
    links.new(group_in.outputs["Start Supports"], start_and.inputs[1])
    is_end = node(nodes, "FunctionNodeCompare", "Is End Endpoint", 1070, -470)
    is_end.data_type = "FLOAT"
    is_end.operation = "GREATER_THAN"
    is_end.inputs[1].default_value = 0.5
    links.new(spline_param.outputs["Factor"], is_end.inputs[0])
    end_and = node(nodes, "FunctionNodeBooleanMath", "End Enabled", 1280, -430)
    end_and.operation = "AND"
    links.new(is_end.outputs["Result"], end_and.inputs[0])
    links.new(group_in.outputs["End Supports"], end_and.inputs[1])
    endpoint_enabled = node(nodes, "FunctionNodeBooleanMath", "Enabled Endpoint", 1470, -480)
    endpoint_enabled.operation = "OR"
    links.new(start_and.outputs["Boolean"], endpoint_enabled.inputs[0])
    links.new(end_and.outputs["Boolean"], endpoint_enabled.inputs[1])
    delete_disabled = node(nodes, "GeometryNodeDeleteGeometry", "Remove Disabled Supports",
                           1690, -800)
    delete_disabled.domain = "INSTANCE"
    not_enabled = node(nodes, "FunctionNodeBooleanMath", "Disabled Endpoint", 1490, -400)
    not_enabled.operation = "NOT"
    links.new(endpoint_enabled.outputs["Boolean"], not_enabled.inputs[0])
    links.new(supports, delete_disabled.inputs["Geometry"])
    links.new(not_enabled.outputs["Boolean"], delete_disabled.inputs["Selection"])

    wood = ensure_material("Walkway_Wood", (0.22, 0.075, 0.025), roughness=0.68)
    metal = ensure_material("Walkway_Metal", (0.08, 0.09, 0.10),
                            metallic=0.65, roughness=0.28)
    deck_geometry = set_material(
        nodes, links, "Deck Material", rotate_planks.outputs["Instances"],
        wood, 320, 710
    )
    structural = join_geometry(
        nodes, links, "Join Structure",
        (side_stringers, center_stringer, placed_joists,
         delete_disabled.outputs["Geometry"]), 1810, -100
    )
    structural = set_material(
        nodes, links, "Structure Material", structural, wood, 1970, -100
    )
    railings = join_geometry(
        nodes, links, "Join Railings", (left_railing, right_railing), 1860, 760
    )
    railings = set_material(
        nodes, links, "Railing Material", railings, metal, 2020, 760
    )
    final = join_geometry(
        nodes, links, "Walkway Assembly",
        (deck_geometry, structural, railings), 2200, 260
    )
    realize = node(nodes, "GeometryNodeRealizeInstances", "Realize Output", 2400, 260)
    links.new(final, realize.inputs["Geometry"])
    links.new(realize.outputs["Geometry"], group_out.inputs["Geometry"])

    # Frames make the large graph readable when opened.
    for label, members in (
        ("DECK", (plank_points, plank, keep, invert, jitter, move_planks,
                  random_rotation, rotate_planks)),
        ("STRUCTURE", (stringer_points, stringer, joist_points, joists)),
        ("RAILINGS", (
            post_points, posts, tangent, lateral_cross, lateral_normal,
            left_rail_curve, right_rail_curve, rail_profile,
            left_rails, right_rails,
        )),
        ("SUPPORTS", (
            endpoint_points, endpoint_posts, delete_disabled,
            spline_param, is_start, is_end, start_and, end_and,
            endpoint_enabled, not_enabled,
        )),
    ):
        frame = node(nodes, "NodeFrame", label, 0, 0)
        frame.label_size = 28
        for member in members:
            member.parent = frame

    return group


def ensure_collection():
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION_NAME)
        bpy.context.scene.collection.children.link(collection)
    return collection


def ensure_path():
    existing = bpy.data.objects.get(OBJECT_NAME)
    if existing and existing.type == "CURVE":
        return existing
    curve = bpy.data.curves.new(OBJECT_NAME + "_Curve", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 16
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(3)
    for point, position in zip(
        spline.bezier_points,
        ((-5.0, 0.0, 1.5), (-1.5, 0.5, 2.1),
         (2.0, -0.75, 2.8), (5.0, 0.0, 3.4)),
    ):
        point.co = position
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(OBJECT_NAME, curve)
    ensure_collection().objects.link(obj)
    return obj


def ensure_endpoint(name, location):
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, None)
        ensure_collection().objects.link(obj)
        obj.location = location
    obj.empty_display_type = "SPHERE"
    obj.empty_display_size = 0.22
    obj.show_in_front = True
    return obj


def set_modifier_input(modifier, group, label, value):
    """Set a modifier interface value across Blender 4.x/5.x APIs."""
    item = next(
        entry for entry in group.interface.items_tree
        if getattr(entry, "in_out", "") == "INPUT" and entry.name == label
    )
    try:
        modifier[item.identifier] = value
    except (KeyError, TypeError):
        getattr(modifier.properties.inputs, item.identifier).value = value


def install():
    path = ensure_path()
    point_a = ensure_endpoint(POINT_A_NAME, (-5.0, 0.0, 1.5))
    point_b = ensure_endpoint(POINT_B_NAME, (5.0, 0.0, 3.4))
    group = make_group()
    modifier = path.modifiers.get(MODIFIER_NAME)
    if modifier is None:
        modifier = path.modifiers.new(MODIFIER_NAME, "NODES")
    modifier.node_group = group
    set_modifier_input(modifier, group, "Point A", point_a)
    set_modifier_input(modifier, group, "Point B", point_b)
    path["walkway_role"] = "procedural_walkway"
    path["walkway_generator"] = "geometry_nodes"
    path["walkway_version"] = VERSION
    bpy.context.view_layer.objects.active = path
    path.select_set(True)
    print("WALKWAY_GEOMETRY_NODES_READY", path.name, group.name, "v" + VERSION)
    return path


if __name__ == "__main__":
    install()
