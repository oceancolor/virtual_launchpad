# 生成一块可平铺的苏格兰毛呢格纹（tartan）+ 斜纹织法，输出 PNG 并打印 base64。
# 只依赖 numpy + zlib（不依赖 PIL）。
import base64, struct, zlib, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- 配色（圣诞色） ------------------------------------------------
COL = {
    "pine":    (17, 54, 41),     # 墨绿
    "crimson": (124, 28, 40),    # 绛红
    "brown":   (52, 33, 22),     # 深棕
    "ginger":  (192, 134, 44),   # 姜黄
    "gold":    (214, 176, 92),   # 金色
    "silver":  (206, 216, 222),  # 银色
}

# ---- 一个完整循环（正中纹样 / sett），总经纱数 = 128 ---------------
SETT = [
    ("pine", 20), ("crimson", 18), ("pine", 4), ("gold", 2), ("brown", 10),
    ("crimson", 18), ("pine", 4), ("ginger", 2), ("brown", 10), ("gold", 2),
    ("silver", 2), ("pine", 14), ("ginger", 2), ("pine", 20),
]
threads = [c for c, n in SETT for _ in range(n)]
assert len(threads) == 128, len(threads)

S = 3            # 每根线 3px → 平铺块 384×384
N = len(threads)
W = H = N * S
rng = np.random.default_rng(20261224)

warp_col = np.array([COL[c] for c in threads], dtype=np.float64)  # [N,3]
weft_col = warp_col.copy()

img = np.zeros((H, W, 3), dtype=np.float64)

for py in range(H):
    ty = py // S
    ly = (py % S + 0.5) / S                      # 0..1 线程内的位置
    shade_y = 0.88 + 0.16 * np.sin(np.pi * ly)   # 线股中间略亮，边缘略暗
    for px in range(W):
        tx = px // S
        lx = (px % S + 0.5) / S
        shade_x = round((0.88 + 0.16 * np.sin(np.pi * lx)) * 16) / 16
        jit_x = 0.97 + 0.06 * (((tx * 37 + 11) % 17) / 16)   # 每根经纱的明暗微差
        # 2/2 斜纹：每过一根线，经纬交替的相位斜移一格
        if ((tx + ty) % 4) < 2:
            c = warp_col[tx] * (1.04 * shade_x * jit_x)
        else:
            jit_y = 0.97 + 0.06 * (((ty * 53 + 7) % 19) / 18)
            c = weft_col[ty] * (0.80 * shade_y * jit_y)
        img[py, px] = c

# 量化到 8 的倍数，压小文件
img = np.clip(img, 0, 255)
img = (np.round(img / 8) * 8).clip(0, 248).astype(np.uint8)


def write_png(path, arr):
    h, w, _ = arr.shape
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return len(png)


png_path = os.path.join(HERE, "tartan_tile.png")
size = write_png(png_path, img)
b64 = base64.b64encode(open(png_path, "rb").read()).decode()
open(os.path.join(HERE, "tartan_tile.b64"), "w").write(b64)
print("tile", W, "x", H, "png", size, "bytes | b64", len(b64), "chars")
print("mean rgb", img.reshape(-1, 3).mean(0).round(1))
