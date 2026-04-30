"""
Persian text normalization utilities for post-OCR processing.
"""

import re
import unicodedata


# Character mappings
ARABIC_YEH = "\u064A"          # ي
PERSIAN_YEH = "\u06CC"         # ی

ARABIC_KAF = "\u0643"          # ك
PERSIAN_KAF = "\u06A9"         # ک

TATWEEL = "\u0640"              # ـ (kashida / tatweel)

ZWNJ = "\u200C"                # Zero-width non-joiner (half-space)

# Arabic digits ٠١٢٣٤٥٦٧٨٩
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
# Persian digits ۰۱۲۳۴۵۶۷۸۹
PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"

ARABIC_TO_PERSIAN_DIGIT = str.maketrans(ARABIC_DIGITS, PERSIAN_DIGITS)


def normalize_persian(text: str) -> str:
    """
    Normalize Persian text after OCR extraction.

    Applies the following transformations:
      1. Arabic yeh (ي) to Persian yeh (ی)
      2. Arabic kaf (ك) to Persian kaf (ک)
      3. Remove tatweel / kashida (ـ)
      4. Normalize half-space (ZWNJ) -- collapse multiple, trim around spaces
      5. Clean multiple consecutive spaces
      6. Normalize Arabic digits to Persian digits
    """
    if not text:
        return text

    # 1. Arabic yeh -> Persian yeh
    text = text.replace(ARABIC_YEH, PERSIAN_YEH)

    # 2. Arabic kaf -> Persian kaf
    text = text.replace(ARABIC_KAF, PERSIAN_KAF)

    # 3. Remove tatweel
    text = text.replace(TATWEEL, "")

    # 4. Normalize half-space (ZWNJ)
    # Collapse multiple consecutive ZWNJs
    text = re.sub(f"{ZWNJ}+", ZWNJ, text)
    # Remove ZWNJ adjacent to regular spaces
    text = re.sub(f" {ZWNJ}", " ", text)
    text = re.sub(f"{ZWNJ} ", " ", text)

    # 5. Clean multiple spaces
    text = re.sub(r"[ \t]+", " ", text)

    # 6. Normalize Arabic digits to Persian digits
    text = text.translate(ARABIC_TO_PERSIAN_DIGIT)

    # Strip leading/trailing whitespace per line
    lines = text.splitlines()
    text = "\n".join(line.strip() for line in lines)

    return text
