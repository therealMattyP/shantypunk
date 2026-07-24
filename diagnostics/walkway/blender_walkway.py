"""
Procedural Walkway Generator for Blender 5.x

Inspired by the diagnosed Modo Walkway assembly:
  - editable path/skeleton geometry
  - plank replication with jitter and random omission
  - stringers and joists
  - independent left/right railings and handrails
  - endpoint supports
  - optional H/X braces and lateral supports
  - hidden construction collection and visible output collection

Usage inside Blender:
  1. Open Blender's Scripting workspace.
  2. Open and run this file.
  3. Edit the "Walkway_Path" curve or properties on "Walkway_Controller".
  4. Run the script again to rebuild the generated result.

Headless:
  blender --background --python blender_walkway.py

Optional save:
  blender --background --python blender_walkway.py -- --save "C:\\path\\walkway.blend"
"""

import argparse
import math
import random
import sys
from dataclasses import dataclass, fields

import bpy
from mathutils import Matrix, Vector


PREFIX = "Walkway_"
CONTROLLER_NAME = "Walkway_Controller"
PATH_NAME = "Walkway_Path"
START_NAME = "Walkway_Input_Start"
END_NAME = "Walkway_Input_End"
OUTPUT_COLLECTION = "Walkway_Output"
SKELETON_COLLECTION = "Walkway_Skeleton"


@dataclass
class WalkwaySettings:
    deck_width: float = 2.8575
    plank_length: float = 0.6096
    plank_thickness: float = 0.0508
    plank_gap: float = 0.025
    plank_chamfer: float = 0.004572
    plank_jitter_position: float = 0.012
    plank_jitter_rotation: float = math.radians(1.5)
    plank_delete_fraction: float = 0.0
    seed: int = 401

    joists: bool = True
    joist_spacing: float = 1.8288
    joist_width: float = 0.10
    joist_depth: float = 0.20

    center_stringer: bool = True
    side_stringers: bool = True
    stringer_width: float = 0.1524
    stringer_depth: float = 0.254
    stringer_inset: float = 0.32

    railing_left: bool = True
    railing_right: bool = True
    railing_height: float = 1.3716
    railing_post_size: float = 0.0762
    railing_spacing: float = 1.2192
    handrail_width: float = 0.0762
    handrail_thickness: float = 0.0381
    railing_jitter_rotation: float = math.radians(2.0)
    railing_delete_fraction: float = 0.0

    support_start: bool = True
    support_end: bool = True
    support_width: float = 0.3048
    support_depth: float = 0.3048
    support_drop: float = 3.6322

    h_braces: bool = False
    x_braces: bool = False
    lateral_support_left: bool = False
    lateral_support_right: bool = False
    lateral_count: int = 10

    path_resolution: int = 128


def get_or_create_collection(name, parent=None):
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(collection)
    return collection


def remove_generated_objects():
    for collection_name in (OUTPUT_COLLECTION, SKELETON_COLLECTION):
        collection = bpy.data.collections.get(collection_name)
        if collection:
            for obj in list(collection.objects):
                bpy.data.objects.remove(obj, do_unlink=True)


def link_only(obj, collection):
    for old_collection in list(obj.users_collection):
        old_collection.objects.unlink(obj)
    collection.objects.link(obj)


def get_controller(settings, skeleton_collection):
    controller = bpy.data.objects.get(CONTROLLER_NAME)
    if controller is None:
        controller = bpy.data.objects.new(CONTROLLER_NAME, None)
        skeleton_collection.objects.link(controller)
        controller.empty_display_type = "CUBE"
        controller.empty_display_size = 0.35

    for field in fields(settings):
        if field.name not in controller:
            controller[field.name] = getattr(settings, field.name)
        setattr(settings, field.name, type(getattr(settings, field.name))(controller[field.name]))

    return controller


def create_default_path(skeleton_collection):
    curve_data = bpy.data.curves.new(PATH_NAME, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 24
    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)
    positions = (
        Vector((-5.0, 0.0, 1.5)),
        Vector((-1.5, 0.5, 2.1)),
        Vector((2.0, -0.75, 2.8)),
        Vector((5.0, 0.0, 3.4)),
    )
    for point, position in zip(spline.bezier_points, positions):
        point.co = position
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"

    path = bpy.data.objects.new(PATH_NAME, curve_data)
    skeleton_collection.objects.link(path)
    path.show_in_front = True
    path.hide_render = True
    curve_data.bevel_depth = 0.012
    curve_data.bevel_resolution = 2
    return path


