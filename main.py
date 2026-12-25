import argparse
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR


def choose_board(image):
    """Let the user select the leaderboard area with the mouse."""
    print("\nSelect the leaderboard area:")
    print("- Drag a rectangle around the visible rows.")
    print("- Press ENTER or SPACE to confirm; ESC to cancel.\n")

    x, y, width, height = cv2.selectROI(
        "Select leaderboard - ENTER to confirm",
        image,
        showCrosshair=True,
        fromCenter=False,
    )
    cv2.destroyAllWindows()

    if width <= 0 or height <= 0:
        raise ValueError("No crop selected. Run the program again and select the board.")

    return image[int(y):int(y + height), int(x):int(x + width)]


def box_geometry(box):
    points = np.asarray(box, dtype=float)
    center_x = float(points[:, 0].mean())
    center_y = float(points[:, 1].mean())
    height = float(points[:, 1].max() - points[:, 1].min())
    return center_x, center_y, max(height, 1.0)


def group_into_rows(detections):
    """Group OCR detections by their vertical position."""
    if not detections:
        return []

    detections.sort(key=lambda item: item["cy"])
    median_height = float(np.median([item["height"] for item in detections]))
    tolerance = max(10.0, median_height * 1.35)

    rows = []
    for detection in detections:
        if not rows or abs(detection["cy"] - rows[-1]["center_y"]) > tolerance:
            rows.append({"center_y": detection["cy"], "items": [detection]})
        else:
            row = rows[-1]
            row["items"].append(detection)
            row["center_y"] = float(np.mean([item["cy"] for item in row["items"]]))

    for row in rows:
        row["items"].sort(key=lambda item: item["cx"])

    return rows


def digits_only(value):
    return re.sub(r"\D", "", value)


def parse_row(row, row_number, crop_width):
    items = row["items"]

    # Column positions are approximate. They work as a first pass for this board,
    # but the raw OCR output is also saved so mistakes can be checked.
    rank_candidates = []
    name_candidates = []
    brick_candidates = []

    for item in items:
        x_ratio = item["cx"] / crop_width
        text = item["text"].strip()
        digits = digits_only(text)

        if x_ratio < 0.22 and digits:
            try:
                rank_value = int(digits)
                if 1 <= rank_value <= 50:
                    rank_candidates.append((rank_value, item["score"]))
            except ValueError:
                pass

        if 0.18 <= x_ratio < 0.72:
            # Keep text containing letters; this avoids treating the rank/avatar
            # and most of the brick column as part of the username.
            if re.search(r"[A-Za-z]", text):
                name_candidates.append(item)

        if x_ratio >= 0.58 and len(digits) >= 4:
            brick_candidates.append((digits, item["score"], text))

    rank = None
    rank_confidence = None
    if rank_candidates:
        rank, rank_confidence = max(rank_candidates, key=lambda candidate: candidate[1])

    username = " ".join(item["text"].strip() for item in name_candidates).strip() or None
    username_confidence = (
        round(float(np.mean([item["score"] for item in name_candidates])), 3)
        if name_candidates else None
    )

    bricks = None
    bricks_confidence = None
    bricks_raw = None
    if brick_candidates:
        # Prefer the longest numeric reading, then the highest OCR confidence.
        best = max(brick_candidates, key=lambda candidate: (len(candidate[0]), candidate[1]))
        try:
            bricks = int(best[0])
            bricks_confidence = round(float(best[1]), 3)
            bricks_raw = best[2]
        except ValueError:
            pass

    raw_tokens = [
        {
            "text": item["text"],
            "confidence": round(float(item["score"]), 3),
            "x": round(item["cx"], 1),
            "y": round(item["cy"], 1),
        }
        for item in items
    ]

    needs_review = rank is None or username is None or bricks is None

    return {
        "visible_row": row_number,
        "rank": rank,
        "username": username,
        "bricks": bricks,
        "confidence": {
            "rank": round(float(rank_confidence), 3) if rank_confidence is not None else None,
            "username": username_confidence,
            "bricks": bricks_confidence,
        },
        "bricks_ocr_text": bricks_raw,
        "needs_review": needs_review,
        "raw_ocr": raw_tokens,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Read a Build a Tower with Friends leaderboard screenshot."
    )
    parser.add_argument("image", help="Path to the Roblox screenshot")
    parser.add_argument(
        "--output",
        default="ranking.json",
        help="Output JSON filename (default: ranking.json)",
    )
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.is_file():
        print(f"ERROR: Image not found: {image_path}")
        sys.exit(1)

    image = cv2.imread(str(image_path))
    if image is None:
        print("ERROR: Could not open this image. Try PNG or JPG.")
        sys.exit(1)

    try:
        board = choose_board(image)
    except ValueError as error:
        print(f"ERROR: {error}")
        sys.exit(1)

    # Upscaling can help OCR with the small lettering on the in-game board.
    scale = 2
    enlarged = cv2.resize(
        board, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
    )

    print("Loading OCR engine... (the first run may download its recognition model)")
    engine = RapidOCR()
    result, _elapsed = engine(enlarged)

    detections = []
    if result:
        for box, text, score in result:
            cx, cy, box_height = box_geometry(box)
            detections.append({
                "text": str(text),
                "score": float(score),
                "cx": cx / scale,
                "cy": cy / scale,
                "height": box_height / scale,
            })

    rows = group_into_rows(detections)
    entries = [
        parse_row(row, index + 1, board.shape[1])
        for index, row in enumerate(rows)
    ]

    output = {
        "game": "Build a Tower with Friends",
        "leaderboard": "All-time private-server towers",
        "source_image": image_path.name,
        "visible_rows_detected": len(entries),
        "entries": entries,
        "note": (
            "OCR is experimental. Check every username and brick value before "
            "treating this file as an accurate ranking."
        ),
    }

    output_path = Path(args.output)
    output_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nDone. Detected {len(entries)} visible row(s).")
    print(f"JSON saved to: {output_path.resolve()}")
    print("\nQuick review:")
    for entry in entries:
        print(
            f"Row {entry['visible_row']}: "
            f"rank={entry['rank']} | "
            f"user={entry['username']} | "
            f"bricks={entry['bricks']} | "
            f"review={entry['needs_review']}"
        )

    print("\nImportant: this first version processes one screenshot only.")
    print("It does not connect to Roblox or update the ranking automatically.")


if __name__ == "__main__":
    main()
