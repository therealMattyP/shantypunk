"""
Walkway Generator for Blender
==============================
Recreates the look of Modo's "Walkway" assembly: cross-planks laid over
2-3 long stringers/joists, optional support posts, per-plank position /
rotation / scale jitter, and per-plank material (color) variation.

Works two ways:
  1. Select a Curve object first and run the script -> the walkway follows
     the curve (handles slopes/turns).
  2. Nothing suitable selected -> falls back to a straight run of
     PATH_LENGTH meters along +Y.

Run it from Blender's Scripting tab (Alt+P / Run Script), or headless:
    blender --background --python blender_walkway_generator.py

All the "assembly parameters" live in the CONFIG block below - tweak
those the way you'd tweak the Modo assembly's item properties.
"""

import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# =====================================================================
# CONFIG
# =====================================================================

# ---- Path ----
USE_SELECTED_CURVE = True      # follow the active Curve object if there is one
PATH_LENGTH         = 6.0      # length of the straight fallback path (m)
PATH_WIDTH           = 1.2     # walkway width (m)

# ---- Planks (the cross boards you walk on) ----
PLANK_RUN            = 0.14    # plank size along the path direction
PLANK_GAP            = 0.012   # gap between planks
PLANK_THICKNESS       = 0.035
EDGE_OVERHANG        = 0.04    # planks overhang the outer joists by this much
POS_JITTER           = 0.006   # random offset along path / vertical
ROT_JITTER_YAW       = math.radians(1.2)
ROT_JITTER_ROLL      = math.radians(1.0)
SCALE_JITTER         = 0.025
BEVEL_AMOUNT         = 0.004   # edge rounding, 0 disables

# ---- Joists (stringers under the planks, run along the path) ----
ADD_JOISTS   = True
JOIST_COUNT  = 3        # 2 = edges only, 3 = + center rail
JOIST_WIDTH  = 0.09
JOIST_HEIGHT = 0.09
JOIST_INSET  = 0.08      # how far in from the plank edge the joists sit

# ---- Posts (optional boardwalk supports below the joists) ----
ADD_POSTS     = True
POST_SPACING  = 1.0
POST_SIZE     = 0.09
POST_DROP     = 0.6       # how far below the joists the posts extend

# ---- Misc ----
SEED            = 1
COLLECTION_NAME = "Walkway"

random.seed(SEED)

# =====================================================================
# HELPERS
# =====================================================================

def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    return coll


def get_path_samples(spacing):
    """Even arc-length samples (position, tangent) along the source curve,
    or a straight line if no curve is available/selected."""
    obj = bpy.context.active_object
    if USE_SELECTED_CURVE and obj and obj.type == 'CURVE':
        orig_selection = list(bpy.context.selected_objects)
        dup = obj.copy()
        dup.data = obj.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.data.resolution_u = 64
        bpy.ops.object.select_all(action='DESELECT')
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.convert(target='MESH')

        mesh = dup.data
        mesh.transform(dup.matrix_world)
        verts = [v.co.copy() for v in mesh.vertices]
        edges = [tuple(e.vertices) for e in mesh.edges]

        adj = {}
        for a, b in edges:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        endpoints = [i for i, n in adj.items() if len(n) == 1]
        start = endpoints[0] if endpoints else 0

        ordered = [start]
        visited = {start}
        cur = start
        while True:
            nxts = [n for n in adj.get(cur, []) if n not in visited]
            if not nxts:
                break
            nxt = nxts[0]
            ordered.append(nxt)
            visited.add(nxt)
            cur = nxt
        poly = [verts[i] for i in ordered]

        bpy.data.objects.remove(dup, do_unlink=True)
        bpy.data.meshes.remove(mesh)

        # restore original active/selection so the next call still finds the curve
        bpy.ops.object.select_all(action='DESELECT')
        for o in orig_selection:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obj

        total = 0.0
        cum = [0.0]
        for i in range(1, len(poly)):
            total += (poly[i] - poly[i - 1]).length
            cum.append(total)

        samples = []
        d = 0.0
        seg = 0
        while d <= total and len(poly) > 1:
            while seg < len(cum) - 2 and cum[seg + 1] < d:
                seg += 1
            seg_len = cum[seg + 1] - cum[seg]
            t = 0.0 if seg_len == 0 else (d - cum[seg]) / seg_len
            pos = poly[seg].lerp(poly[seg + 1], t)
            tan = (poly[seg + 1] - poly[seg]).normalized()
            samples.append((pos, tan))
            d += spacing
        return samples, total
    else:
        n = max(1, int(PATH_LENGTH / spacing))
        samples = [(Vector((0.0, i * spacing, 0.0)), Vector((0, 1, 0))) for i in range(n)]
        return samples, PATH_LENGTH


def frame_at(tangent):
    """Return (side, up) orthogonal to tangent, side = horizontal cross axis."""
    world_up = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(world_up)) > 0.999:
        world_up = Vector((1.0, 0.0, 0.0))
    side = tangent.cross(world_up).normalized()
    up = side.cross(tangent).normalized()
    return side, up


def add_box(bm, center, axis_x, axis_y, axis_z, size_x, size_y, size_z, material_index=0):
    """Add a box to bm, oriented by the given (unit) local axes, centered at `center`,
    spanning size_x/y/z along those axes (z measured from center - size_z/2 up)."""
    hx, hy = size_x / 2.0, size_y / 2.0
    verts_local = [
        Vector((-hx, -hy, 0)), Vector((hx, -hy, 0)),
        Vector((hx, hy, 0)), Vector((-hx, hy, 0)),
        Vector((-hx, -hy, size_z)), Vector((hx, -hy, size_z)),
        Vector((hx, hy, size_z)), Vector((-hx, hy, size_z)),
    ]
    verts = []
    for v in verts_local:
        world = center + axis_x * v.x + axis_y * v.y + axis_z * v.z
        verts.append(bm.verts.new(world))
    faces_idx = [
        (0, 1, 2, 3), (7, 6, 5, 4),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0),
    ]
    for fi in faces_idx:
        f = bm.faces.new([verts[i] for i in fi])
        f.material_index = material_index


