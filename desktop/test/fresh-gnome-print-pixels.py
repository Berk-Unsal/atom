"""Read the actual Yaru native Print surface in one owned display frame."""
import json
from pathlib import Path
import subprocess
import tempfile
import time


def colored_regions(image, kind):
    if kind not in ("selection", "accept"): raise ValueError("Unknown native Print color region")
    def matches(red, green, blue):
        if kind == "selection":
            return red >= 180 and 40 <= green <= 160 and blue <= 100 and red - green >= 70 and green - blue >= 25
        return green >= 120 and red <= 100 and blue <= 100 and green - red >= 60 and green - blue >= 60
    width, _height = image.size
    remaining = {i for i, rgb in enumerate(image.getdata()) if matches(*rgb)}
    regions = []
    while remaining:
        seed = remaining.pop(); stack = [seed]; count = 0
        left = right = seed % width; top = bottom = seed // width
        while stack:
            index = stack.pop(); x, y = index % width, index // width; count += 1
            left, right = min(left, x), max(right, x); top, bottom = min(top, y), max(bottom, y)
            adjacent = [index - width, index + width]
            if x: adjacent.append(index - 1)
            if x + 1 < width: adjacent.append(index + 1)
            for candidate in adjacent:
                if candidate in remaining: remaining.remove(candidate); stack.append(candidate)
        w, h = right - left + 1, bottom - top + 1
        valid_size = 150 <= w <= 900 and 16 <= h <= 40 if kind == "selection" else 40 <= w <= 180 and 24 <= h <= 55
        if valid_size and count >= w * h * 0.6: regions.append((left, top, right + 1, bottom + 1))
    if len(regions) > 8: raise RuntimeError("Native Print has ambiguous colored surfaces")
    return regions


def native_band(words, buttons, selections, size, widgets):
    cancel = [word for word in words if widgets.normalized(word["text"]) == "cancel"]
    if len(cancel) != 1: raise RuntimeError(f"Native Print Cancel count: {len(cancel)}")
    cancel = cancel[0]; cx, cy = widgets.center(cancel)
    buttons = [box for box in buttons if box[0] > cx + 50 and box[1] <= cy <= box[3]]
    if len(buttons) != 1: raise RuntimeError(f"Native Print header control count: {len(buttons)}")
    button = buttons[0]
    selections = [box for box in selections if 0 < box[1] - button[3] <= 300 and box[0] >= cancel["left"] - 30 and box[2] <= button[2] + 30]
    if len(selections) != 1: raise RuntimeError(f"Native Print selected-row count: {len(selections)}")
    selection = selections[0]
    band = (max(0, min(int(cancel["left"]) - 25, selection[0] - 12)), max(0, min(int(cancel["top"]), button[1]) - 12),
            min(size[0], max(button[2], selection[2]) + 12), min(size[1], selection[3] + 16))
    return band, button, selection


def identify(words, button_words, queue_words, button, selection, widgets):
    matching = lambda rows, label: [word for word in rows if word["text"].strip().casefold() == label]
    cancel, accept, queue = matching(words, "cancel"), matching(button_words, "print"), matching(queue_words, "atomqualification")
    counts = {"cancel": len(cancel), "accept": len(accept), "selected_queue": len(queue)}
    if any(value != 1 for value in counts.values()): raise RuntimeError("Native Print label counts: " + json.dumps(counts, sort_keys=True))
    cancel, accept, queue = cancel[0], accept[0], queue[0]
    cx, cy = widgets.center(cancel); px, py = widgets.center(accept)
    if not (px > cx + 50 and abs(py - cy) <= max(12, cancel["height"])):
        raise RuntimeError("Native Print accept control is outside the Cancel row")
    inside = lambda word, box: box[0] <= word["left"] < word["left"] + word["width"] <= box[2] and box[1] <= word["top"] < word["top"] + word["height"] <= box[3]
    if not inside(accept, button) or not inside(queue, selection): raise RuntimeError("Native Print labels escaped observed colored regions")
    title = [word for word in matching(words, "print") if cx < widgets.center(word)[0] < button[0] and abs(widgets.center(word)[1] - cy) <= max(12, cancel["height"])]
    general = [word for word in matching(words, "general") if cy < word["top"] < queue["top"]]
    printer = [word for word in matching(words, "printer") if general and max(row["top"] for row in general) < word["top"] < queue["top"]]
    if len(title) != 1 or len(general) != 1 or len(printer) != 1:
        raise RuntimeError("Native Print title/tab/table counts: " + json.dumps({"title": len(title), "general": len(general), "printer": len(printer)}, sort_keys=True))
    result = {name: {key: word[key] for key in ("text", "left", "top", "width", "height")} for name, word in
              [("cancel", cancel), ("print", accept), ("queue", queue), ("title", title[0]), ("general", general[0]), ("printer", printer[0])]}
    result["queue"]["selection_region"] = selection; result["print"]["control_region"] = button
    return result


def inspect_pixels(file, scratch, deadline, widgets):
    from PIL import Image, ImageOps
    def ocr(png, mode, offset=(0, 0), scale=1):
        remaining = deadline - time.monotonic()
        if remaining <= 0: raise RuntimeError("Native Print observation deadline reached")
        try:
            text = subprocess.run(["tesseract", str(png), "stdout", "--psm", str(mode), "tsv"], capture_output=True,
                                  text=True, check=True, timeout=min(10, remaining)).stdout
        except subprocess.TimeoutExpired: raise RuntimeError("Native Print OCR observation timed out") from None
        return widgets.parse_words(text, offset=offset, scale=scale)
    image = Image.open(file).convert("RGB")
    if image.size != (1600, 1200): raise RuntimeError("Native Print requires the owned 1600x1200 display")
    words = ocr(file, 11)
    band, button, selection = native_band(words, colored_regions(image, "accept"), colored_regions(image, "selection"), image.size, widgets)
    # All crops are original pixels from this single frame. No synthetic text,
    # cross-frame label union, supplied native response or alternate dialog.
    with tempfile.TemporaryDirectory(prefix="native-print-ocr-", dir=scratch) as temporary:
        def read_region(box, name, mode, invert=False):
            crop = image.crop(box)
            if invert: crop = ImageOps.invert(ImageOps.grayscale(crop)).point(lambda value: 0 if value < 70 else 255)
            crop = crop.resize((crop.width * 3, crop.height * 3)); png = Path(temporary) / (name + ".png"); crop.save(png)
            return ocr(png, mode, box[:2], 3)
        return identify(read_region(band, "native-surface", 6), read_region(button, "accept", 7, True),
                        read_region(selection, "selected-queue", 7, True), button, selection, widgets)
