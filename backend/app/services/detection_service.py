from typing import Never
from app.core.exceptions import Problem
from app.detectors.registry import MODULES


def require_detector(modality: str) -> Never:
    if modality not in MODULES:
        raise Problem(404, "UNSUPPORTED_MODALITY", "Unknown detection module.")
    raise Problem(501, "DETECTOR_NOT_AVAILABLE",
                  f"The {modality} detection engine has not been implemented yet.",
                  modality=modality)
