from app.schemas.detection import Finding
from .result_processor import signal_band


def explain(info, prediction, mode, low, high):
    def observation(kind, message, box=None):
        return Finding(finding_type=kind, description=message, severity="info", bounding_box=box)

    findings = [observation("decode", f"Decoded {info['format']} at {info['width']} × {info['height']} pixels and converted to RGB.")]
    limits = ["Experimental only. In an eight-portrait pilot, this model missed all four generated portraits at a 0.50 cutoff. A low score cannot establish authenticity.",
              "Scores are uncalibrated and the application thresholds are preliminary.",
              "Compression, editing and unfamiliar generators may change the result."]
    if mode == "facial":
        limits.append("Frontal face localization can miss small, obscured, poorly lit or angled faces and can give false detections.")
        count = prediction["faces_detected"]
        box = prediction["selected_face_bounding_box"]
        if not box:
            reason = "No face was detected." if not count else "The largest detected face was too small."
            findings.append(observation("localization", reason + " No face was scored."))
            return findings, limits
        findings.append(observation("localization", f"Found {count} candidate face region(s). Only the largest padded region was analyzed. The box is not evidence of alteration.", box))
        limits.append("The fake class includes synthetic and altered faces. The model cannot distinguish how a face was created.")
    else:
        limits[0] = "This model missed generated portraits and flagged genuine photos in local tests. Even extreme scores cannot establish image origin."
        findings.append(observation("region", "The entire oriented image was analyzed."))
    band = signal_band(prediction["synthetic_score"], mode)
    source = "facial manipulation" if mode == "facial" else "AI-generation"
    findings.append(observation("signal", f"{band} {source} signal"))
    findings.append(observation("threshold", f"Low at or below {low:g}, high at or above {high:g}. These bands describe the model output only."))
    return findings, limits
