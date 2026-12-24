import { describe, expect, it } from "vitest";
import { LABELS } from "@/lib/format";

describe("result wording", () => {
  it("covers every label the backend can return", () => {
    for (const k of ["likely_authentic", "suspicious", "likely_manipulated", "inconclusive", "suspicious_indicators_detected", "no_strong_indicators_detected"]) expect(LABELS[k]).toBeDefined();
  });
  it("never claims a receipt or image is genuine/real/fake as a fact", () => {
    for (const v of Object.values(LABELS)) expect(v.text).not.toMatch(/genuine|\breal\b|\bfake\b|verified|proof/i);
  });
});
