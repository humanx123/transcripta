"""Genera el icono de Transcripta: cuadro redondeado con degradado azul-violeta y ondas de audio."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

destino = Path(sys.argv[1])
destino.parent.mkdir(parents=True, exist_ok=True)
S = 512
fondo = Image.new("RGBA", (S, S))
a, b = (124, 156, 255), (176, 124, 255)
for y in range(S):  # degradado diagonal
    for x in range(0, S, 4):
        t = (x + y) / (2 * S)
        c = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)
        fondo.paste(c, (x, y, x + 4, y + 1))
mascara = Image.new("L", (S, S), 0)
ImageDraw.Draw(mascara).rounded_rectangle([16, 16, S - 16, S - 16], radius=112, fill=255)
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
img.paste(fondo, (0, 0), mascara)
d = ImageDraw.Draw(img)
alturas = [90, 170, 260, 330, 230, 150, 210, 120]
ancho, sep = 30, 18
x0 = (S - (len(alturas) * ancho + (len(alturas) - 1) * sep)) // 2
for i, h in enumerate(alturas):
    x = x0 + i * (ancho + sep)
    d.rounded_rectangle([x, S / 2 - h / 2, x + ancho, S / 2 + h / 2], radius=ancho // 2, fill=(255, 255, 255, 240))
img.save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((256, 256), Image.LANCZOS).save(destino.with_suffix(".png"))
print("icono:", destino)