def make_wood_material(name, base_color, roughness=0.55):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def new_object_from_bmesh(bm, name, collection):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


# =====================================================================
# BUILD
# =====================================================================

def build_planks(collection):
    plank_step = PLANK_RUN + PLANK_GAP
    samples, _ = get_path_samples(plank_step)

    wood_mats = [
        make_wood_material("Walkway_Wood_A", (0.24, 0.15, 0.09)),
        make_wood_material("Walkway_Wood_B", (0.30, 0.19, 0.11)),
        make_wood_material("Walkway_Wood_C", (0.19, 0.12, 0.07)),
    ]

    plank_span = PATH_WIDTH + 2 * EDGE_OVERHANG

    bm = bmesh.new()
    for pos, tangent in samples:
        side, up = frame_at(tangent)

        yaw = random.uniform(-ROT_JITTER_YAW, ROT_JITTER_YAW)
        roll = random.uniform(-ROT_JITTER_ROLL, ROT_JITTER_ROLL)
        scale = 1.0 + random.uniform(-SCALE_JITTER, SCALE_JITTER)

        # jitter the local frame: yaw around up, then roll around the yawed tangent
        yaw_mat = Matrix.Rotation(yaw, 3, up)
        tangent_j = yaw_mat @ tangent
        side_j = yaw_mat @ side

        roll_mat = Matrix.Rotation(roll, 3, tangent_j)
        up_j = roll_mat @ up
        side_j = roll_mat @ side_j

        # plank bottom sits on the joist top (= pos); only lift upward, never sink
        jitter_pos = (pos
                      + tangent_j * random.uniform(-POS_JITTER, POS_JITTER)
                      + up_j * random.uniform(0, POS_JITTER))

        mat_index = random.randrange(len(wood_mats))
        add_box(
            bm, jitter_pos,
            side_j, tangent_j, up_j,
            plank_span * scale, PLANK_RUN * scale, PLANK_THICKNESS * scale,
            material_index=mat_index,
        )

    if BEVEL_AMOUNT > 0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=BEVEL_AMOUNT, segments=1,
            affect='EDGES', clamp_overlap=True,
        )

    obj = new_object_from_bmesh(bm, "Walkway_Planks", collection)
    for m in wood_mats:
        obj.data.materials.append(m)
    return obj


def build_joists(collection):
    if not ADD_JOISTS:
        return None
    samples, total_len = get_path_samples(PATH_LENGTH if not USE_SELECTED_CURVE else 0.15)
    if not samples:
        return None

    joist_half_span = max(0.01, PATH_WIDTH / 2.0 - JOIST_INSET)
    if JOIST_COUNT <= 1:
        offsets = [0.0]
    else:
        offsets = [-joist_half_span + i * (2 * joist_half_span) / (JOIST_COUNT - 1)
                   for i in range(JOIST_COUNT)]

    mat = make_wood_material("Walkway_Wood_Joist", (0.16, 0.10, 0.06), roughness=0.6)

    bm = bmesh.new()
    if len(samples) > 1:
        seg_len = (samples[1][0] - samples[0][0]).length
    else:
        seg_len = total_len if total_len > 0 else PATH_LENGTH

    for offset in offsets:
        for pos, tangent in samples:
            side, up = frame_at(tangent)
            # box grows upward from its base to size_z; base = pos - JOIST_HEIGHT
            # puts the joist's TOP exactly at pos, so planks (based at pos) rest on it
            center = pos + side * offset - up * JOIST_HEIGHT
            add_box(bm, center, side, tangent, up,
                    JOIST_WIDTH, seg_len * 1.02, JOIST_HEIGHT, material_index=0)

    obj = new_object_from_bmesh(bm, "Walkway_Joists", collection)
    obj.data.materials.append(mat)
    return obj, offsets


def build_posts(collection, joist_offsets):
    if not ADD_POSTS:
        return None
    samples, _ = get_path_samples(POST_SPACING)
    mat = make_wood_material("Walkway_Wood_Post", (0.14, 0.09, 0.05), roughness=0.65)

    bm = bmesh.new()
    for pos, tangent in samples:
        side, up = frame_at(tangent)
        for offset in joist_offsets:
            # base sits POST_DROP below the joist's bottom (pos - JOIST_HEIGHT),
            # so the post's top meets the joist's underside exactly
            center = pos + side * offset - up * (JOIST_HEIGHT + POST_DROP)
            add_box(bm, center, side, tangent, up,
                    POST_SIZE, POST_SIZE, POST_DROP, material_index=0)

    obj = new_object_from_bmesh(bm, "Walkway_Posts", collection)
    obj.data.materials.append(mat)
    return obj


def main():
    collection = get_or_create_collection(COLLECTION_NAME)

    root = bpy.data.objects.new("Walkway_Root", None)
    collection.objects.link(root)

    planks = build_planks(collection)
    planks.parent = root

    joist_offsets = [0.0]
    if ADD_JOISTS:
        joists_obj, joist_offsets = build_joists(collection)
        joists_obj.parent = root

    if ADD_POSTS:
        posts = build_posts(collection, joist_offsets)
        if posts:
            posts.parent = root

    print("Walkway generated in collection:", COLLECTION_NAME)


if __name__ == "__main__":
    main()
