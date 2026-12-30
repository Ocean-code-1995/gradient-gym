// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { HttpError } from "../../../api/client";
import { reviewMessage } from "../../compute/useJobReview";
import { ReviewWarning, creditsLabel } from "./Review";
afterEach(cleanup);
it("formats credits without implying an unavailable balance is zero", () => {
  expect(creditsLabel(14.095002)).toBe("$14.10 credits");
  expect(creditsLabel(null)).toBe("Credits unavailable");
});
it.each([
  "Install Docker for isolated evaluation",
  "Start Docker and run docker pull python:3.11-slim",
])("explains %s before retry", (detail) => {
  render(
    <ReviewWarning
      message={reviewMessage(new HttpError(400, JSON.stringify({ detail })))}
    />,
  );
  expect(screen.getByRole("alert").textContent).toContain("No job submitted");
  expect(screen.getByText("docker pull python:3.11-slim").tagName).toBe("CODE");
});
it("keeps unrelated preflight errors readable", () => {
  expect(reviewMessage(new HttpError(400, '{"detail":"Unavailable"}'))).toBe(
    "Unavailable",
  );
  expect(reviewMessage(new HttpError(503, "Offline"))).toBe("Offline");
});
