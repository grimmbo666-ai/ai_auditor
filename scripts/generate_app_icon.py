from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
ICO_PATH = ROOT / "windows" / "runner" / "resources" / "app_icon.ico"
PNG_PATH = ROOT / "assets" / "app_icon_256.png"


def generate_icon() -> None:
    size = 1024
    scale = size / 256

    def s(value: int) -> int:
        return int(round(value * scale))

    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    background = Image.new("RGBA", (size, size))
    pixels = background.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            if t < 0.55:
                k = t / 0.55
                c1 = (15, 23, 42)
                c2 = (8, 47, 73)
            else:
                k = (t - 0.55) / 0.45
                c1 = (8, 47, 73)
                c2 = (11, 17, 32)
            pixels[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3)) + (255,)

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=s(54), fill=255)
    image.alpha_composite(Image.composite(background, Image.new("RGBA", (size, size), (0, 0, 0, 0)), mask))

    draw = ImageDraw.Draw(image)
    draw.ellipse([s(154), s(14), s(242), s(102)], fill=(56, 189, 248, 34))
    draw.ellipse([s(14), s(168), s(90), s(244)], fill=(139, 92, 246, 31))

    # Stylized brand letter A.
    letter_a = [
        (s(75), s(202)),
        (s(124), s(50)),
        (s(158), s(50)),
        (s(207), s(202)),
        (s(173), s(202)),
        (s(163), s(168)),
        (s(116), s(168)),
        (s(106), s(202)),
    ]
    draw.polygon(letter_a, fill=(224, 242, 254, 255))
    draw.polygon([(s(123), s(142)), (s(155), s(142)), (s(139), s(87))], fill=(8, 47, 73, 255))
    draw.rounded_rectangle([s(120), s(142), s(160), s(168)], radius=s(5), fill=(8, 47, 73, 255))

    # Check mark with subtle shadow.
    check = [(s(93), s(161)), (s(121), s(189)), (s(182), s(117))]
    for width, color in [(s(26), (2, 6, 23, 80)), (s(16), (103, 232, 249, 255))]:
        draw.line(check, fill=color, width=width, joint="curve")
        radius = width // 2
        for x, y in check:
            draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)
    draw.line(check, fill=(8, 47, 73, 70), width=s(6), joint="curve")

    PNG_PATH.parent.mkdir(parents=True, exist_ok=True)
    preview = image.resize((256, 256), Image.Resampling.LANCZOS)
    preview.save(PNG_PATH)
    preview.save(
        ICO_PATH,
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated {ICO_PATH}")
    print(f"Generated {PNG_PATH}")


if __name__ == "__main__":
    generate_icon()
