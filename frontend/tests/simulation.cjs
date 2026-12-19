const { chromium } = require("playwright-core");

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.AEGIS_BROWSER || "/usr/bin/google-chrome",
    headless: true,
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto(process.env.AEGIS_TEST_URL || "http://127.0.0.1:5173");
    await page.getByText("SNOOP DOGS", { exact: true }).waitFor();

    await page.getByLabel("Retain redacted findings in Case Memory").check();
    await page.getByLabel("Content to inspect").fill("Caller asked me to share my OTP now.");
    await page.getByRole("button", { name: "Investigate locally" }).click();
    await page.getByText("Local analysis found", { exact: false }).waitFor();
    await page.getByText("Local detection finished.", { exact: true }).waitFor();
    await page.getByRole("button", { name: "Case Memory" }).click();
    await page.getByRole("heading", { name: "Case Memory", exact: true }).waitFor();
    await page.getByRole("button", { name: "Export redacted JSON" }).waitFor();
    await page.getByRole("button", { name: "Delete", exact: true }).click();

    await page.getByRole("button", { name: "Snoop Live" }).click();
    await page.getByRole("button", { name: "Grant consent" }).click();
    await page.getByLabel("Fictional message").fill("Share your OTP now.");
    await page.getByRole("button", { name: "Send" }).click();
    await page.getByText("The caller asked for a one-time credential.", { exact: false }).waitFor();

    await page.getByRole("button", { name: "Deep Sniff" }).click();
    await page.getByRole("button", { name: "URL" }).click();
    await page.getByLabel("Destination URL").fill("http://192.168.1.8/login");
    await page.getByRole("button", { name: "Analyze safely" }).click();
    await page.getByText("The URL targets a private or loopback network address.", { exact: false }).waitFor();

    await page.getByRole("button", { name: "Public Signals" }).click();
    await page.getByRole("heading", { name: "Threat Intelligence", exact: true }).waitFor();
    await page.getByRole("button", { name: "Case Memory" }).click();
    await page.getByRole("heading", { name: "Case Memory", exact: true }).waitFor();
    await page.getByRole("button", { name: "Agent Activity" }).click();
    await page.getByRole("heading", { name: "Analytics", exact: true }).waitFor();
    await page.getByRole("button", { name: "System Health" }).click();
    await page.getByRole("heading", { name: "System Health", exact: true }).waitFor();
    await page.getByRole("button", { name: "Settings" }).click();
    await page.getByRole("heading", { name: "Settings", exact: true }).waitFor();

    if (errors.length) throw Error(errors.join(", "));
    console.log("Browser verified SNOOP DOGS local investigation events, consented conversation, scanner, signals, vault, analytics and health pages.");
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
