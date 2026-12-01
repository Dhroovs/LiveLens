import { expect, test } from "@playwright/test";

test("guest workspace with real API, topic drill-down, theme and citations", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "See beyond the signal." }),
  ).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/landing.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(
    page.getByRole("heading", { name: "Intelligence overview" }),
  ).toBeVisible();
  await expect(
    page.getByText("Events observed", { exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/overview.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Use dark theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: /clean energy/i }).click();
  await expect(
    page.getByRole("heading", { name: "Clean energy", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: /solar facility/i }).first(),
  ).toBeVisible();
  await page.getByLabel("Second topic").selectOption("Digital privacy");
  await expect(
    page.getByRole("heading", { name: "Compare topics" }),
  ).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/topics.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Semantic explorer" }).click();
  await page.getByLabel("Search query").fill("solar megawatts");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /solar facility/i }).first(),
  ).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/search.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Lens AI" }).click();
  await page
    .getByLabel("Question")
    .fill("How many megawatts did the solar facility reach?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Evidence citations" }),
  ).toBeVisible();
  await expect(page.locator(".evidence article").first()).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/copilot.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Reports" }).click();
  await page.getByRole("button", { name: "Generate report" }).click();
  await expect(
    page.getByRole("link", { name: "Open report JSON" }),
  ).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/report.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Pipeline" }).click();
  await expect(page.getByText("API ready", { exact: true })).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/pipeline.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Sources" }).click();
  await expect(page.getByText("97 events", { exact: true })).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/sources.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Model lab" }).click();
  await expect(page.getByRole("cell", { name: "0.707" })).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/model-lab.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Data quality" }).click();
  await expect(page.getByText("Timestamp pass rate")).toBeVisible();
  await page.screenshot({
    path: "../reports/phase5/quality.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});
test("mobile viewport and navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#overview");
  await expect(
    page.getByText("Events observed", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.screenshot({
    path: "../reports/phase5/mobile.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Event feed" }).click();
  await expect(
    page.getByRole("heading", { name: "Snapshot event feed" }),
  ).toBeVisible();
});
