import { PROGRAM_171, expect, test } from "./fixtures";

test("requirements page lists coverage and filters by state", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/requirements`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Requirements");
  await expect(page.getByText("NIST SP 800-171 Revision 3").first()).toBeVisible();
  await page.getByRole("button", { name: /^gap /i }).click();
  await expect(page.locator("tbody tr").first()).toBeVisible();
});

test("tests page lists outcomes and triggers a test run", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/tests`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Tests");
  await expect(page.getByText("Privileged groups require phishing-resistant MFA")).toBeVisible();
  const row = page.locator("tbody tr", { hasText: "Privileged groups require phishing-resistant MFA" });
  await row.getByRole("button", { name: "Run" }).click();
  await expect(row.getByText("Queued")).toBeVisible();
});

test("evidence page evaluates validity against ?at", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/evidence?at=2026-09-01`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Evidence");
  await expect(page.getByRole("main").getByText("2026-09-01")).toBeVisible();
  await expect(page.getByText("Weekly log review, 2026-W43")).toBeVisible();
});

test("risks page renders 5x5 matrix and filters register by cell", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/risks`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Risks");
  await expect(page.getByLabel("Risk matrix")).toBeVisible();
  await expect(page.getByText("Restore from backup not recently tested")).toBeVisible();
  // Click cell (Likelihood 3, Impact 4) -> filters to the single risk at 3x4
  await page.getByRole("button", { name: /Likelihood 3 .*, Impact 4 .*: 1 risks/ }).click();
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.getByText("Restore from backup not recently tested")).toBeVisible();
  await page.getByRole("button", { name: /Clear cell/ }).click();
  await expect(page.locator("tbody tr")).toHaveCount(3);
});

test("exceptions, findings, and policies pages render fixture records", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/exceptions`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Exceptions");
  await expect(page.getByText("Encrypted backups")).toBeVisible();
  await expect(page.getByText("Priya Shah")).toBeVisible();

  await page.goto(`/programs/${PROGRAM_171}/findings`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Findings");
  await expect(page.getByText("Audit review records incomplete for October")).toBeVisible();

  await page.goto(`/programs/${PROGRAM_171}/policies`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Policies");
  await expect(page.getByText("Information Security Policy").first()).toBeVisible();
  await expect(page.getByText("Production Change Control Policy")).toBeVisible();
  await expect(page.getByText("Quarterly Access Certification Runbook")).toBeVisible();
});

test("systems and parties pages render org inventory and provider bundles", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/systems`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Systems");
  await expect(page.getByRole("heading", { level: 2, name: "Acme Platform" })).toBeVisible();
  await expect(page.getByText("Okta Workforce Identity Responsibility Matrix")).toBeVisible();
  await expect(page.getByText("AWS Shared Responsibility Matrix (us-east-1)")).toBeVisible();

  await page.goto(`/programs/${PROGRAM_171}/parties`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Parties");
  await expect(page.getByText("Compliance agent")).toBeVisible();
  await page.getByRole("button", { name: /^team /i }).click();
  await expect(page.locator("tbody tr")).toHaveCount(2);
});

test("library page previews a newer release, then pulls it", async ({ page, shot }) => {
  await page.goto(`/programs/${PROGRAM_171}/library`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Library");
  const pinned = page.getByRole("region", { name: "Pinned library revision" });
  await expect(pinned.getByText("v0.2.0", { exact: true })).toBeVisible();

  // The picker lists published releases and starts on the newest newer one.
  const picker = page.getByLabel("Library version");
  await expect(picker).toHaveValue("0.3.0");
  await expect(picker.locator("option")).toHaveText(["v0.3.0 (newer)", "v0.2.0 (current)", "v0.1.0"]);

  await page.getByRole("button", { name: "Preview changes" }).click();
  const preview = page.getByRole("region", { name: "Pull preview" });
  await expect(preview.getByRole("heading", { level: 2 })).toHaveText("v0.2.0v0.3.0");
  await expect(preview.getByText("IAM-03")).toBeVisible();
  await expect(preview.getByText("1 library object(s) removed in v0.3.0")).toBeVisible();
  await expect(preview.getByText("Renamed IDs your objects use")).toBeVisible();
  const templates = preview.getByRole("listitem").filter({ hasText: "mfa-enforcement" });
  await expect(templates).toContainText("Okta v1.4.0 · template mfa-enforcement stops working");
  await expect(templates).toContainText("was renamed control--ogrl-ac-05; update Okta to a release that uses it.");
  await expect(page).toHaveURL(/\?preview=job--/);
  await shot("library-pull-preview");

  await preview.getByRole("button", { name: "Pull v0.3.0" }).click();
  await expect(preview.getByText("Pull of v0.3.0 queued.")).toBeVisible();
});

test("renamed library IDs in use are listed and re-pointed", async ({ page, shot }) => {
  await page.goto(`/programs/${PROGRAM_171}/library`);
  const panel = page.getByRole("region", { name: "Renamed library IDs" });
  await expect(panel.getByText("control--ogrl-ia-01")).toBeVisible();
  await expect(panel.getByText("control--ogrl-ac-05")).toBeVisible();
  await expect(panel.getByText("2 objects · implementation, test")).toBeVisible();
  await shot("library-renamed-ids");
  await panel.getByRole("button", { name: "Re-point 2 objects" }).click();
  await expect(panel.getByText("Re-pointed 2 objects.")).toBeVisible();
});

test("previewing the pinned release reports no status changes", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/library`);
  await page.getByLabel("Library version").selectOption("0.2.0");
  await page.getByRole("button", { name: "Preview changes" }).click();
  const preview = page.getByRole("region", { name: "Pull preview" });
  await expect(preview.getByText("No control or requirement changes status in any program.")).toBeVisible();
  await preview.getByRole("link", { name: "Dismiss" }).click();
  await expect(page.getByRole("region", { name: "Pull preview" })).toHaveCount(0);
});

test("jobs page queues OSCAL render, Narrative SSP, and Git export", async ({ page }) => {
  await page.goto(`/programs/${PROGRAM_171}/jobs`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Jobs");
  await expect(page.getByText("job--0193-git-export")).toBeVisible();

  const actions = page.getByLabel("Exports and renders");
  await actions.getByRole("button", { name: "Render OSCAL 1.2.3" }).click();
  await actions.getByRole("button", { name: "Render Narrative SSP" }).click();
  await actions.getByRole("button", { name: "Run Git export" }).click();
  await expect(actions.getByText("Queued")).toHaveCount(3);
});
