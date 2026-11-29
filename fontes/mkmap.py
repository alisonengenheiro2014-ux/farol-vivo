import numpy as np, base64, io
from PIL import Image, ImageFilter
a = np.load("alpha.npy")            # 1024 x 576, screen-white alpha measured from the original
H, W = a.shape
yy = np.arange(H)[:, None] / H
a = a.copy()
a[yy[:, 0] < 0.50, :] = 0           # drop the BMW logo/text
a[yy[:, 0] < 0.625, :] = 0          # drop the BMW-specific headlight shapes, keep the glow below them
img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
img = img.filter(ImageFilter.GaussianBlur(7))   # remove road texture, keep the light shape
img = img.resize((144, 256), Image.LANCZOS)
al = np.asarray(img).astype(np.float32)
# soft fade-in at the top of the kept area instead of a hard cut
ys = np.arange(256)[:, None] / 256
al *= np.clip((ys - 0.615) / 0.03, 0, 1)
print("peak alpha", al.max() / 255)
rgba = np.zeros((256, 144, 4), np.uint8)
rgba[..., :3] = 255
rgba[..., 3] = np.clip(al, 0, 255).astype(np.uint8)
out = Image.fromarray(rgba, "RGBA")
out.save("lightmap.png", optimize=True)
buf = io.BytesIO(); out.save(buf, "PNG", optimize=True)
open("lightmap.b64", "w").write(base64.b64encode(buf.getvalue()).decode())
print("bytes", len(buf.getvalue()))
# preview over the off frame
off = Image.open("demo.jpg").convert("RGBA")
ov = out.resize(off.size, Image.BILINEAR)
Image.alpha_composite(off, ov).convert("RGB").save("map_preview.png")
