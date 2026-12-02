"""Hand-cut basalt and slate, with a single lit doorway on Ink Lantern Lane."""

import math
import random

import bpy

from finishes import COLORS, keys
from station import ANCHOR, grade


STREET = "B_lantern"
PAVING = "Мостовая · колотый камень и лотки"
SETTS = ("sett0", "sett1", "sett2", "sett3")


def _road_x(y):
    return .83 * math.sin(.23 * y + .18) + .40 * math.sin(.40 * y - .35) + .038 * y


def _top(x, y):
    # Coordinates here are transverse distance from the curved street axis and world Y.
    return grade(STREET, y) + .031 * math.cos(x * math.pi / 8) + .004 * math.sin(3*x + 2*y) - .005


def _reshape(obj, rng, anchors):
    mesh = obj.data
    count, remainder = divmod(len(mesh.vertices), 32)
    if remainder or len(mesh.polygons) != 25 * count:
        raise ValueError(f"Unknown sett construction in {obj.name}")

    # The existing cameras and the cast signal have surveyed floor contacts.
    # If an anchor hits a cap, preserve the height of that exact ray after dressing the edge.
    contacts = []
    for x, y in anchors:
        hit, point, _, face = obj.ray_cast((x, y, 5), (0, 0, -1), distance=12)
        if hit:
            contacts.append((x, y, point.z, face // 25))

    chipped = 0
    for stone in range(count):
        start = 32 * stone
        bottom = [mesh.vertices[start+j].co.copy() for j in range(8)]
        transverse = [v.x - _road_x(v.y) for v in bottom]
        left, right = min(transverse), max(transverse)
        front, back = min(v.y for v in bottom), max(v.y for v in bottom)
        cx, cy = (left+right)/2, (front+back)/2
        half_width, half_length = (right-left)/2, (back-front)/2

        # Axes of each corner break vary independently. One in four blocks lost a
        # piece of a corner; a long break still leaves at least half the short face.
        cuts = [[rng.uniform(.012, .042), rng.uniform(.010, .035)] for _ in range(4)]
        if rng.random() < .27:
            cuts[rng.randrange(4)] = [rng.uniform(.048, .089), rng.uniform(.037, .067)]
            chipped += 1
        a, b, c, d = cuts
        footprint = [(left+a[0], front), (right-b[0], front), (right, front+b[1]),
                     (right, back-c[1]), (right-c[0], back), (left+d[0], back),
                     (left, back-d[1]), (left, front+a[1])]
        abrasive_wear = rng.uniform(.003, .0075)
        shoulder = [abrasive_wear * rng.uniform(.65, 1.55) for _ in range(8)]
        # An isolated short nick widens the shoulder locally, keeping the running joints tight.
        if rng.random() < .33:
            shoulder[rng.randrange(8)] += rng.uniform(.004, .012)
        depth = [rng.uniform(.004, .013) for _ in range(8)]
        angle_x, angle_y = rng.uniform(-.003, .003), rng.uniform(-.003, .003)
        h = .001
        slope_x = (_top(cx+h, cy) - _top(cx-h, cy)) / (2*h) + angle_x
        slope_y = (_top(cx, cy+h) - _top(cx, cy-h)) / (2*h) + angle_y
        centre_z = _top(cx, cy)
        for ring in range(4):
            for j, (x, y) in enumerate(footprint):
                inset = (0., .001, shoulder[j]*.48, shoulder[j])[ring]
                px = x - (x-cx) * inset/half_width
                py = y - (y-cy) * inset/half_length
                cap = centre_z + (px-cx)*slope_x + (py-cy)*slope_y
                z = cap - (.090, depth[j]+.013, depth[j]*.43, 0.)[ring]
                mesh.vertices[start+8*ring+j].co = (_road_x(py)+px, py, z)
        # Most of the visible face is a single dressed plane; only the narrow shoulder rolls.
        for face in range(25):
            mesh.polygons[stone*25+face].use_smooth = 8 <= face < 24

    mesh.update()
    if contacts:
        bpy.context.view_layer.update()
        for x, y, original, index in contacts:
            hit, point, _, face = obj.ray_cast((x, y, 5), (0, 0, -1), distance=12)
            if not hit or face // 25 != index:
                raise ValueError(f"Lost floor contact on {obj.name} at {(x, y)}")
            adjustment = original - point.z
            for j in range(32):
                mesh.vertices[32*index+j].co.z += adjustment
        mesh.update()
    return count, chipped, len(contacts)


def _rock(material, index):
    # Build all four materials from continuous 3-D mineral fields. No UVs, image
    # edges or wall mortar lines can enter base colour, roughness or the normal.
    tree = material.node_tree
    tree.animation_data_clear()
    tree.nodes.clear()
    def node(kind, label, xy):
        item = tree.nodes.new(kind)
        item.label = label
        item.location = xy
        return item

    def noise(vector, frequency, detail, xy):
        item = node("ShaderNodeTexNoise", f"{frequency:g} / м", xy)
        item.inputs["Scale"].default_value = frequency
        item.inputs["Detail"].default_value = detail
        tree.links.new(vector, item.inputs["Vector"])
        return item.outputs["Fac"]

    def ramp(source, points, label, xy):
        item = node("ShaderNodeValToRGB", label, xy)
        elements = item.color_ramp.elements
        for j, (position, value) in enumerate(points):
            element = elements[j] if j < 2 else elements.new(position)
            element.position = position
            element.color = (value, value, value, 1)
        tree.links.new(source, item.inputs[0])
        return item.outputs[0]

    def multiply(first, second, fraction, label, xy):
        item = node("ShaderNodeMixRGB", label, xy)
        item.blend_type = "MULTIPLY"
        item.inputs[0].default_value = fraction
        tree.links.new(first, item.inputs[1])
        tree.links.new(second, item.inputs[2])
        return item.outputs[0]

    out = node("ShaderNodeOutputMaterial", "Камень мостовой", (1150, 250))
    bs = node("ShaderNodeBsdfPrincipled", "Колотая порода", (860, 260))
    tree.links.new(bs.outputs[0], out.inputs["Surface"])
    position = node("ShaderNodeNewGeometry", "Мировые метры", (-1100, 80)).outputs["Position"]
    mass = noise(position, 7.5+index*1.43, 4, (-820, 490))
    grain = noise(position, 134+index*11, 2.4, (-820, -150))
    damp = noise(position, 1.74+index*.11, 3, (-820, -450))
    mapping = node("ShaderNodeVectorMath", "Направление расслоения", (-840, 145))
    mapping.operation = "MULTIPLY"
    mapping.inputs[1].default_value = (.8+index*.22, 3.8-index*.35, 2.3)
    tree.links.new(position, mapping.inputs[0])
    seam = noise(mapping.outputs[0], 3.4+index*.33, 2.7, (-620, 120))
    fine_veins = ramp(seam, [(0,.80), (.480,.80), (.498,1), (.508,.83), (1,.80)],
                      "Разорванные тонкие жилки", (-390, 140))
    flakes = ramp(grain, [(.23,.64), (.60,.85), (.70,1)], "Зерно и вкрапления слюды", (-370,-90))
    mottling = ramp(mass, [(.19,.46), (.78,.95)], "Минеральные пятна", (-360,480))
    tint = node("ShaderNodeRGB", "Четыре состояния камня", (-330,740))
    variation = ((.67,.72,.74),(.82,.77,.71),(.66,.75,.72),(.68,.67,.78))[index]
    keys(tint.outputs[0], "default_value", [
        tuple(channel * gain for channel, gain in zip(color, variation))+(1,) for color in COLORS["road"]
    ])
    base = multiply(tint.outputs[0], mottling, .83, "Цвет породы", (0, 525))
    base = multiply(base, fine_veins, .82, "Жилки в слое", (195, 480))
    base = multiply(base, flakes, .66, "Кристаллы в сколе", (395, 440))
    tree.links.new(base, bs.inputs["Base Color"])

    rough = ramp(damp, [(.24,.41), (.48,.66), (.72,.84)], "Вода в порах", (-355,-425))
    scattering = multiply(rough, flakes, .38, "Матовая матрица и слюда", (50,-330))
    finish = node("ShaderNodeMath", "Шероховатость по состоянию", (325,-310))
    finish.operation = "MULTIPLY"
    tree.links.new(scattering, finish.inputs[0])
    keys(finish.inputs[1], "default_value", (1.,1.09,.96,.87))
    tree.links.new(finish.outputs[0], bs.inputs["Roughness"])
    relief = node("ShaderNodeBump", "Зернистый скол меньше миллиметра", (390,-105))
    relief.inputs["Strength"].default_value = .27
    relief.inputs["Distance"].default_value = .0008
    tree.links.new(grain, relief.inputs["Height"])
    tree.links.new(relief.outputs[0], bs.inputs["Normal"])
    material["paving_lithology"] = ("basalt","brown slate","green-grey basalt","blue slate")[index]


def _lighting(scene):
    lamps = [obj for obj in scene.objects if obj.type == "LIGHT"]
    doors = [obj for obj in lamps if obj.name.startswith("Тёплый порог")]
    # The front door beside the near right workshop is visible from the original street camera.
    key = min(doors, key=lambda obj: (obj.location.x-2.8)**2+(obj.location.y+1.3)**2)
    for obj in lamps:
        light = obj.data
        if obj == key:
            energy, color = 122, (1., .60, .30)
        elif obj in doors:
            energy, color = 7., (.94,.78,.61)
        elif obj.name.startswith("Огонь внутри"):
            energy, color = 8.5 if obj.location.z < 3.3 else 4.5, (1.,.71,.45)
        elif obj.name.startswith("Холодное небо"):
            energy, color = 330., (.68,.79,.91)
        elif obj.name.startswith("Рефлекс мокрого"):
            energy, color = 66., (.68,.77,.86)
        elif obj.name.startswith("Свет на выходе"):
            energy, color = 590., (.65,.79,.94)
        elif obj.name.startswith("Отражение от двора"):
            energy, color = 150., (.70,.81,.94)
        else:
            continue
        light.color = color
        keys(light, "energy", [energy*factor for factor in (.93,.81,1.06,.74)])

    # Keep the fibre/facing pattern already supplied by weather(). Soft emission
    # from every shop screen and shade would otherwise light the rails uniformly.
    for name, strength in (("paper",.51),("screen",.32)):
        tree = bpy.data.materials[name].node_tree
        socket = tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
        upstream = socket.links[0].from_socket if socket.is_linked else None
        mod = tree.nodes.new("ShaderNodeMath")
        mod.operation = "MULTIPLY"
        mod.label = "Внутренний свет в сумерках"
        mod.location = (0, -960)
        if upstream:
            tree.links.new(upstream, mod.inputs[0])
        else:
            mod.inputs[0].default_value = socket.default_value
        mod.inputs[1].default_value = strength
        tree.links.new(mod.outputs[0], socket)
    return key.name


def refine(scene, street):
    if street != STREET:
        return {}
    stones = bpy.data.collections[PAVING].objects
    anchors = [tuple(c.location[:2]) for c in scene.objects if c.type == "CAMERA"]
    anchors.append(ANCHOR[STREET])
    total = chipped = contacts = 0
    for index, name in enumerate(SETTS):
        obj = next(o for o in stones if o.type == "MESH" and o.data.materials[0].name == name)
        count, nicks, hits = _reshape(obj, random.Random(42781+index), anchors)
        total += count
        chipped += nicks
        contacts += hits
        _rock(obj.data.materials[0], index)
    entrance = _lighting(scene)
    bpy.context.view_layer.update()
    return {"fitted_setts": total, "broken_corners": chipped, "retained_floor_contacts": contacts,
            "stone_materials": list(SETTS), "lead_door_light": entrance}
