"""Write three synthetic fixtures. Orientation 6 rotates 32x16 to 16x32."""
import sys
from pathlib import Path
from PIL import Image

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
image = Image.new("RGB", (32, 16), "navy")
# Lower left of the encoded image becomes top left after orientation.
image.putpixel((0, 15), (255, 0, 0))
image.putpixel((30, 2), (0, 255, 0))
exif = Image.Exif()
exif[274] = 6
image.save(out/"oriented.png", exif=exif)
Image.new("RGB", (18, 12), "white").save(out/"empty.jpg")
Image.new("RGB", (12, 12), "magenta").save(out/"failure.png")
