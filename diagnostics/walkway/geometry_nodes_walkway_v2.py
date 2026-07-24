"""Shantypunk Walkway V2 — clean Geometry Nodes implementation.

This is a separate replacement for the experimental V1 script. It does not
modify Claude's ``blender_walkway_generator.py`` or any existing .blend file.

Path modes
----------
* Curves / Mesh Edges: build on every spline in the host Curve object, or on
  every edge chain when installed on a Mesh object.
* Point A-B: build one straight span between two object inputs.

Blender is Z-up. Modo source dimensions that use Y as height must be mapped to
Blender Z before they are supplied to this graph.
"""

import bpy


GROUP_NAME = "GN_Shantypunk_Walkway_V2"
MODIFIER_NAME = "Shantypunk Walkway V2"
OBJECT_NAME = "Walkway_V2_Path"
COLLECTION_NAME = "Walkway_V2"
POINT_A_NAME = "Walkway_V2_Point_A"
POINT_B_NAME = "Walkway_V2_Point_B"


def add_socket(group, name, socket_type, default=None, minimum=None,
               maximum=None, description=""):
    item = group.interface.new_socket(
        name=name, in_out="INPUT", socket_type=socket_type
    )
    if default is not None:
        item.default_value = default
    if minimum is not None:
        item.min_value = minimum
    if maximum is not None:
        item.max_value = maximum
    if hasattr(item, "force_non_field"):
        item.force_non_field = True
    item.description = description
    return item


def new_node(nodes, node_type, name, location):
    item = nodes.new(node_type)
    item.name = name
    item.label = name
    item.location = location
    return item


def math_node(nodes, operation, name, location, second=None):
    item = new_node(nodes, "ShaderNodeMath", name, location)
    item.operation = operation
    if second is not None:
        item.inputs[1].default_value = second
    return item


def combine_xyz(nodes, name, location):
    return new_node(nodes, "ShaderNodeCombineXYZ", name, location)


def vector_math(nodes, operation, name, location):
    item = new_node(nodes, "ShaderNodeVectorMath", name, location)
    item.operation = operation
    return item


def geometry_switch(nodes, links, name, enabled, geometry, location):
    item = new_node(nodes, "GeometryNodeSwitch", name, location)
    item.input_type = "GEOMETRY"
    links.new(enabled, item.inputs["Switch"])
    links.new(geometry, item.inputs["True"])
    return item.outputs["Output"]


def join(nodes, links, name, geometries, location):
    item = new_node(nodes, "GeometryNodeJoinGeometry", name, location)
    for geometry in geometries:
        links.new(geometry, item.inputs["Geometry"])
    return item.outputs["Geometry"]


def frame(nodes, label, members):
    box = new_node(nodes, "NodeFrame", label, (0, 0))
    box.label_size = 26
    for member in members:
        member.parent = box
    return box


def material(name, color, metallic=0.0, roughness=0.6):
    result = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1.0)
    result.metallic = metallic
    result.roughness = roughness
    return result


def set_material(nodes, links, name, geometry, value, location):
    item = new_node(nodes, "GeometryNodeSetMaterial", name, location)
    item.inputs["Material"].default_value = value
    links.new(geometry, item.inputs["Geometry"])
    return item.outputs["Geometry"]


def offset_curve(nodes, links, curve, lateral, vertical, name, location):
    offset = vector_math(nodes, "SCALE", name + " Lateral", location)
    links.new(lateral[0], offset.inputs[0])
    links.new(lateral[1], offset.inputs["Scale"])
    lift = combine_xyz(nodes, name + " Vertical", (location[0], location[1] - 100))
    links.new(vertical, lift.inputs["Z"])
    total = vector_math(
        nodes, "ADD", name + " Offset", (location[0] + 190, location[1])
    )
    links.new(offset.outputs["Vector"], total.inputs[0])
    links.new(lift.outputs["Vector"], total.inputs[1])
    position = new_node(
        nodes, "GeometryNodeSetPosition", name, (location[0] + 380, location[1])
    )
    links.new(curve, position.inputs["Geometry"])
    links.new(total.outputs["Vector"], position.inputs["Offset"])
    return position


def curve_to_rectangle(nodes, links, curve, width, height, name, location):
    normal = new_node(
        nodes, "GeometryNodeSetCurveNormal", name + " Stable Normal", location
    )
    normal.inputs["Normal"].default_value = (0.0, 0.0, 1.0)
    links.new(curve, normal.inputs["Curve"])
    profile = new_node(
        nodes, "GeometryNodeCurvePrimitiveQuadrilateral",
        name + " Profile", (location[0], location[1] - 140)
    )
    profile.mode = "RECTANGLE"
    links.new(width, profile.inputs["Width"])
    links.new(height, profile.inputs["Height"])
    sweep = new_node(
        nodes, "GeometryNodeCurveToMesh", name, (location[0] + 210, location[1])
    )
    sweep.inputs["Fill Caps"].default_value = True
    links.new(normal.outputs["Curve"], sweep.inputs["Curve"])
    links.new(profile.outputs["Curve"], sweep.inputs["Profile Curve"])
    return sweep


