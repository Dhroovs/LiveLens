import { expect, test } from "@playwright/test";

test("static replay makes no API calls and labels recorded inference", async ({
  page,
}) => {
  test.skip(
    !process.env.LIVELENS_TEST_STATIC,
    "Start the independent static build first.",
  );
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await page.goto("/#overview");
  await expect(page.getByText("Public replay", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Events observed", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Semantic explorer" }).click();
  await page.getByLabel("Search query").fill("solar");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /solar facility/i }).first(),
  ).toBeVisible();
  await page.getByRole("link", { name: "Lens AI" }).click();
  await expect(
    page.getByRole("heading", { name: "Recorded Copilot example" }),
  ).toBeVisible();
  await expect(
    page
      .locator(".answer")
      .getByText("Solar panels supplied 40 megawatts.", { exact: true }),
  ).toBeVisible();
  expect(
    requests.some((url) => new URL(url).pathname.startsWith("/api/")),
  ).toBe(false);
});