def get_path(skeleton_collection):
    path = bpy.data.objects.get(PATH_NAME)
    if path is None or path.type != "CURVE":
        path = create_default_path(skeleton_collection)
    elif path.name not in skeleton_collection.objects:
        link_only(path, skeleton_collection)
    path.hide_render = True
    return path


def bezier_point(p0, h0, h1, p1, t):
    u = 1.0 - t
    return (
        (u**3) * p0
        + 3.0 * (u**2) * t * h0
        + 3.0 * u * (t**2) * h1
        + (t**3) * p1
    )


def sample_curve(path_obj, resolution):
    points = []
    world = path_obj.matrix_world

    for spline in path_obj.data.splines:
        if spline.type == "BEZIER":
            bezier = spline.bezier_points
            segment_count = len(bezier) if spline.use_cyclic_u else len(bezier) - 1
            for index in range(segment_count):
                current = bezier[index]
                following = bezier[(index + 1) % len(bezier)]
                steps = max(4, math.ceil(resolution / max(1, segment_count)))
                for step in range(steps):
                    if points and step == 0:
                        continue
                    t = step / float(steps)
                    point = bezier_point(
                        current.co,
                        current.handle_right,
                        following.handle_left,
                        following.co,
                        t,
                    )
                    points.append(world @ point)
            points.append(world @ bezier[-1].co)
        elif spline.type == "POLY":
            points.extend(world @ Vector(point.co[:3]) for point in spline.points)

    if len(points) < 2:
        raise RuntimeError("Walkway_Path must contain at least two path points")
    return points


class ArcPath:
    def __init__(self, points):
        self.points = points
        self.lengths = [0.0]
        for a, b in zip(points, points[1:]):
            self.lengths.append(self.lengths[-1] + (b - a).length)
        self.total_length = self.lengths[-1]

    def evaluate(self, distance):
        distance = max(0.0, min(float(distance), self.total_length))
        for index in range(len(self.lengths) - 1):
            start_length = self.lengths[index]
            end_length = self.lengths[index + 1]
            if distance <= end_length or index == len(self.lengths) - 2:
                segment = self.points[index + 1] - self.points[index]
                segment_length = max(segment.length, 1e-8)
                tangent = segment.normalized()
                t = (distance - start_length) / segment_length
                position = self.points[index].lerp(self.points[index + 1], t)
                return position, tangent
        return self.points[-1], (self.points[-1] - self.points[-2]).normalized()


def frame_from_tangent(tangent):
    global_up = Vector((0.0, 0.0, 1.0))
    lateral = tangent.cross(global_up)
    if lateral.length < 1e-5:
        lateral = tangent.cross(Vector((0.0, 1.0, 0.0)))
    lateral.normalize()
    up = lateral.cross(tangent).normalized()
    rotation = Matrix((lateral, tangent, up)).transposed().to_quaternion()
    return lateral, up, rotation


