"""Shared Geometry Nodes stair-flight asset for circulation v0.3.0."""

import math
import bpy


GROUP_NAME = "SPC_GN_Editable_Stair_Flight_v030"
MODIFIER_NAME = "SPC Editable Stair Flight"


def _socket(group, name, direction, socket_type, **values):
    socket = group.interface.new_socket(name=name, in_out=direction, socket_type=socket_type)
    for key, value in values.items():
        if hasattr(socket, key):
            setattr(socket, key, value)
    return socket


def ensure_stair_group():
    old = bpy.data.node_groups.get(GROUP_NAME)
    if old:
        return old
    group = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    group.is_modifier = True
    _socket(group, "Geometry", "OUTPUT", "NodeSocketGeometry")
    _socket(group, "Step Count", "INPUT", "NodeSocketInt", default_value=8, min_value=1, max_value=12, force_non_field=True)
    _socket(group, "Width", "INPUT", "NodeSocketFloat", default_value=1.1, min_value=0.4, max_value=4.0, force_non_field=True)
    _socket(group, "Rise", "INPUT", "NodeSocketFloat", default_value=0.18, min_value=0.08, max_value=0.30, force_non_field=True)
    _socket(group, "Run", "INPUT", "NodeSocketFloat", default_value=0.28, min_value=0.15, max_value=0.60, force_non_field=True)
    _socket(group, "Tread Thickness", "INPUT", "NodeSocketFloat", default_value=0.04, min_value=0.01, max_value=0.20, force_non_field=True)

    n, l = group.nodes, group.links
    group_in = n.new("NodeGroupInput")
    group_in.location = (-600, 80)
    group_out = n.new("NodeGroupOutput")
    group_out.location = (520, 80)
    points = n.new("GeometryNodeMeshLine")
    points.mode = "OFFSET"
    points.location = (-360, 180)
    offset = n.new("ShaderNodeCombineXYZ")
    offset.location = (-560, -80)
    size = n.new("ShaderNodeCombineXYZ")
    size.location = (-160, -130)
    cube = n.new("GeometryNodeMeshCube")
    cube.location = (40, -120)
    half_thickness = n.new("ShaderNodeMath")
    half_thickness.operation = "MULTIPLY"
    half_thickness.inputs[1].default_value = 0.5
    half_thickness.location = (-370, -240)
    top_offset = n.new("ShaderNodeMath")
    top_offset.operation = "SUBTRACT"
    top_offset.location = (-160, -240)
    tread_translation = n.new("ShaderNodeCombineXYZ")
    tread_translation.location = (40, -250)
    transform = n.new("GeometryNodeTransform")
    transform.location = (240, -100)
    instances = n.new("GeometryNodeInstanceOnPoints")
    instances.location = (80, 180)
    realize = n.new("GeometryNodeRealizeInstances")
    realize.location = (300, 180)

    l.new(group_in.outputs["Step Count"], points.inputs["Count"])
    l.new(group_in.outputs["Run"], offset.inputs["Y"])
    l.new(group_in.outputs["Rise"], offset.inputs["Z"])
    l.new(offset.outputs["Vector"], points.inputs["Offset"])
    l.new(group_in.outputs["Width"], size.inputs["X"])
    l.new(group_in.outputs["Run"], size.inputs["Y"])
    l.new(group_in.outputs["Tread Thickness"], size.inputs["Z"])
    l.new(size.outputs["Vector"], cube.inputs["Size"])
    l.new(group_in.outputs["Tread Thickness"], half_thickness.inputs[0])
    l.new(group_in.outputs["Rise"], top_offset.inputs[0])
    l.new(half_thickness.outputs[0], top_offset.inputs[1])
    l.new(top_offset.outputs[0], tread_translation.inputs["Z"])
    l.new(cube.outputs["Mesh"], transform.inputs["Geometry"])
    l.new(tread_translation.outputs["Vector"], transform.inputs["Translation"])
    l.new(points.outputs["Mesh"], instances.inputs["Points"])
    l.new(transform.outputs["Geometry"], instances.inputs["Instance"])
    l.new(instances.outputs["Instances"], realize.inputs["Geometry"])
    l.new(realize.outputs["Geometry"], group_out.inputs["Geometry"])
    return group


def create_flight_object(name, start, direction, step_count, width, rise, run, thickness, collection):
    mesh = bpy.data.meshes.new(name + "_MESH")
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = start
    obj.rotation_euler[2] = math.atan2(direction.y, direction.x) - math.pi * 0.5
    modifier = obj.modifiers.new(MODIFIER_NAME, "NODES")
    modifier.node_group = ensure_stair_group()
    identifiers = {
        item.name: item.identifier
        for item in modifier.node_group.interface.items_tree
        if getattr(item, "in_out", "") == "INPUT"
    }
    values = {
        "Step Count": int(step_count), "Width": float(width), "Rise": float(rise),
        "Run": float(run), "Tread Thickness": float(thickness),
    }
    for label, value in values.items():
        getattr(modifier.properties.inputs, identifiers[label]).value = value
    obj.update_tag(refresh={"OBJECT", "DATA", "TIME"})
    obj["SP_GN_STAIR"] = True
    obj["SP_STEP_COUNT"] = int(step_count)
    return obj