def curve_to_round(nodes, links, curve, radius, name, location):
    normal = new_node(
        nodes, "GeometryNodeSetCurveNormal", name + " Stable Normal", location
    )
    normal.inputs["Normal"].default_value = (0.0, 0.0, 1.0)
    links.new(curve, normal.inputs["Curve"])
    profile = new_node(
        nodes, "GeometryNodeCurvePrimitiveCircle",
        name + " Profile", (location[0], location[1] - 140)
    )
    profile.mode = "RADIUS"
    profile.inputs["Resolution"].default_value = 8
    links.new(radius, profile.inputs["Radius"])
    sweep = new_node(
        nodes, "GeometryNodeCurveToMesh", name, (location[0] + 210, location[1])
    )
    sweep.inputs["Fill Caps"].default_value = True
    links.new(normal.outputs["Curve"], sweep.inputs["Curve"])
    links.new(profile.outputs["Curve"], sweep.inputs["Profile Curve"])
    return sweep


def cube_source(nodes, links, name, sizes, z_center, location):
    size = combine_xyz(nodes, name + " Size", location)
    for axis, value in zip(("X", "Y", "Z"), sizes):
        links.new(value, size.inputs[axis])
    cube = new_node(
        nodes, "GeometryNodeMeshCube", name + " Cube",
        (location[0] + 190, location[1])
    )
    links.new(size.outputs["Vector"], cube.inputs["Size"])
    translation = combine_xyz(
        nodes, name + " Center", (location[0] + 190, location[1] - 130)
    )
    links.new(z_center, translation.inputs["Z"])
    transform = new_node(
        nodes, "GeometryNodeTransform", name + " Origin",
        (location[0] + 390, location[1])
    )
    links.new(cube.outputs["Mesh"], transform.inputs["Geometry"])
    links.new(translation.outputs["Vector"], transform.inputs["Translation"])
    return transform


