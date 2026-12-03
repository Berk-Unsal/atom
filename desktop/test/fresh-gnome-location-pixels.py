"""Read the actual Yaru Select control in the same observed chooser header."""
import csv
import io
from pathlib import Path
import subprocess
import time


def normalized(text):
    return "".join(char for char in text.casefold() if char.isalpha())


def orange_regions(image):
    width = image.width
    pixels = {index for index, (red, green, blue) in enumerate(image.getdata())
              if red >= 180 and 40 <= green <= 160 and blue <= 100 and red - green >= 70 and green - blue >= 25}
    regions = []
    while pixels:
        seed = pixels.pop()
        stack = [seed]
        min_x = max_x = seed % width
        min_y = max_y = seed // width
        count = 0
        while stack:
            pixel = stack.pop()
            x, y = pixel % width, pixel // width
            count += 1
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            adjacent = [pixel - width, pixel + width]
            if x: adjacent.append(pixel - 1)
            if x + 1 < width: adjacent.append(pixel + 1)
            for candidate in adjacent:
                if candidate in pixels:
                    pixels.remove(candidate)
                    stack.append(candidate)
        box_width, box_height = max_x - min_x + 1, max_y - min_y + 1
        if 40 <= box_width <= 180 and 20 <= box_height <= 55 and count >= box_width * box_height * 0.6:
            regions.append((min_x, min_y, max_x + 1, max_y + 1))
    return regions


def header_band(words, title, size):
    cancels = [word for word in words if normalized(word["text"]) == "cancel"]
    if len(cancels) != 1:
        return None
    cancel = cancels[0]
    center_y = cancel["top"] + cancel["height"] / 2
    left = cancel["left"] + cancel["width"] + 40
    captions = {normalized(word["text"]) for word in words
                if abs(word["top"] + word["height"] / 2 - center_y) <= max(12, cancel["height"])
                and left < word["left"] < size[0]}
    required = {normalized(word) for word in title.split()} - {"atom"}
    if not required <= captions or not 0 <= left < size[0]:
        return None
    top, bottom = max(0, cancel["top"] - 20), min(size[1], cancel["top"] + cancel["height"] + 20)
    return (left, top, size[0], bottom) if 0 <= top < bottom <= size[1] else None


def title_band(words, title, header, select):
    required = {normalized(word) for word in title.split()} - {"atom"}
    anchors = []
    for label in required:
        matches = [word for word in words if normalized(word["text"]) == label and header[0] < word["left"] < header[2]
                   and header[1] <= word["top"] < word["top"] + word["height"] <= header[3]]
        if len(matches) != 1: return None
        anchors.extend(matches)
    return [max(header[0], min(word["left"] for word in anchors) - 6),
            max(header[1], select[1] + 4),
            min(header[2], max(word["left"] + word["width"] for word in anchors) + 6),
            min(header[3], select[3] - 4)]


def observe_header(png, title, deadline, labeler):
    def ocr(file, mode, tsv=False):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired("native header observation", 0)
        args = ["tesseract", str(file), "stdout", "--psm", str(mode)] + (["tsv"] if tsv else [])
        return subprocess.run(args, capture_output=True, text=True, check=True, timeout=min(3, remaining)).stdout
    try:
        raw = ocr(png, 11, tsv=True)
        words = [{"text": row["text"], **{key: int(row[key]) for key in ["left", "top", "width", "height"]}}
                 for row in csv.DictReader(io.StringIO(raw), delimiter="\t") if row.get("level") == "5" and row.get("text", "").strip()]
        labels = labeler(" ".join(word["text"] for word in words), title)
        observation = {"mode": 11, "labels": labels, "localized_header": True}
        # The full-frame model can omit the dotted brand in the actual title.
        # Use the other exact title words and unique Cancel only to locate
        # the header, then require the complete title from its own pixels.
        if not all(value for name, value in labels.items() if name not in ("select", "atom")):
            return observation
        from PIL import Image
        image = Image.open(png).convert("RGB")
        assert image.size == (1600, 1200)
        band = header_band(words, title, image.size)
        regions = orange_regions(image.crop(band)) if band else []
        observation["header_candidates"] = len(regions)
        labels["select"] = False
        if len(regions) == 1:
            left, top, right, bottom = regions[0]
            bounds = [band[0] + left, band[1] + top, band[0] + right, band[1] + bottom]
            crop = image.crop(bounds)
            target = Path(png).with_name("open-location-select.png")
            crop.resize((crop.width * 4, crop.height * 4)).save(target)
            labels["select"] = normalized(ocr(target, 7)) == "select"
            observation["select_bounds"] = bounds
            labels["atom"] = False
            caption_bounds = title_band(words, title, band, bounds)
            if caption_bounds is None: return observation
            caption = image.crop(caption_bounds)
            caption_target = Path(png).with_name("open-location-header.png")
            caption.resize((caption.width * 6, caption.height * 6)).save(caption_target)
            caption_labels = labeler(ocr(caption_target, 7), title)
            caption_labels["select"] = labels["select"]
            caption_labels["cancel"] = labels["cancel"]
            observation.update(labels=caption_labels, caption_bounds=caption_bounds, caption_mode=7)
        return observation
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
        return {"mode": 11, "ocr_error": type(error).__name__, "localized_header": True}
