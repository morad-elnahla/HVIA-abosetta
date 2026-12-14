import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
const showcase = process.env.ABO_TEST_MODE === "showcase";
const passwordFile = showcase
  ? "../private/showcase-password.txt"
  : "../private/local-password.txt";
async function signIn(page: Page) {
  await page.goto("/");
  await page.locator("[name=username]").fill("admin");
  await page
    .locator("[name=password]")
    .fill(readFileSync(passwordFile, "utf8").trim());
  await page.locator("form .btn").click();
  await expect(page.locator(".metric")).toHaveCount(4);
  if (showcase)
    expect(
      (await (await page.request.get("/api/views/quality")).json()).synthetic,
    ).toBe(true);
}
test("private login and logout", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("form")).toBeVisible();
  await page.locator("[name=username]").fill("admin");
  await page.locator("[name=password]").fill("invalid");
  await page.locator("form .btn").click();
  await expect(page.getByRole("alert")).toBeVisible();
  await signIn(page);
  await page.locator(".profile").click();
  await page.getByText("تسجيل الخروج").click();
  await expect(page.locator("form")).toBeVisible();
  expect((await page.request.get("/api/report")).status()).toBe(401);
});
test("RTL, dashboard filters, comparison, export and drilldowns", async ({
  page,
}) => {
  await signIn(page);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.locator(".railSwitch").click();
  await expect(page.locator("aside .logo span")).toBeHidden();
  await page.locator(".railSwitch").click();
  await page.locator(".metric").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator(".plot .recharts-surface").first().hover();
  await expect(page.locator(".tip")).toBeVisible();
  await page.locator(".legend button").click();
  await expect(page.locator(".legend button")).toHaveAttribute(
    "aria-pressed",
    "false",
  );
  await page.locator(".chartPanel .btn").click();
  await page.getByText("أسبوعي", { exact: true }).click();
  const count = page.locator(".metric .value").nth(1);
  const initial = await count.textContent();
  await page.locator(".dateBtn").click();
  await page.getByText("آخر 7 أيام", { exact: true }).click();
  await expect(count).not.toHaveText(initial!);
  const week = await count.textContent();
  const firstBranch = page.locator(".breakdown button").first();
  const branchTotal = await firstBranch.locator("b").textContent();
  await firstBranch.click();
  await expect(count).toHaveText(branchTotal!);
  await page.locator(".filterChip").click();
  await expect(count).toHaveText(week!);
  await page.locator(".export").click();
  const download = page.waitForEvent("download");
  await page.getByText("ملخص المبيعات CSV").click();
  expect((await download).suggestedFilename()).toMatch(/\.csv$/);
  await page.locator("button.productGrid").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator(".flush .link").first().click();
  await expect(page.locator(".tabs button").nth(1)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});
test("dashboard help, branch distribution and sales comparison", async ({
  page,
}) => {
  await signIn(page);
  await page.locator(".guideBtn").click();
  await expect(
    page.getByRole("dialog", { name: "دليل الاستخدام" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator(".donutPanel .btn").click();
  await page.locator(".options").getByText("المبيعات", { exact: true }).click();
  const total = await page.locator(".metric .value bdi").first().innerText();
  await expect(page.locator(".ringCentre strong")).toHaveText(total);
  const branch = page.locator(".breakdown button").first();
  await branch.focus();
  await expect(page.locator(".ringCentre small")).toHaveText(
    await branch.locator("bdi").innerText(),
  );
  await page.locator(".salesSummary").focus();
  await expect(page.locator(".ringCentre strong")).toHaveText(total);
  await page.locator(".dateBtn").click();
  await page.getByText("آخر 7 أيام", { exact: true }).click();
  await expect(page.locator(".metric .value bdi").first()).not.toHaveText(
    total,
  );
  const current = await page.locator(".metric .value bdi").first().innerText();
  await expect(page.locator(".periods bdi").first()).toContainText(current);
  const period = new URL(page.url()).searchParams.get("start");
  expect(period).toBeTruthy();
  await page.locator(".salesSummary").click();
  await expect(page.locator(".tabs button").nth(2)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(page.locator(".salesTrend .plot")).toBeVisible();
  expect(new URL(page.url()).searchParams.get("start")).toBe(period);
});
test.describe("touch navigation", () => {
  test.use({ hasTouch: true });
  test("phone and tablet drawers with motion preferences", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await signIn(page);
    const animation = (selector: string) =>
      page
        .locator(selector)
        .first()
        .evaluate((el) => getComputedStyle(el).animationName);
    expect(await animation(".salesTrend .plot")).not.toBe("none");
    await page.locator(".hamburger").tap();
    const drawer = page.locator(".drawer");
    await expect(drawer).toBeVisible();
    expect(await animation(".drawer")).not.toBe("none");
    await drawer.locator(".nav1 a").tap();
    await expect(drawer).toBeHidden();
    await expect(page.locator(".records")).toBeVisible();
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.locator(".hamburger").tap();
    await expect(drawer).toBeVisible();
    expect(await animation(".drawer")).toBe("none");
    await drawer.locator(".nav0 a").tap();
    await expect(
      page.locator(".salesTrend .plot .recharts-area-curve").first(),
    ).toBeVisible();
    for (const target of [
      ".metrics",
      ".spark",
      ".salesTrend .plot",
      ".meter i",
    ]) {
      expect(await animation(target)).toBe("none");
    }
  });
});
test("tables, navigation and persistent page refresh", async ({ page }) => {
  await signIn(page);
  for (const route of ["sales", "customers", "suppliers", "inventory"]) {
    await page.locator('aside a[href="/' + route + '"]').click();
    const row = page.locator("tbody button").first();
    await expect(row).toBeVisible();
    await row.click();
    await expect(page.locator(".modal .detailRows").first()).toBeVisible();
    await page.keyboard.press("Escape");
    await page.locator("th button").first().click();
    await expect(page.locator("th").first()).toHaveAttribute(
      "aria-sort",
      "ascending",
    );
    await page.getByRole("button", { name: "التالي", exact: true }).click();
    await expect(page.locator(".pagination .row span")).toContainText("2");
    await page.getByLabel("بحث في الجدول").fill("zzzzzXYZ");
    await expect(page.locator(".records .empty")).toBeVisible();
    await page.getByText("مسح البحث والتصفية").click();
    await expect(row).toBeVisible();
  }
  await page.reload();
  await expect(page.locator(".records")).toBeVisible();
  await page.locator(".tools button").first().click();
  await page.locator(".options").getByText("نفد", { exact: true }).click();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  await page.keyboard.press("Control+k");
  await page.locator(".modal input").fill("توقعات");
  await page.keyboard.press("Enter");
  await expect(page.locator(".plot")).toBeVisible();
  await page.locator(".dateBtn").click();
  await page.getByText("آخر 7 أيام").click();
  await expect(page.locator(".empty h3")).toContainText("غير كافية");
});
test("alert links and invalid period recovery", async ({ page }) => {
  await signIn(page);
  await page.locator(".bell").click();
  await page.locator(".alertItem").first().click();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  await page.goto("/?branch=invalid");
  await expect(page.locator(".empty")).toBeVisible();
  await page.locator(".empty .btn").click();
  await expect(page.locator(".metrics")).toBeVisible();
});
test("loader and server error", async ({ page }) => {
  await signIn(page);
  let resume!: () => void;
  const pending = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route("**/api/views/quality*", async (route) => {
    await pending;
    await route.fulfill({ status: 503, body: "Unavailable" });
  });
  await page.locator('aside a[href="/quality"]').click();
  await expect(page.locator(".skeleton")).toBeVisible();
  resume();
  await expect(page.locator(".empty")).toBeVisible();
  await page.unroute("**/api/views/quality*");
  await page.locator(".empty .btn").click();
  await expect(page.locator(".pipeline")).toBeVisible();
});
for (const width of [1440, 1024, 768, 390]) {
  test("all views at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page);
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    for (const [index, view] of [
      ".metrics",
      ".records",
      ".records",
      ".records",
      ".records",
      ".kpis",
      ".chartPanel",
      ".alerts",
      ".pipeline",
      ".listPanel",
    ].entries()) {
      if (width <= 800) await page.locator("header .hamburger").click();
      await page
        .locator((width <= 800 ? ".drawer" : "aside") + " .nav" + index + " a")
        .click();
      await expect(page.locator(view).first()).toBeVisible();
      await expect(page.locator("main[aria-busy=false]")).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      if (process.env.CAPTURE)
        await page.screenshot({
          path: "../tmp/qa/" + width + "-" + index + ".png",
          fullPage: true,
        });
    }
    expect(errors).toEqual([]);
  });
}
test("trend and purchasing mix, custom dates and source breakdown", async ({
  page,
}) => {
  await signIn(page);
  await page.locator(".dateBtn").click();
  const dates = page.locator("input[type=date]");
  const { last } = await (await page.request.get("/api/report")).json();
  const offset = (n: number) =>
    new Date(Date.parse(last) - n * 86400000).toISOString().slice(0, 10);
  const label = (n: number) =>
    new Intl.DateTimeFormat("ar-EG-u-nu-latn", {
      month: "long",
      day: "numeric",
      timeZone: "UTC",
    }).format(new Date(offset(n)));
  await dates.first().fill(offset(7));
  await dates.last().fill(offset(1));
  await page.getByText("تطبيق الفترة").click();
  await expect(page.locator(".dateBtn")).toContainText(label(7));
  await page.locator("aside .nav1 a").click();
  await page.locator(".tabs button").nth(2).click();
  await expect(page.locator(".plot")).toBeVisible();
  for (const n of [3, 4]) {
    await page.locator("aside .nav" + n + " a").click();
    await page.locator(".mix button").click();
    if (n === 4) {
      // Both fixtures have a final week without purchasing activity.
      await expect(page.locator(".mix .empty")).toBeVisible();
      await page.locator(".dateBtn").click();
      await page.getByText("آخر 30 يومًا", { exact: true }).click();
      await expect(page.locator(".dateBtn")).toContainText(label(29));
      await page.locator(".mix button").click();
    }
    await expect(page.locator(".mixRows")).toBeVisible();
  }
  await page.locator("aside .nav8 a").click();
  await page.locator(".pipeline button").click();
  await expect(page.locator(".modal .detailRows")).toBeVisible();
});

for (const width of [390, 1440]) {
  test("analytical evidence and caveats at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page);
    const report = await (await page.request.get("/api/report")).json();
    const window = "start=" + report.first + "&end=" + report.last;
    const issues: string[] = [];
    page.on("pageerror", (e) => issues.push(e.message));
    for (const [path, label] of [
      ["customers?", "شريحة العميل"],
      ["sales?items=1&", "فئة القيمة ونسبة البنود"],
      ["inventory?", "تقدير الرصيد بتكلفة الدليل"],
    ]) {
      await page.goto("/" + path + window);
      if (path.startsWith("customers")) {
        await page.locator(".mix button").click();
        await expect(page.locator(".mixRows")).toContainText(
          "الشراء في أيام مختلفة",
        );
        await expect(page.locator(".mixRows")).toContainText(
          "لم تكتمل المتابعة",
        );
      }
      await page.locator("tbody button").first().click();
      const detail = page.getByRole("dialog");
      await expect(detail).toContainText(label);
      expect(
        await detail.evaluate((e) => e.scrollWidth - e.clientWidth),
      ).toBeLessThanOrEqual(1);
      await page.keyboard.press("Escape");
    }
    await page.goto("/forecast?" + window);
    await expect(page.getByText(/كان الاعتماد على آخر يوم أدق/)).toBeVisible();
    await expect(page.getByText(/المئين التسعين/)).toBeVisible();
    await page.goto("/kpis?" + window);
    await expect(page.getByText("دفعات البيع بتاريخ الدفع")).toBeVisible();
    await expect(page.getByText(/رصيد مستحق مؤكد/)).toBeVisible();
    expect(issues).toEqual([]);
  });
}