def build_group():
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

    add_socket(group, "Use Point A-B", "NodeSocketBool", False)
    add_socket(group, "Point A", "NodeSocketObject")
    add_socket(group, "Point B", "NodeSocketObject")
    add_socket(group, "Walkway Width", "NodeSocketFloat", 1.2, 0.2, 20.0)
    add_socket(group, "Plank Run", "NodeSocketFloat", 0.14, 0.02, 2.0)
    add_socket(group, "Plank Gap", "NodeSocketFloat", 0.012, 0.0, 1.0)
    add_socket(group, "Plank Thickness", "NodeSocketFloat", 0.035, 0.005, 0.5)
    add_socket(group, "Edge Overhang", "NodeSocketFloat", 0.04, 0.0, 2.0)
    add_socket(group, "Position Jitter", "NodeSocketFloat", 0.006, 0.0, 0.25)
    add_socket(group, "Yaw Jitter", "NodeSocketFloat", 0.020944, 0.0, 1.0)
    add_socket(group, "Roll Jitter", "NodeSocketFloat", 0.017453, 0.0, 1.0)
    add_socket(group, "Scale Jitter", "NodeSocketFloat", 0.025, 0.0, 0.5)
    add_socket(group, "Delete Fraction", "NodeSocketFloat", 0.0, 0.0, 1.0)
    add_socket(group, "Seed", "NodeSocketInt", 1, 0, 100000)
    add_socket(group, "Joists", "NodeSocketBool", True)
    add_socket(group, "Joist Count", "NodeSocketInt", 3, 1, 3)
    add_socket(group, "Joist Width", "NodeSocketFloat", 0.09, 0.01, 1.0)
    add_socket(group, "Joist Height", "NodeSocketFloat", 0.09, 0.01, 2.0)
    add_socket(group, "Joist Inset", "NodeSocketFloat", 0.08, 0.0, 5.0)
    add_socket(group, "Posts", "NodeSocketBool", True)
    add_socket(group, "Post Spacing", "NodeSocketFloat", 1.0, 0.1, 20.0)
    add_socket(group, "Post Size", "NodeSocketFloat", 0.09, 0.01, 1.0)
    add_socket(group, "Post Drop", "NodeSocketFloat", 0.6, 0.05, 20.0)
    add_socket(
        group, "Support Post Inset", "NodeSocketFloat", 0.08, 0.0, 5.0,
        description="Independent distance of leg posts inward from each deck edge"
    )
    add_socket(group, "Left Railing", "NodeSocketBool", True)
    add_socket(group, "Right Railing", "NodeSocketBool", True)
    add_socket(group, "Rail Height", "NodeSocketFloat", 1.1, 0.2, 4.0)
    add_socket(group, "Rail Post Spacing", "NodeSocketFloat", 1.0, 0.1, 20.0)
    add_socket(group, "Rail Post Size", "NodeSocketFloat", 0.06, 0.01, 0.5)
    add_socket(
        group, "Railing Outset", "NodeSocketFloat", 0.0, -2.0, 2.0,
        description="Independent outward offset beyond the deck edge for railing posts and handrail"
    )
    add_socket(group, "Handrail Diameter", "NodeSocketFloat", 0.065, 0.01, 0.5)

    nodes, links = group.nodes, group.links
    inp = new_node(nodes, "NodeGroupInput", "Walkway Controls", (-2200, 200))
    out = new_node(nodes, "NodeGroupOutput", "Walkway Output", (2450, 200))

    # Path source: every host spline/edge chain, or one object-to-object line.
    mesh_curve = new_node(
        nodes, "GeometryNodeMeshToCurve", "Mesh Edges", (-2000, 1250)
    )
    links.new(inp.outputs["Geometry"], mesh_curve.inputs["Mesh"])
    host_paths = new_node(
        nodes, "GeometryNodeJoinGeometry", "All Host Paths", (-1800, 1300)
    )
    links.new(inp.outputs["Geometry"], host_paths.inputs["Geometry"])
    links.new(mesh_curve.outputs["Curve"], host_paths.inputs["Geometry"])
    info_a = new_node(nodes, "GeometryNodeObjectInfo", "Point A", (-2000, 1080))
    info_b = new_node(nodes, "GeometryNodeObjectInfo", "Point B", (-2000, 920))
    info_a.transform_space = "ORIGINAL"
    info_b.transform_space = "ORIGINAL"
    links.new(inp.outputs["Point A"], info_a.inputs["Object"])
    links.new(inp.outputs["Point B"], info_b.inputs["Object"])
    ab = new_node(
        nodes, "GeometryNodeCurvePrimitiveLine", "Point A-B", (-1780, 1030)
    )
    ab.mode = "POINTS"
    links.new(info_a.outputs["Location"], ab.inputs["Start"])
    links.new(info_b.outputs["Location"], ab.inputs["End"])
    source = new_node(nodes, "GeometryNodeSwitch", "Path Mode", (-1560, 1210))
    source.input_type = "GEOMETRY"
    links.new(inp.outputs["Use Point A-B"], source.inputs["Switch"])
    links.new(host_paths.outputs["Geometry"], source.inputs["False"])
    links.new(ab.outputs["Curve"], source.inputs["True"])
    path = source.outputs["Output"]
    frame(nodes, "1  PATH SOURCE", (mesh_curve, host_paths, info_a, info_b, ab, source))

    # Stable Blender frame: Y follows the path, Z remains up, X crosses it.
    tangent = new_node(nodes, "GeometryNodeInputTangent", "Path Tangent", (-1420, 920))
    world_up = combine_xyz(nodes, "Blender Z Up", (-1420, 790))
    world_up.inputs["Z"].default_value = 1.0
    lateral = vector_math(nodes, "CROSS_PRODUCT", "Stable Lateral", (-1220, 920))
    links.new(tangent.outputs["Tangent"], lateral.inputs[0])
    links.new(world_up.outputs["Vector"], lateral.inputs[1])
    lateral_norm = vector_math(nodes, "NORMALIZE", "Normalized Lateral", (-1020, 920))
    links.new(lateral.outputs["Vector"], lateral_norm.inputs[0])
    corrected_up = vector_math(nodes, "CROSS_PRODUCT", "Corrected Up", (-1020, 790))
    links.new(lateral_norm.outputs["Vector"], corrected_up.inputs[0])
    links.new(tangent.outputs["Tangent"], corrected_up.inputs[1])
    rotation = new_node(
        nodes, "FunctionNodeAxesToRotation", "Stable Path Rotation", (-810, 900)
    )
    rotation.primary_axis = "Y"
    rotation.secondary_axis = "Z"
    links.new(tangent.outputs["Tangent"], rotation.inputs["Primary Axis"])
    links.new(corrected_up.outputs["Vector"], rotation.inputs["Secondary Axis"])

    zero = math_node(nodes, "MULTIPLY", "Zero", (-1420, 650), 0.0)
    links.new(inp.outputs["Walkway Width"], zero.inputs[0])
    half_plank = math_node(nodes, "MULTIPLY", "Half Plank Thickness", (-1220, 650), 0.5)
    links.new(inp.outputs["Plank Thickness"], half_plank.inputs[0])
    pitch = math_node(nodes, "ADD", "Plank Pitch", (-1420, 460))
    links.new(inp.outputs["Plank Run"], pitch.inputs[0])
    links.new(inp.outputs["Plank Gap"], pitch.inputs[1])
    plank_span = math_node(nodes, "MULTIPLY_ADD", "Plank Span", (-1220, 460))
    plank_span.inputs[1].default_value = 2.0
    links.new(inp.outputs["Edge Overhang"], plank_span.inputs[0])
    links.new(inp.outputs["Walkway Width"], plank_span.inputs[2])

    plank_points = new_node(
        nodes, "GeometryNodeCurveToPoints", "Plank Distribution", (-980, 500)
    )
    plank_points.mode = "LENGTH"
    links.new(path, plank_points.inputs["Curve"])
    links.new(pitch.outputs[0], plank_points.inputs["Length"])
    plank_rotation = new_node(
        nodes, "FunctionNodeAxesToRotation",
        "Plank Rotation — Z Stays Up", (-760, 610)
    )
    plank_rotation.primary_axis = "Y"
    plank_rotation.secondary_axis = "Z"
    links.new(plank_points.outputs["Tangent"], plank_rotation.inputs["Primary Axis"])
    links.new(world_up.outputs["Vector"], plank_rotation.inputs["Secondary Axis"])
    plank_source = cube_source(
        nodes, links, "Plank",
        (plank_span.outputs[0], inp.outputs["Plank Run"],
         inp.outputs["Plank Thickness"]),
        half_plank.outputs[0], (-760, 350)
    )
    planks = new_node(
        nodes, "GeometryNodeInstanceOnPoints", "Instance Planks", (-320, 500)
    )
    links.new(plank_points.outputs["Points"], planks.inputs["Points"])
    # The sampled tangent turns each plank with the path, while the explicit
    # secondary Z axis prevents slope/curve tilt from rolling plank thickness.
    links.new(plank_rotation.outputs["Rotation"], planks.inputs["Rotation"])
    links.new(plank_source.outputs["Geometry"], planks.inputs["Instance"])

    delete = new_node(nodes, "FunctionNodeRandomValue", "Seeded Deletion", (-540, 710))
    delete.data_type = "BOOLEAN"
    links.new(inp.outputs["Delete Fraction"], delete.inputs["Probability"])
    links.new(inp.outputs["Seed"], delete.inputs["Seed"])
    keep = new_node(nodes, "FunctionNodeBooleanMath", "Keep Plank", (-320, 710))
    keep.operation = "NOT"
    links.new(delete.outputs["Value"], keep.inputs[0])
    links.new(keep.outputs["Boolean"], planks.inputs["Selection"])

    position_random = new_node(
        nodes, "FunctionNodeRandomValue", "Position Variation", (-300, 360)
    )
    position_random.data_type = "FLOAT_VECTOR"
    position_random.inputs["Min"].default_value = (-1.0, -1.0, 0.0)
    position_random.inputs["Max"].default_value = (1.0, 1.0, 1.0)
    links.new(inp.outputs["Seed"], position_random.inputs["Seed"])
    position_scale = vector_math(
        nodes, "SCALE", "Scale Position Variation", (-80, 360)
    )
    links.new(position_random.outputs["Value"], position_scale.inputs[0])
    links.new(inp.outputs["Position Jitter"], position_scale.inputs["Scale"])
    moved = new_node(
        nodes, "GeometryNodeTranslateInstances", "Jitter Planks", (130, 500)
    )
    links.new(planks.outputs["Instances"], moved.inputs["Instances"])
    links.new(position_scale.outputs["Vector"], moved.inputs["Translation"])
    if "Local Space" in moved.inputs:
        moved.inputs["Local Space"].default_value = True

    negative_yaw = math_node(nodes, "MULTIPLY", "Negative Yaw", (-300, 230), -1.0)
    negative_roll = math_node(nodes, "MULTIPLY", "Negative Roll", (-300, 150), -1.0)
    links.new(inp.outputs["Yaw Jitter"], negative_yaw.inputs[0])
    links.new(inp.outputs["Roll Jitter"], negative_roll.inputs[0])
    min_rotation = combine_xyz(nodes, "Minimum Rotation", (-80, 220))
    max_rotation = combine_xyz(nodes, "Maximum Rotation", (-80, 120))
    links.new(negative_roll.outputs[0], min_rotation.inputs["Y"])
    links.new(negative_yaw.outputs[0], min_rotation.inputs["Z"])
    links.new(inp.outputs["Roll Jitter"], max_rotation.inputs["Y"])
    links.new(inp.outputs["Yaw Jitter"], max_rotation.inputs["Z"])
    rotation_random = new_node(
        nodes, "FunctionNodeRandomValue", "Rotation Variation", (120, 220)
    )
    rotation_random.data_type = "FLOAT_VECTOR"
    links.new(min_rotation.outputs["Vector"], rotation_random.inputs["Min"])
    links.new(max_rotation.outputs["Vector"], rotation_random.inputs["Max"])
    links.new(inp.outputs["Seed"], rotation_random.inputs["Seed"])
    rotated = new_node(
        nodes, "GeometryNodeRotateInstances", "Rotate Planks", (360, 500)
    )
    links.new(moved.outputs["Instances"], rotated.inputs["Instances"])
    links.new(rotation_random.outputs["Value"], rotated.inputs["Rotation"])
    if "Local Space" in rotated.inputs:
        rotated.inputs["Local Space"].default_value = True

    negative_scale = math_node(nodes, "SUBTRACT", "Minimum Scale", (110, 60))
    negative_scale.inputs[0].default_value = 1.0
    links.new(inp.outputs["Scale Jitter"], negative_scale.inputs[1])
    positive_scale = math_node(nodes, "ADD", "Maximum Scale", (110, -20))
    positive_scale.inputs[0].default_value = 1.0
    links.new(inp.outputs["Scale Jitter"], positive_scale.inputs[1])
    scale_random = new_node(
        nodes, "FunctionNodeRandomValue", "Scale Variation", (350, 100)
    )
    scale_random.data_type = "FLOAT"
    links.new(negative_scale.outputs[0], scale_random.inputs["Min"])
    links.new(positive_scale.outputs[0], scale_random.inputs["Max"])
    links.new(inp.outputs["Seed"], scale_random.inputs["Seed"])
    scale_vector = combine_xyz(nodes, "Uniform Scale", (560, 100))
    for axis in ("X", "Y", "Z"):
        links.new(scale_random.outputs["Value"], scale_vector.inputs[axis])
    scaled = new_node(
        nodes, "GeometryNodeScaleInstances", "Scale Planks", (590, 500)
    )
    links.new(rotated.outputs["Instances"], scaled.inputs["Instances"])
    links.new(scale_vector.outputs["Vector"], scaled.inputs["Scale"])
    frame(nodes, "2  PLANKS", (
        tangent, world_up, lateral, lateral_norm, corrected_up, rotation,
        pitch, plank_span, plank_points, plank_rotation, plank_source,
        planks, delete, keep,
        position_random, position_scale, moved, min_rotation, max_rotation,
        rotation_random, rotated, scale_random, scale_vector, scaled,
    ))

    # Continuous rectangular joists: outer pair plus optional center.
    half_width = math_node(nodes, "MULTIPLY", "Half Walkway", (-900, -180), 0.5)
    links.new(inp.outputs["Walkway Width"], half_width.inputs[0])
    outer_offset = math_node(nodes, "SUBTRACT", "Outer Joist Offset", (-700, -180))
    links.new(half_width.outputs[0], outer_offset.inputs[0])
    links.new(inp.outputs["Joist Inset"], outer_offset.inputs[1])
    left_value = math_node(nodes, "MULTIPLY", "Left Joist Offset", (-500, -260), -1.0)
    links.new(outer_offset.outputs[0], left_value.inputs[0])
    half_joist = math_node(nodes, "MULTIPLY", "Half Joist Height", (-700, -360), -0.5)
    links.new(inp.outputs["Joist Height"], half_joist.inputs[0])

    left_curve = offset_curve(
        nodes, links, path, (lateral_norm.outputs["Vector"], left_value.outputs[0]),
        half_joist.outputs[0], "Left Joist Path", (-450, -180)
    )
    center_curve = offset_curve(
        nodes, links, path, (lateral_norm.outputs["Vector"], zero.outputs[0]),
        half_joist.outputs[0], "Center Joist Path", (-450, -470)
    )
    right_curve = offset_curve(
        nodes, links, path, (lateral_norm.outputs["Vector"], outer_offset.outputs[0]),
        half_joist.outputs[0], "Right Joist Path", (-450, -760)
    )
    left_joist = curve_to_rectangle(
        nodes, links, left_curve.outputs["Geometry"],
        inp.outputs["Joist Width"], inp.outputs["Joist Height"],
        "Left Joist", (160, -180)
    )
    center_joist = curve_to_rectangle(
        nodes, links, center_curve.outputs["Geometry"],
        inp.outputs["Joist Width"], inp.outputs["Joist Height"],
        "Center Joist", (160, -470)
    )
    right_joist = curve_to_rectangle(
        nodes, links, right_curve.outputs["Geometry"],
        inp.outputs["Joist Width"], inp.outputs["Joist Height"],
        "Right Joist", (160, -760)
    )
    count_three = new_node(nodes, "FunctionNodeCompare", "Three Joists", (400, -430))
    count_three.data_type = "INT"
    count_three.operation = "EQUAL"
    count_three.inputs[1].default_value = 3
    links.new(inp.outputs["Joist Count"], count_three.inputs[0])
    count_one = new_node(nodes, "FunctionNodeCompare", "One Joist", (400, -540))
    count_one.data_type = "INT"
    count_one.operation = "EQUAL"
    count_one.inputs[1].default_value = 1
    links.new(inp.outputs["Joist Count"], count_one.inputs[0])
    side_pair = join(
        nodes, links, "Outer Joists",
        (left_joist.outputs["Mesh"], right_joist.outputs["Mesh"]), (410, -230)
    )
    sides_for_two_or_three = new_node(
        nodes, "FunctionNodeBooleanMath", "At Least Two", (600, -330)
    )
    sides_for_two_or_three.operation = "NOT"
    links.new(count_one.outputs["Result"], sides_for_two_or_three.inputs[0])
    side_pair = geometry_switch(
        nodes, links, "Outer Joist Count", sides_for_two_or_three.outputs["Boolean"],
        side_pair, (620, -230)
    )
    center_only = geometry_switch(
        nodes, links, "Center Joist Count", count_three.outputs["Result"],
        center_joist.outputs["Mesh"], (620, -470)
    )
    one_center = geometry_switch(
        nodes, links, "Single Center Joist", count_one.outputs["Result"],
        center_joist.outputs["Mesh"], (620, -610)
    )
    joists = join(
        nodes, links, "Configured Joists", (side_pair, center_only, one_center),
        (830, -360)
    )
    joists = geometry_switch(
        nodes, links, "Joists Toggle", inp.outputs["Joists"], joists, (1020, -360)
    )
    frame(nodes, "3  CONTINUOUS JOISTS", (
        half_width, outer_offset, left_value, half_joist,
        left_curve, center_curve, right_curve,
        left_joist, center_joist, right_joist,
        count_three, count_one, sides_for_two_or_three,
    ))

    # Posts: stable vertical cubes at the two outer joist lines.
    post_points = new_node(
        nodes, "GeometryNodeCurveToPoints", "Support Distribution", (-600, -1020)
    )
    post_points.mode = "LENGTH"
    links.new(path, post_points.inputs["Curve"])
    links.new(inp.outputs["Post Spacing"], post_points.inputs["Length"])
    half_post_drop = math_node(
        nodes, "MULTIPLY", "Half Post Drop", (-400, -1200), -0.5
    )
    links.new(inp.outputs["Post Drop"], half_post_drop.inputs[0])
    post_source = cube_source(
        nodes, links, "Support Post",
        (inp.outputs["Post Size"], inp.outputs["Post Size"], inp.outputs["Post Drop"]),
        half_post_drop.outputs[0], (-380, -1050)
    )
    support_post_offset = math_node(
        nodes, "SUBTRACT", "Support Post From Center", (-170, -1240)
    )
    links.new(half_width.outputs[0], support_post_offset.inputs[0])
    links.new(inp.outputs["Support Post Inset"], support_post_offset.inputs[1])
    negative_support_post = math_node(
        nodes, "MULTIPLY", "Left Support Post", (30, -1240), -1.0
    )
    links.new(support_post_offset.outputs[0], negative_support_post.inputs[0])
    post_instances = new_node(
        nodes, "GeometryNodeInstanceOnPoints", "Instance Supports", (60, -1020)
    )
    links.new(post_points.outputs["Points"], post_instances.inputs["Points"])
    links.new(post_source.outputs["Geometry"], post_instances.inputs["Instance"])
    left_post_offset = combine_xyz(nodes, "Left Support Offset", (270, -1120))
    right_post_offset = combine_xyz(nodes, "Right Support Offset", (270, -1230))
    links.new(negative_support_post.outputs[0], left_post_offset.inputs["X"])
    links.new(support_post_offset.outputs[0], right_post_offset.inputs["X"])
    left_posts = new_node(
        nodes, "GeometryNodeTranslateInstances", "Left Supports", (480, -1020)
    )
    right_posts = new_node(
        nodes, "GeometryNodeTranslateInstances", "Right Supports", (480, -1190)
    )
    for item, value in ((left_posts, left_post_offset), (right_posts, right_post_offset)):
        links.new(post_instances.outputs["Instances"], item.inputs["Instances"])
        links.new(value.outputs["Vector"], item.inputs["Translation"])
        if "Local Space" in item.inputs:
            item.inputs["Local Space"].default_value = True
    supports = join(
        nodes, links, "Join Supports",
        (left_posts.outputs["Instances"], right_posts.outputs["Instances"]),
        (700, -1080)
    )
    supports = geometry_switch(
        nodes, links, "Posts Toggle", inp.outputs["Posts"], supports, (900, -1080)
    )
    frame(nodes, "4  SUPPORT POSTS", (
        post_points, half_post_drop, post_source, post_instances,
        support_post_offset, negative_support_post,
        left_post_offset, right_post_offset, left_posts, right_posts,
    ))

    # Vertical rail posts and truly continuous handrails.
    rail_points = new_node(
        nodes, "GeometryNodeCurveToPoints", "Rail Post Distribution", (1160, 1020)
    )
    rail_points.mode = "LENGTH"
    links.new(path, rail_points.inputs["Curve"])
    links.new(inp.outputs["Rail Post Spacing"], rail_points.inputs["Length"])
    half_rail = math_node(nodes, "MULTIPLY", "Half Rail Height", (1160, 850), 0.5)
    links.new(inp.outputs["Rail Height"], half_rail.inputs[0])
    rail_post_source = cube_source(
        nodes, links, "Rail Post",
        (inp.outputs["Rail Post Size"], inp.outputs["Rail Post Size"],
         inp.outputs["Rail Height"]),
        half_rail.outputs[0], (1380, 850)
    )
    half_rail_post = math_node(
        nodes, "MULTIPLY", "Half Rail Post Size", (1580, 780), 0.5
    )
    links.new(inp.outputs["Rail Post Size"], half_rail_post.inputs[0])
    rail_edge_center = math_node(
        nodes, "ADD", "Rail Center At Edge", (1780, 780)
    )
    links.new(half_width.outputs[0], rail_edge_center.inputs[0])
    links.new(half_rail_post.outputs[0], rail_edge_center.inputs[1])
    rail_center_offset = math_node(
        nodes, "ADD", "Independent Rail Center", (1980, 780)
    )
    links.new(rail_edge_center.outputs[0], rail_center_offset.inputs[0])
    links.new(inp.outputs["Railing Outset"], rail_center_offset.inputs[1])
    negative_rail_center = math_node(
        nodes, "MULTIPLY", "Left Rail Center", (2180, 780), -1.0
    )
    links.new(rail_center_offset.outputs[0], negative_rail_center.inputs[0])

    # Derive the post-center points from each sampled tangent. The handrail
    # curves below use the same scalar offsets, so their centerlines pass
    # exactly through the post tops.
    rail_lateral_cross = vector_math(
        nodes, "CROSS_PRODUCT", "Rail Post Lateral", (1380, 1120)
    )
    links.new(rail_points.outputs["Tangent"], rail_lateral_cross.inputs[0])
    links.new(world_up.outputs["Vector"], rail_lateral_cross.inputs[1])
    rail_lateral = vector_math(
        nodes, "NORMALIZE", "Normalized Rail Post Lateral", (1580, 1120)
    )
    links.new(rail_lateral_cross.outputs["Vector"], rail_lateral.inputs[0])
    left_post_vector = vector_math(
        nodes, "SCALE", "Left Post Center Offset", (1780, 1120)
    )
    right_post_vector = vector_math(
        nodes, "SCALE", "Right Post Center Offset", (1780, 980)
    )
    links.new(rail_lateral.outputs["Vector"], left_post_vector.inputs[0])
    links.new(negative_rail_center.outputs[0], left_post_vector.inputs["Scale"])
    links.new(rail_lateral.outputs["Vector"], right_post_vector.inputs[0])
    links.new(rail_center_offset.outputs[0], right_post_vector.inputs["Scale"])
    left_post_points = new_node(
        nodes, "GeometryNodeSetPosition", "Left Rail Build Points", (1980, 1120)
    )
    right_post_points = new_node(
        nodes, "GeometryNodeSetPosition", "Right Rail Build Points", (1980, 980)
    )
    links.new(rail_points.outputs["Points"], left_post_points.inputs["Geometry"])
    links.new(rail_points.outputs["Points"], right_post_points.inputs["Geometry"])
    links.new(left_post_vector.outputs["Vector"], left_post_points.inputs["Offset"])
    links.new(right_post_vector.outputs["Vector"], right_post_points.inputs["Offset"])
    left_rail_posts = new_node(
        nodes, "GeometryNodeInstanceOnPoints", "Left Rail Posts", (2190, 1120)
    )
    right_rail_posts = new_node(
        nodes, "GeometryNodeInstanceOnPoints", "Right Rail Posts", (2190, 950)
    )
    for item, points in (
        (left_rail_posts, left_post_points),
        (right_rail_posts, right_post_points),
    ):
        links.new(points.outputs["Geometry"], item.inputs["Points"])
        links.new(rail_post_source.outputs["Geometry"], item.inputs["Instance"])

    left_handrail_path = offset_curve(
        nodes, links, path,
        (lateral_norm.outputs["Vector"], negative_rail_center.outputs[0]),
        inp.outputs["Rail Height"], "Left Handrail Path", (1160, 520)
    )
    right_handrail_path = offset_curve(
        nodes, links, path,
        (lateral_norm.outputs["Vector"], rail_center_offset.outputs[0]),
        inp.outputs["Rail Height"], "Right Handrail Path", (1160, 250)
    )
    rail_radius = math_node(nodes, "MULTIPLY", "Handrail Radius", (1740, 400), 0.5)
    links.new(inp.outputs["Handrail Diameter"], rail_radius.inputs[0])
    left_handrail = curve_to_round(
        nodes, links, left_handrail_path.outputs["Geometry"],
        rail_radius.outputs[0], "Left Continuous Handrail", (1780, 510)
    )
    right_handrail = curve_to_round(
        nodes, links, right_handrail_path.outputs["Geometry"],
        rail_radius.outputs[0], "Right Continuous Handrail", (1780, 240)
    )
    left_railing = join(
        nodes, links, "Left Railing",
        (left_rail_posts.outputs["Instances"], left_handrail.outputs["Mesh"]),
        (2220, 700)
    )
    right_railing = join(
        nodes, links, "Right Railing",
        (right_rail_posts.outputs["Instances"], right_handrail.outputs["Mesh"]),
        (2220, 450)
    )
    left_railing = geometry_switch(
        nodes, links, "Left Railing Toggle", inp.outputs["Left Railing"],
        left_railing, (2400, 700)
    )
    right_railing = geometry_switch(
        nodes, links, "Right Railing Toggle", inp.outputs["Right Railing"],
        right_railing, (2400, 450)
    )
    frame(nodes, "5  RAILINGS", (
        rail_points, half_rail, rail_post_source,
        half_rail_post, rail_edge_center, rail_center_offset,
        negative_rail_center,
        rail_lateral_cross, rail_lateral,
        left_post_vector, right_post_vector,
        left_post_points, right_post_points,
        left_rail_posts, right_rail_posts,
        left_handrail_path, right_handrail_path, rail_radius,
        left_handrail, right_handrail,
    ))

    wood = material("Walkway_V2_Wood", (0.24, 0.15, 0.09), roughness=0.62)
    metal = material(
        "Walkway_V2_Metal", (0.08, 0.09, 0.10), metallic=0.65, roughness=0.3
    )
    deck_out = set_material(
        nodes, links, "Deck Material", scaled.outputs["Instances"],
        wood, (1000, 500)
    )
    structure_out = join(
        nodes, links, "Structure", (joists, supports), (1220, -550)
    )
    structure_out = set_material(
        nodes, links, "Structure Material", structure_out,
        wood, (1420, -550)
    )
    rails_out = join(
        nodes, links, "Railings", (left_railing, right_railing), (2600, 580)
    )
    rails_out = set_material(
        nodes, links, "Rail Material", rails_out, metal, (2780, 580)
    )
    result = join(
        nodes, links, "Walkway V2 Assembly",
        (deck_out, structure_out, rails_out), (3000, 200)
    )
    realize = new_node(
        nodes, "GeometryNodeRealizeInstances", "Realize Output", (3200, 200)
    )
    links.new(result, realize.inputs["Geometry"])
    links.new(realize.outputs["Geometry"], out.inputs["Geometry"])
    return group


