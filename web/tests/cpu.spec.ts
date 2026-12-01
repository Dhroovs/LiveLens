import { expect, test } from "@playwright/test";

test("opt-in CPU provider returns a cited answer", async ({ page }) => {
  test.skip(
    !process.env.LIVELENS_TEST_CPU,
    "Start the locally cached CPU provider against the Phase 4 fixture.",
  );
  test.setTimeout(75_000);
  await page.goto("/#copilot");
  await page
    .getByLabel("Question")
    .fill("How many megawatts did solar panels supply?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.locator(".answer")).toContainText("40 megawatts", {
    timeout: 65_000,
  });
  await expect(page.locator(".answer")).toContainText("SmolLM2");
  await expect(page.locator(".evidence article").first()).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/cpu-answer.png",
    fullPage: true,
  });
});
