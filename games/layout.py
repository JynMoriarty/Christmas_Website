import random
import secrets


# ==========================================
# CONFIGURATION DU CALENDRIER
# ==========================================

CALENDAR_WIDTH = 1200
CALENDAR_HEIGHT = 800

TOTAL_DOORS = 24

MIN_DOOR_WIDTH = 130
MIN_DOOR_HEIGHT = 130

LAYOUT_VERSION = 5


# ==========================================
# PALETTE SCANDINAVE VINTAGE
# ==========================================

CHRISTMAS_COLORS = (
    "#A02A28",  # Rouge carmin
    "#899F90",  # Vert sauge
    "#988447",  # Or moutarde
    "#313C41",  # Bleu ardoise
    "#FEF6F0",  # Crème ivoire
    # "#283F40",  # Vert pétrole
    # "#9B5036",  # Terracotta
    # "#CED0C4",  # Gris lin

    
)


# ==========================================
# DÉCORATIONS
# ==========================================
CHRISTMAS_DECORATIONS = (

    # Animaux
    "reindeer",
    "rabbit",
    "owl",
    "robin",
    "fox",
    "teddy_bear",

    # Nature
    "christmas_tree",
    "holly",
    "pine_branch",
    "mistletoe",
    "wreath",
    "winter_flowers",

    # Décorations
    "gift",
    "ornament",
    "star",
    "bell",
    "ribbon",
    "hanging_ornament",

    # Hiver
    "moon",
    "christmas_house",
    "candle",
    "mittens",
    "snowflake",
    "sleigh",

)

# ==========================================
# PALETTE DES ILLUSTRATIONS
# ==========================================

ILLUSTRATION_COLORS = (
    "#A02A28",  # Rouge carmin
    "#899F90",  # Vert sauge
    "#988447",  # Or moutarde
    "#313C41",  # Bleu ardoise
    "#FEF6F0",  # Crème ivoire
    "#283F40",  # Vert pétrole
    "#9B5036",  # Terracotta
    "#CED0C4",  # Gris lin
)


# ==========================================
# OUTILS GÉOMÉTRIQUES
# ==========================================

def polygon_center(points):

    return [
        round(sum(p[0] for p in points) / len(points), 2),
        round(sum(p[1] for p in points) / len(points), 2),
    ]


def polygon_area(points):

    area = 0

    for index in range(len(points)):

        x1, y1 = points[index]

        x2, y2 = points[
            (index + 1) % len(points)
        ]

        area += x1 * y2 - x2 * y1

    return abs(area) / 2


def rectangle_area(rectangle):

    return (
        rectangle["width"]
        * rectangle["height"]
    )


def can_split(rectangle):

    return (
        rectangle["width"] >= 2 * MIN_DOOR_WIDTH
        or rectangle["height"] >= 2 * MIN_DOOR_HEIGHT
    )


def rectangle_capacity(rectangle):
    return (
        (rectangle["width"] // MIN_DOOR_WIDTH)
        * (rectangle["height"] // MIN_DOOR_HEIGHT)
    )


# ==========================================
# DÉCOUPAGE D'UN RECTANGLE
# ==========================================

def split_rectangle(rectangle, rng, required_capacity=2):

    width = rectangle["width"]
    height = rectangle["height"]

    can_split_vertical = (
        width >= 2 * MIN_DOOR_WIDTH
    )

    can_split_horizontal = (
        height >= 2 * MIN_DOOR_HEIGHT
    )

    if not can_split_vertical and not can_split_horizontal:

        raise ValueError(
            "Ce rectangle ne peut plus être découpé."
        )

    if can_split_vertical and can_split_horizontal:

        vertical = (
            rng.random() < width / (width + height)
        )

    else:

        vertical = can_split_vertical

    if vertical:
        dimension, position = "width", "x"
        length, minimum = width, MIN_DOOR_WIDTH
        lanes = height // MIN_DOOR_HEIGHT
    else:
        dimension, position = "height", "y"
        length, minimum = height, MIN_DOOR_HEIGHT
        lanes = width // MIN_DOOR_WIDTH

    cut = round(length * rng.uniform(0.35, 0.65))
    cut = max(minimum, min(length - minimum, cut))
    capacity = (cut // minimum + (length - cut) // minimum) * lanes

    if capacity < required_capacity:
        # Une coupe sur un multiple du minimum conserve toute la capacité.
        lower = cut // minimum * minimum
        upper = lower + minimum
        if upper <= length - minimum and upper - cut < cut - lower:
            cut = upper
        else:
            cut = lower

    return [
        {**rectangle, dimension: cut},
        {
            **rectangle,
            position: rectangle[position] + cut,
            dimension: length - cut,
        },
    ]


# ==========================================
# GÉNÉRATION DE LA MOSAÏQUE
# ==========================================

def generate_rectangles(rng):

    rectangles = [

        {
            "x": 0,
            "y": 0,
            "width": CALENDAR_WIDTH,
            "height": CALENDAR_HEIGHT,
        }

    ]
    total_capacity = rectangle_capacity(rectangles[0])

    while len(rectangles) < TOTAL_DOORS:

        candidates = [

            index

            for index, rectangle in enumerate(rectangles)

            if can_split(rectangle)

        ]

        if not candidates:

            raise RuntimeError(
                "Impossible de générer les 24 portes."
            )

        candidates.sort(

            key=lambda index: rectangle_area(
                rectangles[index]
            ),

            reverse=True,

        )

        # Sélection parmi les trois plus grandes cases.
        index = rng.choice(candidates[:3])

        rectangle = rectangles.pop(index)
        total_capacity -= rectangle_capacity(rectangle)
        children = split_rectangle(
            rectangle,
            rng,
            required_capacity=TOTAL_DOORS - total_capacity,
        )
        rectangles.extend(children)
        total_capacity += sum(rectangle_capacity(child) for child in children)

    return sorted(

        rectangles,

        key=lambda rectangle: (
            rectangle["y"],
            rectangle["x"],
        ),

    )


# ==========================================
# GÉNÉRATION DU CALENDRIER COMPLET
# ==========================================

def generate_calendar_layout(seed=None):

    if seed is None:

        seed = secrets.randbits(32)

    rng = random.Random(seed)

    rectangles = generate_rectangles(rng)

    day_numbers = list(
        range(1, TOTAL_DOORS + 1)
    )

    rng.shuffle(day_numbers)

    decorations = list(CHRISTMAS_DECORATIONS)

    rng.shuffle(decorations)

    colors = [

        CHRISTMAS_COLORS[
            index % len(CHRISTMAS_COLORS)
        ]

        for index in range(TOTAL_DOORS)

    ]

    rng.shuffle(colors)

    doors = []

    for index, rectangle in enumerate(rectangles):

        x = rectangle["x"]
        y = rectangle["y"]

        width = rectangle["width"]
        height = rectangle["height"]

        points = [

            [x, y],

            [x + width, y],

            [x + width, y + height],

            [x, y + height],

        ]

        doors.append({

            "day_number": day_numbers[index],

            "points": points,

            "center": polygon_center(points),

            "x": x,

            "y": y,

            "width": width,

            "height": height,

            "color": colors[index],

            "decoration": decorations[index],
           

        })

    return {

        "version": LAYOUT_VERSION,

        "seed": seed,

        "width": CALENDAR_WIDTH,

        "height": CALENDAR_HEIGHT,

        "doors": doors,

    }
