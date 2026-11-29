import { expect, test } from "./fixtures";

const NOTICE =
  "This is a U.S. Government information system. Unauthorized use is prohibited and may be monitored.";

test("login notice must be acknowledged before OIDC begin", async ({ page }) => {
  await page.route("**/v1/auth/login", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ notice: NOTICE, providers: ["google"] }),
    });
  });

  let beginSeen = false;
  await page.route("**/v1/auth/oidc/google/begin**", async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get("notice_acknowledged") === "true") {
      beginSeen = true;
      await route.fulfill({
        status: 200,
        contentType: "text/html",
        body: "<!doctype html><title>IdP</title><h1>IdP</h1>",
      });
      return;
    }
    await route.fulfill({ status: 302, headers: { Location: "/login?provider=google&redirect_to=/" } });
  });

  await page.goto("/login?provider=google&redirect_to=/");
  await expect(page.getByTestId("login-notice")).toHaveText(NOTICE, { timeout: 15_000 });

  await expect(page.getByRole("button", { name: "Continue to sign in" })).toBeDisabled();

  const box = page.getByRole("checkbox", { name: /acknowledge/i });
  await box.click();
  await expect(box).toBeChecked();
  const continueAfterAck = page.getByRole("link", { name: "Continue to sign in" });
  await expect(continueAfterAck).toBeVisible();
  await continueAfterAck.click();
  await expect(page.getByRole("heading", { name: "IdP" })).toBeVisible();
  expect(beginSeen).toBe(true);
});

test("login without notice goes straight to OIDC", async ({ page }) => {
  await page.route("**/v1/auth/login", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ notice: "", providers: ["google"] }),
    });
  });

  await page.route("**/v1/auth/oidc/google/begin**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "text/html",
      body: "<!doctype html><title>IdP</title><h1>IdP</h1>",
    });
  });

  await page.goto("/login?provider=google");
  const continueLink = page.getByRole("link", { name: "Continue to sign in" });
  await expect(continueLink).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("login-notice")).toHaveCount(0);
  await continueLink.click();
  await expect(page.getByRole("heading", { name: "IdP" })).toBeVisible();
});