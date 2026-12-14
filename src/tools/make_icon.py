"""生成桌面快捷方式图标（256px PNG + 多尺寸 ICO）。

用法（系统 Python 即可，不需要装进项目 venv）：
    python tools/make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
OUT = Path(__file__).resolve().parent.parent / "assets"


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # 圆角方形 + 竖向渐变底
    gradient = Image.new("RGB", (1, S))
    top, bottom = (64, 186, 250), (18, 105, 168)
    for y in range(S):
        gradient.putpixel((0, y), lerp(top, bottom, y / (S - 1)))
    gradient = gradient.resize((S, S))

    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, S - 1, S - 1], radius=int(S * 0.23), fill=255
    )
    img.paste(gradient, (0, 0), mask)

    draw = ImageDraw.Draw(img)

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * S / 256, y * S / 256)

    # 纸飞机主体：机头朝右上
    body = [p(40, 133), p(216, 48), p(140, 220)]
    draw.polygon(body, fill=(255, 255, 255, 255))

    # 折翼（左下方暗面），做出纸张折叠感
    fold = [p(40, 133), p(118, 152), p(140, 220)]
    draw.polygon(fold, fill=(186, 219, 243, 255))

    # 机身折痕
    draw.line([p(118, 152), p(216, 48)], fill=(148, 198, 234, 255), width=int(S * 0.010))

    # 轻微高光，避免纯白死板
    draw.line([p(48, 128), p(206, 56)], fill=(235, 247, 255, 255), width=int(S * 0.006))

    preview = img.resize((256, 256), Image.LANCZOS)
    preview.save(OUT / "paperplane.png")

    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    img.save(OUT / "paperplane.ico", format="ICO", sizes=sizes)
    print(f"written: {OUT / 'paperplane.png'}")
    print(f"written: {OUT / 'paperplane.ico'}")


if __name__ == "__main__":
    main()
