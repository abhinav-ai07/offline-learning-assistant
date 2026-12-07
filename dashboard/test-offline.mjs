import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const origin = process.argv[2];
const browser = await chromium.launch({executablePath:process.env.ILA_TEST_BROWSER,headless:true});
try {
  const context = await browser.newContext();
  let page = await context.newPage();
  page.on("pageerror", e => console.error(e));
  page.setDefaultTimeout(12000);
  await page.goto(origin + "/student/login");
  await page.locator('[name="identifier"]').fill("S0");
  await page.locator('[name="password"]').fill("offline-test-pass");
  await page.getByRole("button",{name:"Sign in"}).click();
  await page.waitForURL("**/student/overview");
  await page.getByRole("button",{name:"Resume Lesson"}).click();
  await page.getByRole("button",{name:"Download for home"}).click();
  await page.getByText("Available in Downloaded lessons",{exact:true}).waitFor();
  assert.equal(await page.evaluate(()=>localStorage.getItem("ila.token")), null);
  await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.ready;
    if (reg.active?.state !== "activated") throw Error("Worker did not activate");
  });
  await page.close();
  await context.setOffline(true);
  page = await context.newPage();
  page.setDefaultTimeout(12000);
  await page.goto(origin + "/student/downloads");
  await page.getByRole("button",{name:"Linear equations"}).click();
  await page.getByText("Integers can be written as fractions.").waitFor();
  assert.equal(await page.getByRole("link",{name:"handout.pdf"}).count(),1);
  const pdf = await page.getByRole("link",{name:"handout.pdf"}).evaluate(async link =>
    (await (await fetch(link.href)).text()).slice(0, 5));
  assert.equal(pdf, "%PDF-");
  await page.getByRole("img",{name:"diagram.png"}).evaluate(img => img.decode());
  await page.locator("audio").evaluate(async audio => { await audio.play(); audio.pause(); });
  for (const field of await page.locator("fieldset").all()) await field.getByRole("radio").first().check();
  await page.getByRole("button",{name:"Save attempt"}).click();
  await page.getByLabel("Ask your teacher").fill("What is a fraction?");
  await page.getByRole("button",{name:"Save doubt"}).click();
  await page.getByText(/2 pending/).waitFor();
  await page.reload();
  await page.getByText(/2 pending/).waitFor();
  await context.setOffline(false);
  await page.getByText("Connected to school · 0 pending").waitFor({timeout:30000});
  await page.getByRole("button",{name:"Linear equations"}).click();
  const headers = {Authorization:process.env.ILA_FIXTURE_AUTH};
  const doubts = await (await context.request.get(origin + "/api/teacher/doubts",{headers})).json();
  assert.equal(doubts.length,1);
  const result = await context.request.post(origin + "/api/teacher/doubts/" + doubts[0].id + "/response",
    {headers,data:{action:"both",reply:"A fraction expresses a ratio."}});
  assert.ok(result.ok());
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await page.getByText("What is a fraction?",{exact:true}).first().waitFor({timeout:30000});
  await context.setOffline(true);
  await page.reload();
  await page.getByRole("button",{name:"Linear equations"}).click();
  await page.locator("summary").filter({hasText:"What is a fraction?"}).click();
  assert.match(await page.locator("details[open]").innerText(), /A fraction expresses a ratio\./);
} finally {await browser.close();}
