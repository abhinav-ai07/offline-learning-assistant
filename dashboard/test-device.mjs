import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const [origin] = process.argv.slice(2);
const browser = await chromium.launch({executablePath: process.env.ILA_TEST_BROWSER, headless: true});
try {
  const page = await browser.newPage();
  await page.goto(origin + "/device");
  await page.getByLabel("School ID").fill("student");
  await page.getByLabel("Password").fill("local-demo-password");
  await page.getByRole("button", {name: "Sign in", exact: true}).click();
  await page.getByLabel("Title or question").fill("Private algebra draft");
  await page.getByLabel("Notes or supporting material").fill("The roots are 2 and 3.");
  await page.getByRole("button", {name: "Save private draft"}).click();
  const entry = page.locator("article").filter({hasText:"Private algebra draft"});
  await entry.getByText("The roots are 2 and 3.").waitFor();
  await entry.getByRole("button", {name:"Edit draft"}).click();
  await page.getByLabel("Notes or supporting material").fill("Their sum is 5.");
  await page.getByRole("button", {name: "Save private draft"}).click();
  await entry.getByText("Their sum is 5.").waitFor();
  await page.reload();
  assert.equal(await entry.count(),1);
  await entry.getByText("Their sum is 5.").waitFor();
} finally {
  await browser.close();
}
