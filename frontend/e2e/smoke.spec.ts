import { test, expect } from "@playwright/test";
// NOTE: the e2e database must be initialised first (alembic -c alembic_local.ini upgrade head with the same env vars).
const PW = "synthetic-e2e-password-1";

test("setup, sign in, add account, tax estimate", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("e2e");
  await page.getByLabel("Password").fill(PW);
  await page.getByRole("button", { name: /create account|sign in/i }).click();
  await expect(page.getByRole("heading", { name: "Net worth" })).toBeVisible();

  await page.getByRole("button", { name: "Accounts" }).click();
  await page.getByLabel("Name").fill("E2E Chequing");
  await page.getByRole("button", { name: "Add account" }).click();
  await expect(page.getByText("E2E Chequing (bank)")).toBeVisible();

  await page.getByRole("button", { name: "Tax Centre" }).click();
  await page.getByLabel(/Taxable income/).fill("100000");
  await page.getByRole("button", { name: "Estimate" }).click();
  await expect(page.getByText("14392.73")).toBeVisible();
});

test("wrong password shows an alert", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username").fill("e2e");
  await page.getByLabel("Password").fill("not-the-password-123");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("alert")).toBeVisible();
});
