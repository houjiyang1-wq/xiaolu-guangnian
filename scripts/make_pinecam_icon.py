from pathlib import Path

from PIL import Image, ImageDraw


OUTPUT = Path(__file__).resolve().parent.parent / "pinecam" / "app" / "icon.png"
SCALE = 4
SIZE = 256 * SCALE


def point(x, y):
    return (round(x * SCALE), round(y * SCALE))


def main() -> None:
    image = Image.new("RGBA", (SIZE, SIZE), (244, 238, 227, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (8 * SCALE, 8 * SCALE, 248 * SCALE, 248 * SCALE),
        radius=58 * SCALE,
        fill=(49, 88, 75, 255),
    )
    draw.ellipse(
        (35 * SCALE, 35 * SCALE, 221 * SCALE, 221 * SCALE),
        outline=(240, 217, 177, 255),
        width=2 * SCALE,
    )

    cream = (249, 241, 228, 255)
    gold = (240, 217, 177, 255)
    terra = (180, 91, 62, 255)

    draw.ellipse(
        (100 * SCALE, 100 * SCALE, 156 * SCALE, 174 * SCALE),
        fill=cream,
    )
    draw.polygon(
        [point(103, 113), point(86, 91), point(108, 100)],
        fill=cream,
    )
    draw.polygon(
        [point(153, 113), point(170, 91), point(148, 100)],
        fill=cream,
    )

    antler_width = 3 * SCALE
    antlers = [
        ((112, 106), (101, 83), (94, 62)),
        ((101, 83), (84, 78)),
        ((98, 73), (88, 68)),
        ((144, 106), (155, 83), (162, 62)),
        ((155, 83), (172, 78)),
        ((158, 73), (168, 68)),
    ]
    for points in antlers:
        draw.line([point(*item) for item in points], fill=gold, width=antler_width)

    draw.ellipse(
        (113 * SCALE, 133 * SCALE, 120 * SCALE, 140 * SCALE),
        fill=terra,
    )
    draw.ellipse(
        (136 * SCALE, 133 * SCALE, 143 * SCALE, 140 * SCALE),
        fill=terra,
    )
    draw.ellipse(
        (124 * SCALE, 150 * SCALE, 133 * SCALE, 158 * SCALE),
        fill=terra,
    )

    draw.ellipse((60 * SCALE, 63 * SCALE, 66 * SCALE, 69 * SCALE), fill=gold)
    draw.ellipse((190 * SCALE, 105 * SCALE, 195 * SCALE, 110 * SCALE), fill=gold)
    draw.ellipse((74 * SCALE, 166 * SCALE, 78 * SCALE, 170 * SCALE), fill=gold)

    image = image.resize((256, 256), Image.Resampling.LANCZOS)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
