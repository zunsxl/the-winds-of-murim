// Optional browser regression check. Requires Playwright and Chrome, no server.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const source = path.resolve(__dirname,"../../docs/atlas/area-studies/index.html");

async function test() {
    const browser = await chromium.launch({channel:"chrome",headless:true});
    try {
        const page = await browser.newPage({acceptDownloads:true});
        page.setDefaultTimeout(5000);
        const errors = [];
        page.on("pageerror",error=>errors.push(error.message));
        // Preview hosts provide the HTML alone and can deny both storage and navigation.
        await page.route("**/*",route=>{
            errors.push(route.request().url().slice(0,120));
            return route.abort();
        });
        const html = fs.readFileSync(source,"utf8");
        const host = "https://preview.invalid/";
        await page.route(host,route=>route.fulfill({contentType:"text/html",body:"<!doctype html>"}));
        await page.goto(host);
        async function preview(sandbox) {
            await page.setContent('<iframe width="728" height="720" sandbox="'+sandbox+'"></iframe>');
            await page.locator("iframe").evaluate((iframe,src)=>{iframe.srcdoc=src;},html);
            return page.frameLocator("iframe");
        }
        const frame = await preview("allow-scripts");
        await frame.locator(".gallery").waitFor();
        const cards = frame.locator(".gallery a");
        assert.equal(await cards.count(),20);
        const ids = await cards.evaluateAll(nodes=>nodes.map(a=>a.getAttribute("href").slice(1)));
        assert(!ids.includes("SJ"));
        await cards.first().click();
        for (const id of ids) {
            await frame.locator("#destination").selectOption(id);
            await frame.locator('[data-pick="'+id+'/A"]').waitFor();
            const images = frame.locator("article img");
            assert.equal(await images.count(),3);
            await images.evaluateAll(nodes=>Promise.all(nodes.map(img=>img.decode())));
        }
        await frame.locator("#destination").selectOption("LW");
        await frame.locator('[data-zoom="LW/1"]').click();
        await frame.locator('#switches [data-pick="LW/B"]').click();
        await frame.locator("#close").click();
        await frame.locator("#review").click();
        assert.match(await frame.locator("#status").innerText(),/session only/);
        assert.equal(await frame.locator("#selection-text").inputValue(),"Lantern Ward · B · City of shadows");
        await frame.locator('[data-review="LW/B"]').click();
        assert.equal(await frame.locator("#selection-text").inputValue(),"");
        const plain = await preview("");
        await plain.locator(".plates").waitFor();
        assert.equal(await plain.locator("details").count(),20);
        assert.equal(await plain.locator(".plates input").count(),60);
        await plain.locator(".plates img").first().evaluate(img=>img.decode());
        await plain.locator("input[name=LW][value=C]").check();
        assert(await plain.locator("input[name=LW][value=C]").isChecked());

        await page.unrouteAll();
        const url = pathToFileURL(source).href;
        await page.goto(url+"#LW/H1");
        await page.locator("#stop-H1.targeted").waitFor();
        assert(await page.locator("article img").first().evaluate(img=>img.naturalWidth>=1024));
        await page.locator('[data-pick="LW/B"]').click();
        await page.reload();
        assert.equal(await page.locator('[data-pick="LW/B"]').getAttribute("aria-pressed"),"true");
        await page.locator("#review").click();
        const [download] = await Promise.all([page.waitForEvent("download"),page.locator("#download").click()]);
        const markdown = fs.readFileSync(await download.path(),"utf8");
        assert.match(markdown,/1 of 20 selected/);
        assert.match(markdown,/Lantern Ward · B · City of shadows/);
        assert(!markdown.includes("Shuangjin"));
        const remote = host+"area-studies/index.html";
        await page.route("**/*",route=>route.request().url().split("#")[0]===remote ?
            route.fulfill({contentType:"text/html",body:html}) : route.abort());
        await page.goto(remote+"#DY");
        await page.locator('article img[src^="data:image/"]').first().waitFor();
        await page.locator("article img").evaluateAll(nodes=>Promise.all(nodes.map(img=>img.decode())));
        assert.deepEqual(errors,[]);
        console.log("Passed viewer isolation, 60 previews, script-free controls, full plates, saved choices, export and missing PNG fallback.");
    } finally {
        await browser.close();
    }
}
test().catch(error=>{console.error(error);process.exitCode=1;});
