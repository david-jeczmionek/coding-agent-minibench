def rle_encode(mask: list[list[int]]) -> dict:
    height = len(mask)
    width = len(mask[0]) if height else 0
    if any(len(row) != width for row in mask):
        raise ValueError("all rows must have the same length")
    counts, current, run = [], 0, 0
    for x in range(width):
        for y in range(height):
            pixel = mask[y][x]
            if pixel not in (0, 1) or isinstance(pixel, bool):
                raise ValueError(f"pixel ({y}, {x}) is not 0 or 1")
            if pixel == current:
                run += 1
            else:
                counts.append(run)
                current, run = pixel, 1
    if height * width:
        counts.append(run)
    return {"size": [height, width], "counts": counts}


def rle_decode(rle: dict) -> list[list[int]]:
    height, width = rle["size"]
    counts = rle["counts"]
    if any(c < 0 for c in counts):
        raise ValueError("negative run length")
    if sum(counts) != height * width:
        raise ValueError("counts do not add up to height * width")
    flat, value = [], 0
    for c in counts:
        flat.extend([value] * c)
        value = 1 - value
    return [[flat[x * height + y] for x in range(width)] for y in range(height)]
