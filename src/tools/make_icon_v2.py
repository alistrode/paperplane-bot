"""生成绯红折纸风格的图标（纸飞机 / 折纸机器人两个方案）。

用法：python tools/make_icon_v2.py
输出 assets/paperplane_crimson.ico 与 assets/paperplane_robot.ico
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 1024
OUT = Path(__file__).resolve().parent.parent / "assets"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(size: int, top, bottom) -> Image.Image:
    img = Image.new("RGB", (1, size))
    for y in range(size):
        img.putpixel((0, y), lerp(top, bottom, y / (size - 1)))
    return img.resize((size, size))


def rounded_mask(size: int, radius_ratio: float = 0.23) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(size * radius_ratio), fill=255
    )
    return mask


def base_canvas() -> Image.Image:
    grad = vertical_gradient(S, (60, 12, 28), (18, 5, 11))
    canvas = grad.convert("RGBA")

    # 背景也是折纸：几块极淡的大三角折面
    facets = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fd = ImageDraw.Draw(facets)
    fd.polygon([(0, 0), (S * 0.74, 0), (0, S * 0.80)], fill=(126, 22, 50, 26))
    fd.polygon([(S, 0), (S, S * 0.64), (S * 0.56, 0)], fill=(8, 2, 5, 55))
    fd.polygon([(0, S), (S * 0.38, S), (0, S * 0.42)], fill=(168, 28, 60, 16))
    fd.line([(0, S * 0.80), (S * 0.74, 0)], fill=(255, 128, 156, 16), width=2)
    fd.line([(S * 0.56, 0), (S, S * 0.64)], fill=(255, 128, 156, 12), width=2)
    canvas = Image.alpha_composite(canvas, facets)

    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([S * 0.10, S * 0.02, S * 1.00, S * 0.98], fill=(196, 26, 66, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.15))
    canvas = Image.alpha_composite(canvas, glow)

    # 细颗粒纸感
    noise = Image.effect_noise((S, S), 16).convert("L")
    noise = Image.merge("RGBA", (noise, noise, noise, Image.new("L", (S, S), 20)))
    canvas = Image.alpha_composite(canvas, noise)

    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(canvas, (0, 0), rounded_mask(S))
    return out


def paper_texture(layer: Image.Image, strength: float = 0.16) -> Image.Image:
    noise = Image.effect_noise((S, S), 26).convert("L")
    noise_rgb = Image.merge("RGB", (noise, noise, noise))
    rgb = layer.convert("RGB")
    textured = Image.blend(rgb, ImageChops.multiply(rgb, noise_rgb), strength)
    textured = textured.convert("RGBA")
    textured.putalpha(layer.getchannel("A"))
    return textured


def polygon_layer(points, fill) -> Image.Image:
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if isinstance(fill, Image.Image):
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).polygon(points, fill=255)
        layer.paste(fill, (0, 0), mask)
    else:
        d.polygon(points, fill=fill)
    return layer


def paper_plane() -> Image.Image:
    def p(x, y):
        return (x * S / 256, y * S / 256)

    body = [p(40, 133), p(216, 46), p(140, 222)]
    fold = [p(40, 133), p(118, 152), p(140, 222)]

    shadow = polygon_layer([(x + 10, y + 16) for x, y in body], (0, 0, 0, 160))
    shadow = shadow.filter(ImageFilter.GaussianBlur(S * 0.025))

    light = vertical_gradient(S, (255, 126, 150), (198, 18, 56))
    dark = vertical_gradient(S, (168, 18, 48), (86, 5, 24))

    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer = Image.alpha_composite(layer, polygon_layer(body, light))
    layer = Image.alpha_composite(layer, polygon_layer(fold, dark))

    # 机头方向的高光折面，让纸张立起来
    sheen = polygon_layer([p(40, 133), p(216, 46), p(150, 96)], (255, 190, 204, 40))
    layer = Image.alpha_composite(layer, sheen)

    # 折痕与纸边高光
    d = ImageDraw.Draw(layer)
    d.line([p(118, 152), p(216, 46)], fill=(255, 200, 214, 210), width=int(S * 0.007))
    d.line([p(40, 133), p(216, 46)], fill=(255, 230, 236, 165), width=int(S * 0.0045))
    d.line([p(118, 152), p(140, 222)], fill=(255, 150, 176, 100), width=int(S * 0.0035))
    d.line([p(44, 137), p(116, 156)], fill=(255, 236, 240, 120), width=int(S * 0.003))

    layer = paper_texture(layer, 0.15)

    # 外轮廓
    outline = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(outline).polygon(body, outline=(255, 176, 194, 95), width=int(S * 0.005))
    layer = Image.alpha_composite(layer, outline)

    return shadow, layer


def robot() -> Image.Image:
    def p(x, y):
        return (x * S / 256, y * S / 256)

    head = [p(128, 44), p(206, 92), p(186, 196), p(128, 222), p(70, 196), p(50, 92)]
    cheek_r = [p(128, 44), p(206, 92), p(186, 196), p(128, 150)]
    cheek_l = [p(128, 44), p(128, 150), p(70, 196), p(50, 92)]
    chin = [p(128, 150), p(186, 196), p(128, 222), p(70, 196)]

    shadow = polygon_layer([(x + 8, y + 16) for x, y in head], (0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(S * 0.028))

    light = vertical_gradient(S, (255, 106, 132), (208, 22, 64))
    mid = vertical_gradient(S, (206, 26, 66), (140, 10, 40))
    dark = vertical_gradient(S, (128, 8, 32), (78, 4, 22))

    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer = Image.alpha_composite(layer, polygon_layer(head, light))
    layer = Image.alpha_composite(layer, polygon_layer(cheek_r, mid))
    layer = Image.alpha_composite(layer, polygon_layer(cheek_l, mid))
    layer = Image.alpha_composite(layer, polygon_layer(chin, dark))

    d = ImageDraw.Draw(layer)
    # 折纸折痕
    for a, b in ((p(128, 44), p(128, 150)), (p(128, 150), p(70, 196)), (p(128, 150), p(186, 196))):
        d.line([a, b], fill=(255, 198, 212, 170), width=int(S * 0.006))

    # 眼睛：暖白发光
    eyes = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ed = ImageDraw.Draw(eyes)
    for cx in (101, 155):
        ed.rounded_rectangle(
            [p(cx - 15, 109), p(cx + 15, 127)],
            radius=int(S * 0.014),
            fill=(255, 236, 214, 255),
        )
    glow = eyes.filter(ImageFilter.GaussianBlur(S * 0.012))
    layer = Image.alpha_composite(layer, glow)
    layer = Image.alpha_composite(layer, eyes)

    # 天线
    d.polygon([p(128, 44), p(140, 16), p(154, 40)], fill=(236, 44, 84, 255))
    d.polygon([p(128, 44), p(140, 16), p(128, 30)], fill=(150, 12, 40, 255))

    # 嘴：一道折纸切口
    d.line([p(110, 170), p(146, 170)], fill=(58, 3, 12, 210), width=int(S * 0.007))
    d.line([p(110, 170), p(146, 170)], fill=(255, 150, 172, 60), width=int(S * 0.002))

    layer = paper_texture(layer, 0.13)

    outline = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(outline).polygon(head, outline=(255, 180, 198, 80), width=int(S * 0.005))
    return shadow, Image.alpha_composite(layer, outline)


def compose(shadow: Image.Image, art: Image.Image) -> Image.Image:
    canvas = base_canvas()
    canvas = Image.alpha_composite(canvas, shadow)
    canvas = Image.alpha_composite(canvas, art)
    return canvas


def save_icon(canvas: Image.Image, name: str) -> None:
    preview = canvas.resize((256, 256), Image.LANCZOS)
    preview.save(OUT / f"{name}.png")
    canvas.save(OUT / f"{name}.ico", format="ICO",
                sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"written: {OUT / (name + '.ico')}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    shadow, art = paper_plane()
    plane = compose(shadow, art)
    save_icon(plane, "paperplane_crimson")

    shadow, art = robot()
    robo = compose(shadow, art)
    save_icon(robo, "paperplane_robot")

    sheet = Image.new("RGBA", (560, 280), (255, 255, 255, 255))
    sheet.alpha_composite(plane.resize((240, 240), Image.LANCZOS), (20, 20))
    sheet.alpha_composite(robo.resize((240, 240), Image.LANCZOS), (300, 20))
    sheet.save(OUT / "crimson_preview.png")
    print(f"written: {OUT / 'crimson_preview.png'}")


if __name__ == "__main__":
    main()
