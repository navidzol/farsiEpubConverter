import logging

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

PROFILES = {
    "auto": ["orient", "deskew", "denoise", "contrast"],
    "light": ["orient", "contrast"],
    "aggressive": [
        "orient",
        "deskew",
        "denoise",
        "contrast",
        "threshold",
        "border_removal",
    ],
    "book_scan": ["orient", "deskew", "denoise", "contrast", "border_removal"],
}


def pil_to_cv(image: Image.Image) -> np.ndarray:
    """Convert PIL Image to OpenCV BGR numpy array."""
    if image.mode == "RGBA":
        image = image.convert("RGB")
    elif image.mode == "L":
        # Grayscale: return single-channel array
        return np.array(image)
    elif image.mode != "RGB":
        image = image.convert("RGB")
    rgb = np.array(image)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    return bgr


def cv_to_pil(image: np.ndarray) -> Image.Image:
    """Convert OpenCV numpy array to PIL Image."""
    if len(image.shape) == 2:
        # Grayscale
        return Image.fromarray(image, mode="L")
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb, mode="RGB")


def deskew(image: np.ndarray) -> np.ndarray:
    """Deskew a document image using minAreaRect on text contours."""
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    # Threshold to find text regions
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)

    # Find all non-zero pixel coordinates
    coords = np.column_stack(np.where(binary > 0))
    if len(coords) < 10:
        # Not enough content to deskew
        return image

    # Get the minimum area rectangle enclosing all text pixels
    # coords are (row, col) but minAreaRect expects (x, y)
    rect = cv2.minAreaRect(coords[:, ::-1])
    angle = rect[-1]

    # Normalize angle: minAreaRect returns angles in [-90, 0)
    # We want small corrections only
    if angle < -45:
        angle = 90 + angle
    elif angle > 45:
        angle = angle - 90

    # Skip if angle is negligible
    if abs(angle) < 0.5:
        return image

    h, w = image.shape[:2]
    center = (w // 2, h // 2)
    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)

    # Compute new bounding dimensions to avoid cropping
    cos_val = abs(rotation_matrix[0, 0])
    sin_val = abs(rotation_matrix[0, 1])
    new_w = int(h * sin_val + w * cos_val)
    new_h = int(h * cos_val + w * sin_val)
    rotation_matrix[0, 2] += (new_w - w) / 2
    rotation_matrix[1, 2] += (new_h - h) / 2

    if len(image.shape) == 3:
        border_value = (255, 255, 255)
    else:
        border_value = 255

    rotated = cv2.warpAffine(
        image, rotation_matrix, (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border_value,
    )

    logger.debug("Deskewed by %.2f degrees", angle)
    return rotated


def denoise(image: np.ndarray) -> np.ndarray:
    """Apply Non-Local Means Denoising."""
    if len(image.shape) == 3 and image.shape[2] == 3:
        # Color image
        denoised = cv2.fastNlMeansDenoisingColored(
            image, None, h=10, hForColorComponents=10,
            templateWindowSize=7, searchWindowSize=21,
        )
    else:
        # Grayscale image
        denoised = cv2.fastNlMeansDenoising(
            image, None, h=10,
            templateWindowSize=7, searchWindowSize=21,
        )
    return denoised


def enhance_contrast(image: np.ndarray) -> np.ndarray:
    """Apply CLAHE contrast enhancement."""
    if len(image.shape) == 2:
        # Grayscale: apply CLAHE directly
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        return clahe.apply(image)

    # Color image: convert to LAB, apply CLAHE to L channel
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)

    lab_enhanced = cv2.merge([l_enhanced, a_channel, b_channel])
    result = cv2.cvtColor(lab_enhanced, cv2.COLOR_LAB2BGR)
    return result


def adaptive_threshold(image: np.ndarray) -> np.ndarray:
    """Apply adaptive thresholding for heavily degraded scans."""
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    # Apply Gaussian adaptive threshold
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, blockSize=11, C=2,
    )

    # Convert back to 3-channel so downstream steps work uniformly
    if len(image.shape) == 3:
        result = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    else:
        result = binary

    return result


def remove_borders(image: np.ndarray) -> np.ndarray:
    """Detect and remove dark borders/margins."""
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    # Threshold to find content (invert so content is white)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)

    # Find contours
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return image

    # Find the largest contour by area (should be the main content)
    largest = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(largest)

    # Validate that the detected region is large enough to be real content
    img_h, img_w = image.shape[:2]
    if w < img_w * 0.3 or h < img_h * 0.3:
        # Content region too small, probably noise; skip cropping
        return image

    # Add a small padding (2% of dimensions)
    pad_x = max(5, int(img_w * 0.02))
    pad_y = max(5, int(img_h * 0.02))

    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(img_w, x + w + pad_x)
    y2 = min(img_h, y + h + pad_y)

    cropped = image[y1:y2, x1:x2]
    logger.debug("Removed borders: cropped from %dx%d to %dx%d", img_w, img_h, x2 - x1, y2 - y1)
    return cropped


def detect_orientation(image: np.ndarray) -> int:
    """Detect page orientation. Returns rotation angle (0, 90, 180, 270)."""
    try:
        import pytesseract

        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        pil_img = Image.fromarray(gray)
        osd = pytesseract.image_to_osd(pil_img, output_type=pytesseract.Output.DICT)
        angle = osd.get("rotate", 0)

        if angle in (0, 90, 180, 270):
            logger.debug("Detected orientation: %d degrees", angle)
            return angle
        return 0
    except Exception as e:
        logger.debug("Orientation detection unavailable: %s", e)
        return 0


def orient_page(image: np.ndarray) -> np.ndarray:
    """Auto-orient the page based on detected orientation."""
    angle = detect_orientation(image)
    if angle == 0:
        return image

    if angle == 90:
        return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    elif angle == 180:
        return cv2.rotate(image, cv2.ROTATE_180)
    elif angle == 270:
        return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)

    return image


def preprocess_page(image: Image.Image, profile: str = "auto") -> Image.Image:
    """Run the full preprocessing pipeline on a page image."""
    steps = PROFILES.get(profile, PROFILES["auto"])
    cv_img = pil_to_cv(image)

    step_map = {
        "orient": orient_page,
        "deskew": deskew,
        "denoise": denoise,
        "contrast": enhance_contrast,
        "threshold": adaptive_threshold,
        "border_removal": remove_borders,
    }

    for step_name in steps:
        func = step_map.get(step_name)
        if func:
            try:
                cv_img = func(cv_img)
                logger.debug("Completed preprocess step: %s", step_name)
            except Exception as e:
                logger.warning("Preprocess step '%s' failed: %s", step_name, e)

    return cv_to_pil(cv_img)