def ensure_collection():
    result = bpy.data.collections.get(COLLECTION_NAME)
    if result is None:
        result = bpy.data.collections.new(COLLECTION_NAME)
        bpy.context.scene.collection.children.link(result)
    return result


def ensure_endpoint(name, location):
    result = bpy.data.objects.get(name)
    if result is None:
        result = bpy.data.objects.new(name, None)
        ensure_collection().objects.link(result)
        result.location = location
    result.empty_display_type = "SPHERE"
    result.empty_display_size = 0.18
    result.show_in_front = True
    return result


def ensure_host():
    active = bpy.context.active_object
    if active and active.type in {"CURVE", "MESH"}:
        return active
    existing = bpy.data.objects.get(OBJECT_NAME)
    if existing and existing.type == "CURVE":
        return existing
    curve = bpy.data.curves.new(OBJECT_NAME + "_Curve", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 24
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(3)
    for point, position in zip(
        spline.bezier_points,
        ((-4.0, 0.0, 0.8), (-1.3, 0.8, 1.1),
         (1.3, -0.8, 1.4), (4.0, 0.0, 1.7)),
    ):
        point.co = position
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    result = bpy.data.objects.new(OBJECT_NAME, curve)
    ensure_collection().objects.link(result)
    return result


def set_modifier_value(modifier, group, label, value):
    item = next(
        entry for entry in group.interface.items_tree
        if getattr(entry, "in_out", "") == "INPUT" and entry.name == label
    )
    try:
        modifier[item.identifier] = value
    except (KeyError, TypeError):
        getattr(modifier.properties.inputs, item.identifier).value = value


def install():
    host = ensure_host()
    point_a = ensure_endpoint(POINT_A_NAME, (-4.0, 0.0, 0.8))
    point_b = ensure_endpoint(POINT_B_NAME, (4.0, 0.0, 1.7))
    group = build_group()
    modifier = host.modifiers.get(MODIFIER_NAME)
    if modifier is None:
        modifier = host.modifiers.new(MODIFIER_NAME, "NODES")
    modifier.node_group = group
    set_modifier_value(modifier, group, "Point A", point_a)
    set_modifier_value(modifier, group, "Point B", point_b)
    host["walkway_role"] = "procedural_walkway"
    host["walkway_generator"] = "geometry_nodes_v2"
    host["walkway_version"] = "2.0"
    bpy.context.view_layer.objects.active = host
    host.select_set(True)
    print("WALKWAY_V2_READY", host.name, group.name)
    return host


if __name__ == "__main__":
    install()
