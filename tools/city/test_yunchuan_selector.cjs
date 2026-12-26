// Optional browser regression check. Requires Playwright and Chrome, no server.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const source = path.resolve(__dirname,"../../docs/atlas/area-studies/index.html");
const {themes,legend} = require("./build_yunchuan_selector.cjs").records();
const selected = Object.keys(legend).filter(id=>themes[id]).map(id=>id+"/"+themes[id].pick);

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
        assert.equal(await frame.locator("#review").innerText(),"My choices · 20/20");
        await cards.first().click();
        for (const id of ids) {
            await frame.locator("#destination").selectOption(id);
            await frame.locator('[data-pick="'+id+'/A"]').waitFor();
            assert.equal(await frame.locator('article:has(.atlas-pick) [data-pick]').getAttribute("data-pick"),id+"/"+themes[id].pick);
            assert.equal(await frame.locator('[data-pick][aria-pressed=true]').getAttribute("data-pick"),id+"/"+themes[id].pick);
            const images = frame.locator("article img");
            assert.equal(await images.count(),3);
            await images.evaluateAll(nodes=>Promise.all(nodes.map(img=>img.decode())));
        }
        await frame.locator("#destination").selectOption("LW");
        await frame.locator('[data-zoom="LW/1"]').click();
        await frame.locator('#switches [data-zoom="LW/0"]').click();
        await frame.locator('#switches [data-pick="LW/A"]').click();
        await frame.locator("#close").click();
        await frame.locator("#review").click();
        assert.match(await frame.locator("#status").innerText(),/session only/);
        assert.match(await frame.locator("#selection-text").inputValue(),/^Lantern Ward · A · A harbour cut from canvas/);
        await frame.locator('[data-review="LW/A"]').click();
        assert.equal((await frame.locator("#selection-text").inputValue()).split("\n").length,19);
        await frame.locator("#use-atlas").click();
        assert.deepEqual(await frame.locator("[data-review][aria-pressed=true]").evaluateAll(
            nodes=>nodes.map(el=>el.dataset.review)),selected);
        assert.match(await frame.locator("#selection-text").inputValue(),/^Lantern Ward · B · City of shadows/);
        const plain = await preview("");
        await plain.locator(".plates").waitFor();
        assert.equal(await plain.locator("details").count(),20);
        assert.equal(await plain.locator(".plates input").count(),60);
        assert.deepEqual(await plain.locator(".plates input:checked").evaluateAll(
            nodes=>nodes.map(el=>el.name+"/"+el.value)),selected);
        await plain.locator(".plates img").first().evaluate(img=>img.decode());
        await plain.locator("input[name=LW][value=C]").check();
        assert(await plain.locator("input[name=LW][value=C]").isChecked());

        await page.unrouteAll();
        const url = pathToFileURL(source).href;
        await page.goto(url+"#LW/H1");
        await page.locator("#stop-H1.targeted").waitFor();
        assert(await page.locator("article img").first().evaluate(img=>img.naturalWidth>=1024));
        await page.locator('[data-pick="LW/A"]').click();
        await page.reload();
        assert.equal(await page.locator('[data-pick="LW/A"]').getAttribute("aria-pressed"),"true");
        await page.locator("#review").click();
        await page.locator("#use-atlas").click();
        const [download] = await Promise.all([page.waitForEvent("download"),page.locator("#download").click()]);
        const markdown = fs.readFileSync(await download.path(),"utf8");
        assert.match(markdown,/20 of 20 selected/);
        assert.deepEqual([...markdown.matchAll(/^## (\w+) · .+? · ([ABC]) · /gm)].map(([,id,k])=>id+"/"+k),selected);
        assert(!markdown.includes("Shuangjin"));
        await page.evaluate(()=>localStorage.setItem("yunchuan-visual-studies-v1",JSON.stringify({LW:"C"})));
        await page.reload();
        assert.equal(await page.locator("[data-review][aria-pressed=true]").getAttribute("data-review"),"LW/C");
        assert.equal(await page.locator("#review").innerText(),"My choices · 1/20");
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
