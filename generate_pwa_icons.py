
from PIL import Image, ImageDraw
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

SOURCE = BASE_DIR / "static" / "images" / "mascot-half.png"
OUTPUT_DIR = BASE_DIR / "static" / "icons"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Open the existing mascot.
mascot = Image.open(SOURCE).convert("RGBA")

# Create square app icons.
for size in (192, 512):
    background = Image.new("RGBA", (size, size), "#10213f")

    # Resize mascot while preserving its proportions.
    mascot_copy = mascot.copy()
    mascot_copy.thumbnail(
        (int(size * 0.82), int(size * 0.82)),
        Image.Resampling.LANCZOS
    )

    # Center the mascot.
    x = (size - mascot_copy.width) // 2
    y = (size - mascot_copy.height) // 2

    background.alpha_composite(mascot_copy, (x, y))

    # Save the PNG icon.
    background.save(OUTPUT_DIR / f"icon-{size}.png")

    print(f"Created icon-{size}.png")

print("Extrackash PWA icons created successfully!")