def create_box(name, location, dimensions, rotation, collection, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=location,
        rotation=rotation.to_euler() if hasattr(rotation, "to_euler") else rotation,
    )
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_only(obj, collection)

    if bevel > 0.0:
        modifier = obj.modifiers.new("Walkway_Bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
    return obj


def create_curve_object(name, points, radius, collection, material=None):
    curve_data = bpy.data.curves.new(name, "CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 2
    curve_data.resolution_u = 12
    spline = curve_data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for spline_point, point in zip(spline.points, points):
        spline_point.co = (*point, 1.0)

    obj = bpy.data.objects.new(name, curve_data)
    collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj


def ensure_material(name, color, metallic=0.0, roughness=0.5):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.metallic = metallic
    material.roughness = roughness
    return material


def assign_material(obj, material):
    if obj.type == "MESH" and not obj.data.materials:
        obj.data.materials.append(material)


def distributed_distances(total_length, spacing, include_ends=True):
    spacing = max(spacing, 0.001)
    count = max(1, int(math.floor(total_length / spacing)))
    if include_ends:
        return [total_length * i / count for i in range(count + 1)]
    return [total_length * (i + 1) / (count + 1) for i in range(count)]


def build_walkway(settings):
    remove_generated_objects()
    output = get_or_create_collection(OUTPUT_COLLECTION)
    skeleton = get_or_create_collection(SKELETON_COLLECTION)
    skeleton.hide_render = True

    controller = get_controller(settings, skeleton)
    path_object = get_path(skeleton)
    path = ArcPath(sample_curve(path_object, settings.path_resolution))

    start_position, _ = path.evaluate(0.0)
    end_position, _ = path.evaluate(path.total_length)
    for name, position in ((START_NAME, start_position), (END_NAME, end_position)):
        empty = bpy.data.objects.get(name)
        if empty is None:
            empty = bpy.data.objects.new(name, None)
            skeleton.objects.link(empty)
        empty.location = position
        empty.empty_display_type = "SPHERE"
        empty.empty_display_size = 0.18

    wood = ensure_material("Walkway_Wood", (0.22, 0.075, 0.025), roughness=0.68)
    metal = ensure_material("Walkway_Metal", (0.08, 0.09, 0.10), metallic=0.65, roughness=0.28)
    skeleton_material = ensure_material("Walkway_Skeleton_Material", (0.04, 0.2, 0.8), roughness=0.4)
    if path_object.data.materials:
        path_object.data.materials[0] = skeleton_material
    else:
        path_object.data.materials.append(skeleton_material)

    rng = random.Random(settings.seed)
    deck_z = settings.plank_thickness * 0.5

    # Deck planks.
    plank_step = max(0.04, settings.plank_length + settings.plank_gap)
    for index, distance in enumerate(distributed_distances(path.total_length, plank_step)):
        if rng.random() < settings.plank_delete_fraction:
            continue
        position, tangent = path.evaluate(distance)
        lateral, up, rotation = frame_from_tangent(tangent)
        position += lateral * rng.uniform(
            -settings.plank_jitter_position, settings.plank_jitter_position
        )
        position += up * deck_z
        jitter = rng.uniform(-settings.plank_jitter_rotation, settings.plank_jitter_rotation)
        rotation = (rotation @ Matrix.Rotation(jitter, 4, "Z").to_quaternion())
        plank = create_box(
            f"{PREFIX}Plank_{index:03d}",
            position,
            (settings.deck_width, settings.plank_length, settings.plank_thickness),
            rotation,
            output,
            settings.plank_chamfer,
        )
        assign_material(plank, wood)

    # Stringers as swept curves below the deck.
    stringer_offsets = []
    if settings.side_stringers:
        side_offset = max(0.0, settings.deck_width * 0.5 - settings.stringer_inset)
        stringer_offsets.extend((-side_offset, side_offset))
    if settings.center_stringer:
        stringer_offsets.append(0.0)

    sample_distances = distributed_distances(path.total_length, max(0.12, path.total_length / 96.0))
    for index, offset in enumerate(stringer_offsets):
        curve_points = []
        for distance in sample_distances:
            position, tangent = path.evaluate(distance)
            lateral, up, _ = frame_from_tangent(tangent)
            curve_points.append(
                position
                + lateral * offset
                - up * (settings.stringer_depth * 0.5 + settings.plank_thickness)
            )
        stringer = create_curve_object(
            f"{PREFIX}Stringer_{index:02d}",
            curve_points,
            settings.stringer_width * 0.5,
            output,
            wood,
        )
        stringer["walkway_role"] = "stringer"

    # Joists.
    if settings.joists:
        for index, distance in enumerate(
            distributed_distances(path.total_length, settings.joist_spacing)
        ):
            position, tangent = path.evaluate(distance)
            _, up, rotation = frame_from_tangent(tangent)
            position -= up * (
                settings.plank_thickness + settings.joist_depth * 0.5
            )
            joist = create_box(
                f"{PREFIX}Joist_{index:03d}",
                position,
                (settings.deck_width, settings.joist_width, settings.joist_depth),
                rotation,
                output,
                settings.plank_chamfer,
            )
            assign_material(joist, wood)

    # Railings.
    for side_name, side_sign, enabled in (
        ("Left", -1.0, settings.railing_left),
        ("Right", 1.0, settings.railing_right),
    ):
        if not enabled:
            continue
        post_top_points = []
        distances = distributed_distances(path.total_length, settings.railing_spacing)
        for index, distance in enumerate(distances):
            if rng.random() < settings.railing_delete_fraction:
                continue
            position, tangent = path.evaluate(distance)
            lateral, up, rotation = frame_from_tangent(tangent)
            base = (
                position
                + lateral * side_sign * (settings.deck_width * 0.5)
                + up * (settings.railing_height * 0.5)
            )
            jitter = rng.uniform(
                -settings.railing_jitter_rotation,
                settings.railing_jitter_rotation,
            )
            rotation = rotation @ Matrix.Rotation(jitter, 4, "Y").to_quaternion()
            post = create_box(
                f"{PREFIX}Railing_{side_name}_Post_{index:03d}",
                base,
                (
                    settings.railing_post_size,
                    settings.railing_post_size,
                    settings.railing_height,
                ),
                rotation,
                output,
                settings.plank_chamfer,
            )
            assign_material(post, wood)
            post_top_points.append(
                position
                + lateral * side_sign * (settings.deck_width * 0.5)
                + up * settings.railing_height
            )

        if len(post_top_points) >= 2:
            create_curve_object(
                f"{PREFIX}Handrail_{side_name}",
                post_top_points,
                max(settings.handrail_width, settings.handrail_thickness) * 0.5,
                output,
                wood,
            )

    # Endpoint supports.
    for label, distance, enabled in (
        ("Start", 0.0, settings.support_start),
        ("End", path.total_length, settings.support_end),
    ):
        if not enabled:
            continue
        position, tangent = path.evaluate(distance)
        lateral, up, rotation = frame_from_tangent(tangent)
        for side_sign in (-1.0, 1.0):
            support_position = (
                position
                + lateral * side_sign * (settings.deck_width * 0.5 - settings.support_width)
                - up * (settings.support_drop * 0.5)
            )
            support = create_box(
                f"{PREFIX}Support_{label}_{'L' if side_sign < 0 else 'R'}",
                support_position,
                (
                    settings.support_width,
                    settings.support_depth,
                    settings.support_drop,
                ),
                rotation,
                output,
                settings.plank_chamfer,
            )
            assign_material(support, wood)

    # Optional braces at the endpoints.
    if settings.h_braces or settings.x_braces:
        for label, distance in (("Start", 0.0), ("End", path.total_length)):
            position, tangent = path.evaluate(distance)
            lateral, up, rotation = frame_from_tangent(tangent)
            if settings.h_braces:
                brace = create_box(
                    f"{PREFIX}HBrace_{label}",
                    position - up * settings.support_drop * 0.5,
                    (
                        settings.deck_width - settings.support_width,
                        settings.support_width * 0.45,
                        settings.support_width * 0.45,
                    ),
                    rotation,
                    output,
                    settings.plank_chamfer,
                )
                assign_material(brace, wood)

            if settings.x_braces:
                diagonal_length = math.sqrt(
                    (settings.deck_width - settings.support_width) ** 2
                    + (settings.support_drop * 0.75) ** 2
                )
                angle = math.atan2(
                    settings.support_drop * 0.75,
                    settings.deck_width - settings.support_width,
                )
                for sign in (-1.0, 1.0):
                    brace_rotation = (
                        rotation
                        @ Matrix.Rotation(sign * angle, 4, "Y").to_quaternion()
                    )
                    brace = create_box(
                        f"{PREFIX}XBrace_{label}_{'A' if sign < 0 else 'B'}",
                        position - up * settings.support_drop * 0.5,
                        (
                            diagonal_length,
                            settings.support_width * 0.30,
                            settings.support_width * 0.30,
                        ),
                        brace_rotation,
                        output,
                        settings.plank_chamfer,
                    )
                    assign_material(brace, wood)

    # Optional lateral supports distributed along the path.
    if settings.lateral_support_left or settings.lateral_support_right:
        lateral_distances = distributed_distances(
            path.total_length,
            path.total_length / max(1, settings.lateral_count - 1),
        )
        for index, distance in enumerate(lateral_distances):
            position, tangent = path.evaluate(distance)
            lateral, up, rotation = frame_from_tangent(tangent)
            for side_name, side_sign, enabled in (
                ("Left", -1.0, settings.lateral_support_left),
                ("Right", 1.0, settings.lateral_support_right),
            ):
                if not enabled:
                    continue
                brace = create_box(
                    f"{PREFIX}Lateral_{side_name}_{index:03d}",
                    position
                    + lateral * side_sign * (settings.deck_width * 0.65)
                    - up * 0.35,
                    (
                        settings.deck_width * 0.35,
                        settings.support_width * 0.35,
                        settings.support_width * 0.35,
                    ),
                    rotation,
                    output,
                    settings.plank_chamfer,
                )
                assign_material(brace, metal)

    controller["generated_object_count"] = len(output.objects)
    controller["path_length"] = path.total_length
    controller["generator_version"] = "1.0"

    print(
        "WALKWAY_GENERATED",
        f"objects={len(output.objects)}",
        f"path_length={path.total_length:.4f}",
    )
    return controller, path_object, output, skeleton


def parse_arguments():
    arguments = []
    if "--" in sys.argv:
        arguments = sys.argv[sys.argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--save", default="")
    return parser.parse_args(arguments)


def main():
    settings = WalkwaySettings()
    controller, path, output, skeleton = build_walkway(settings)
    bpy.context.view_layer.objects.active = controller
    controller.select_set(True)

    args = parse_arguments()
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=args.save)
        print("WALKWAY_SAVED", args.save)


if __name__ == "__main__":
    main()
