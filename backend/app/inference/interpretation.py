"""One place that turns raw model outputs into user-facing categories and wording.

Labels are derived ONLY from thresholds that come from the model developer's files.
Scores are never presented as probabilities of authenticity."""

# Deepfake (Model 1)
LIKELY_AUTHENTIC = "likely_authentic"
SUSPICIOUS = "suspicious"
LIKELY_MANIPULATED = "likely_manipulated"
INCONCLUSIVE = "inconclusive"
# Receipt (Model 2) uses the developer's own three verdict strings
R_INDICATORS = "suspicious_indicators_detected"
R_NONE = "no_strong_indicators_detected"

LABELS = {LIKELY_AUTHENTIC, SUSPICIOUS, LIKELY_MANIPULATED, INCONCLUSIVE, R_INDICATORS, R_NONE}

DISCLAIMER = ("Ewunet AI provides AI-assisted authenticity assessments. Results are not absolute proof of "
              "authenticity or fraud. Users should seek independent verification for high-risk financial or legal decisions.")
RECEIPT_NOTE = ("This analysis looks for visual signs of editing in the image. It does not establish whether "
                "money was actually transferred. Confirm transactions directly with the bank or Telebirr.")
DEEPFAKE_NOTE = ("Manipulated content can evade detection and authentic content can be flagged incorrectly. "
                 "The model was trained on photos of people and is less reliable on other content, "
                 "heavily compressed images, and generators it has not seen.")
VIDEO_NOTE = ("Video results come from sampled frames only. A video that looks clean in the sampled frames "
              "can still contain manipulated moments.")

PLAIN = {
    LIKELY_AUTHENTIC: "No strong signs of manipulation were found.",
    SUSPICIOUS: "Some signs of manipulation were found, but the evidence is not strong.",
    LIKELY_MANIPULATED: "Strong signs of manipulation or AI generation were found.",
    INCONCLUSIVE: "The result is not clear enough to call either way.",
    R_INDICATORS: "Visual indicators of editing were found in this receipt image.",
    R_NONE: "No strong visual indicators of editing were found. This is not confirmation the receipt is genuine.",
}


def deepfake_label(score: float, th_balanced: float, th_strict: float) -> str:
    """th_balanced / th_strict are the bundle's `threshold_balanced` and `threshold_95real`.
    Below balanced -> authentic side; at/above strict (95% of real val images score below it) -> manipulated;
    in between -> suspicious. If strict < balanced the stricter of the two is used for the top band."""
    lo, hi = min(th_balanced, th_strict), max(th_balanced, th_strict)
    if score < lo:
        return LIKELY_AUTHENTIC
    if score >= hi:
        return LIKELY_MANIPULATED
    return SUSPICIOUS

# Fake type (Model 3): class names come from the model's config.json, in training order
FAKE_TYPES = ("face_swap", "partial", "full")
FAKE_TYPE_NOTE = ("The type of manipulation comes from a separate model that only guesses among three kinds "
                  "(face swap, partially edited, fully generated). It is a rough guide, not a finding.")
