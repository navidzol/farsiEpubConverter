import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Persian/Arabic digit characters for page number detection
_PERSIAN_DIGITS = set("\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
_ARABIC_DIGITS = set("0123456789")
_ALL_DIGITS = _PERSIAN_DIGITS | _ARABIC_DIGITS


@dataclass
class TextBlock:
    type: str  # "heading", "paragraph", "footnote", "caption", "page_number"
    text: str
    bbox: tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    reading_order: int
    font_size_estimate: float = 0.0


@dataclass
class PageLayout:
    page_number: int
    blocks: list[TextBlock] = field(default_factory=list)

    def get_text_in_reading_order(self) -> str:
        """Return all text blocks joined in reading order."""
        sorted_blocks = sorted(self.blocks, key=lambda b: b.reading_order)
        parts = []
        for block in sorted_blocks:
            if block.type == "heading":
                parts.append("\n\n" + block.text + "\n")
            elif block.type == "paragraph":
                parts.append(block.text)
            elif block.type == "footnote":
                parts.append("[" + block.text + "]")
            # Skip page_number blocks
        return "\n\n".join(parts)


def _group_words_into_lines(bbox_data: list[dict]) -> list[dict]:
    """
    Group word-level OCR results into lines based on y-coordinate proximity.

    Each item in bbox_data is expected to have keys:
        text, left, top, width, height, conf
    and optionally: block_num, par_num, line_num, word_num

    Returns a list of line dicts with keys:
        text, x1, y1, x2, y2, avg_conf, word_count, avg_word_height
    """
    if not bbox_data:
        return []

    # If line_num is available, group by (block_num, par_num, line_num)
    has_line_info = all("line_num" in w for w in bbox_data)

    if has_line_info:
        line_groups: dict[tuple, list[dict]] = {}
        for w in bbox_data:
            key = (
                w.get("block_num", 0),
                w.get("par_num", 0),
                w.get("line_num", 0),
            )
            line_groups.setdefault(key, []).append(w)
    else:
        # Group by y-coordinate proximity
        sorted_words = sorted(bbox_data, key=lambda w: w.get("top", 0))
        line_groups = {}
        line_idx = 0
        current_y = None
        threshold = 10  # pixels

        for w in sorted_words:
            w_top = w.get("top", 0)
            w_height = w.get("height", 20)
            if current_y is None or abs(w_top - current_y) > max(threshold, w_height * 0.5):
                line_idx += 1
                current_y = w_top
            line_groups.setdefault((0, 0, line_idx), []).append(w)

    lines = []
    for key in sorted(line_groups.keys()):
        words = line_groups[key]
        # Sort words by x position (left-to-right in image coordinates;
        # RTL reading order is handled later at block level)
        words.sort(key=lambda w: w.get("left", 0))

        x1 = min(w.get("left", 0) for w in words)
        y1 = min(w.get("top", 0) for w in words)
        x2 = max(w.get("left", 0) + w.get("width", 0) for w in words)
        y2 = max(w.get("top", 0) + w.get("height", 0) for w in words)

        confs = [w.get("conf", 0) for w in words if w.get("conf", 0) > 0]
        avg_conf = sum(confs) / len(confs) if confs else 0.0

        heights = [w.get("height", 0) for w in words]
        avg_word_height = sum(heights) / len(heights) if heights else 0.0

        # Join text: for RTL, reverse word order so right-most word comes first
        word_texts = [w.get("text", "") for w in words]
        text = " ".join(reversed(word_texts))

        lines.append({
            "text": text,
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "avg_conf": avg_conf,
            "word_count": len(words),
            "avg_word_height": avg_word_height,
            "block_num": key[0],
            "par_num": key[1],
        })

    return lines


def merge_lines_into_paragraphs(lines: list[dict]) -> list[dict]:
    """Merge consecutive lines that belong to the same paragraph."""
    if not lines:
        return []

    # Sort lines top-to-bottom
    sorted_lines = sorted(lines, key=lambda l: l["y1"])

    paragraphs = []
    current_para = {
        "text": sorted_lines[0]["text"],
        "x1": sorted_lines[0]["x1"],
        "y1": sorted_lines[0]["y1"],
        "x2": sorted_lines[0]["x2"],
        "y2": sorted_lines[0]["y2"],
        "avg_conf": sorted_lines[0]["avg_conf"],
        "word_count": sorted_lines[0]["word_count"],
        "avg_word_height": sorted_lines[0]["avg_word_height"],
        "line_count": 1,
        "total_conf": sorted_lines[0]["avg_conf"],
    }

    for line in sorted_lines[1:]:
        prev_y2 = current_para["y2"]
        line_y1 = line["y1"]
        line_height = line.get("avg_word_height", 20)

        # Gap between bottom of previous line and top of current line
        gap = line_y1 - prev_y2

        # Lines belong to same paragraph if:
        # 1. Small vertical gap (< 1.5x line height)
        # 2. Similar x-start position (within 20% of page width)
        x_diff = abs(line["x1"] - current_para["x1"])
        same_block = line.get("block_num") == current_para.get("block_num", -1)

        max_gap = line_height * 1.5 if line_height > 0 else 30
        x_threshold = max(50, (current_para["x2"] - current_para["x1"]) * 0.2)

        if gap < max_gap and (x_diff < x_threshold or same_block):
            # Merge into current paragraph
            current_para["text"] += " " + line["text"]
            current_para["x1"] = min(current_para["x1"], line["x1"])
            current_para["x2"] = max(current_para["x2"], line["x2"])
            current_para["y2"] = line["y2"]
            current_para["word_count"] += line["word_count"]
            current_para["line_count"] += 1
            current_para["total_conf"] += line["avg_conf"]
            current_para["avg_conf"] = (
                current_para["total_conf"] / current_para["line_count"]
            )
            # Keep average of word heights
            current_para["avg_word_height"] = (
                (current_para["avg_word_height"] * (current_para["line_count"] - 1)
                 + line["avg_word_height"])
                / current_para["line_count"]
            )
        else:
            # Start new paragraph
            paragraphs.append(current_para)
            current_para = {
                "text": line["text"],
                "x1": line["x1"],
                "y1": line["y1"],
                "x2": line["x2"],
                "y2": line["y2"],
                "avg_conf": line["avg_conf"],
                "word_count": line["word_count"],
                "avg_word_height": line["avg_word_height"],
                "line_count": 1,
                "total_conf": line["avg_conf"],
                "block_num": line.get("block_num", 0),
            }

    paragraphs.append(current_para)
    return paragraphs


def detect_headings(blocks: list[dict], avg_height: float) -> list[dict]:
    """Detect headings based on font size, position, and text length.

    Mutates blocks in-place by setting block["type"] = "heading" where applicable.
    Returns the same list.
    """
    heading_threshold = avg_height * 1.3

    for block in blocks:
        if block.get("type"):
            continue  # already classified

        block_height = block.get("avg_word_height", 0)
        text = block.get("text", "")
        text_len = len(text.strip())
        line_count = block.get("line_count", 1)

        is_heading = False

        # Large font size relative to average
        if block_height > heading_threshold and text_len < 100:
            is_heading = True

        # Short single-line block that is relatively large
        if line_count <= 2 and text_len < 80 and block_height > avg_height * 1.15:
            is_heading = True

        if is_heading:
            block["type"] = "heading"

    return blocks


def detect_page_numbers(blocks: list[dict], page_height: int) -> list[int]:
    """Detect page number blocks by position and content.

    Returns indices of blocks that are page numbers.
    """
    page_number_indices = []
    top_margin = page_height * 0.05
    bottom_margin = page_height * 0.95

    for i, block in enumerate(blocks):
        text = block.get("text", "").strip()
        y1 = block.get("y1", 0)
        y2 = block.get("y2", 0)

        # Page numbers are very short
        if len(text) > 5:
            continue

        # Must contain only digits (Arabic or Persian) and optional whitespace
        stripped = text.replace(" ", "")
        if not stripped:
            continue
        if not all(ch in _ALL_DIGITS for ch in stripped):
            continue

        # Must be near top or bottom margin
        if y1 < top_margin or y2 > bottom_margin:
            page_number_indices.append(i)

    return page_number_indices


def detect_footnotes(
    blocks: list[dict], page_height: int, avg_height: float
) -> list[int]:
    """Detect footnote blocks. Returns indices of footnote blocks."""
    footnote_indices = []
    bottom_zone = page_height * 0.80

    for i, block in enumerate(blocks):
        if block.get("type"):
            continue  # already classified

        y1 = block.get("y1", 0)
        block_height = block.get("avg_word_height", 0)

        # Footnotes are at the bottom of the page and have smaller font
        if y1 > bottom_zone and block_height < avg_height * 0.9:
            footnote_indices.append(i)

    return footnote_indices


def analyze_layout(
    bbox_data: list[dict], page_width: int, page_height: int, page_number: int = 0
) -> PageLayout:
    """
    Analyze OCR bounding box data to reconstruct page layout.

    Groups words into lines, lines into blocks, classifies blocks by type,
    and determines RTL reading order.

    Args:
        bbox_data: List of word-level OCR results with bbox coordinates.
                   Each dict should have: text, left, top, width, height, conf
                   and optionally: block_num, par_num, line_num, word_num
        page_width: Page width in pixels.
        page_height: Page height in pixels.
        page_number: Page number for the layout result.

    Returns:
        PageLayout with classified and ordered TextBlocks.
    """
    if not bbox_data:
        return PageLayout(page_number=page_number)

    # Filter out empty or whitespace-only words
    filtered = [w for w in bbox_data if w.get("text", "").strip()]
    if not filtered:
        return PageLayout(page_number=page_number)

    # Step 1: Group words into lines
    lines = _group_words_into_lines(filtered)

    # Step 2: Merge lines into paragraph blocks
    blocks = merge_lines_into_paragraphs(lines)

    # Compute average word height across all blocks
    heights = [b.get("avg_word_height", 0) for b in blocks if b.get("avg_word_height", 0) > 0]
    avg_height = sum(heights) / len(heights) if heights else 20.0

    # Step 3: Detect page numbers first (so we can exclude them)
    page_num_indices = detect_page_numbers(blocks, page_height)
    for idx in page_num_indices:
        blocks[idx]["type"] = "page_number"

    # Step 4: Detect headings
    detect_headings(blocks, avg_height)

    # Step 5: Detect footnotes
    footnote_indices = detect_footnotes(blocks, page_height, avg_height)
    for idx in footnote_indices:
        blocks[idx]["type"] = "footnote"

    # Step 6: Mark remaining blocks as paragraphs
    for block in blocks:
        if not block.get("type"):
            block["type"] = "paragraph"

    # Step 7: Determine reading order (RTL, top-to-bottom)
    # Sort by y-position first (top to bottom), then by x-position descending (right to left)
    indexed_blocks = list(enumerate(blocks))
    indexed_blocks.sort(key=lambda ib: (ib[1]["y1"], -ib[1]["x2"]))

    # Build TextBlock objects
    text_blocks = []
    for order, (_, block) in enumerate(indexed_blocks):
        tb = TextBlock(
            type=block["type"],
            text=block.get("text", ""),
            bbox=(block["x1"], block["y1"], block["x2"], block["y2"]),
            confidence=block.get("avg_conf", 0.0),
            reading_order=order,
            font_size_estimate=block.get("avg_word_height", 0.0),
        )
        text_blocks.append(tb)

    layout = PageLayout(page_number=page_number, blocks=text_blocks)
    logger.debug(
        "Page %d layout: %d blocks (%d headings, %d paragraphs, %d footnotes, %d page_numbers)",
        page_number,
        len(text_blocks),
        sum(1 for b in text_blocks if b.type == "heading"),
        sum(1 for b in text_blocks if b.type == "paragraph"),
        sum(1 for b in text_blocks if b.type == "footnote"),
        sum(1 for b in text_blocks if b.type == "page_number"),
    )
    return layout
