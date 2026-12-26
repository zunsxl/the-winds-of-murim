// Offline browser regression checks. Requires Playwright and Chrome, no server.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const atlas = path.resolve(__dirname,"../../docs/atlas/index.html");
const south = path.join(path.dirname(atlas),"south/index.html");
const journey = path.join(path.dirname(south),"journey.html");
const atlasURL = pathToFileURL(atlas).href, southURL = pathToFileURL(south).href;
const journeyURL = pathToFileURL(journey).href;
const {stops,routes,name} = require("../../docs/atlas/south/region.json");
const geography = require("../../docs/atlas/south/civilization.json");
const realms = {
    straits:"The High Straits", gardens:"The Red Gardens", forges:"The Nine Forges",
    echoes:"The Sea of Echoes", courts:"The Wandering Courts", mingdu:"Mingdu"
};
const places = {
    gate:"Gate of Soundings", fans:"Red Fan Forest", vents:"White Chimneys",
    bones:"Whale Choir", reef:"Hanging Reef", drift:"Lantern Drift", mingdu:"Mingdu"
};
const widths = [320,375,768,1024,1440];
const pin = (view,id) => view.locator('#map a.pin[href="#'+id+'"]');
const notes = "#notes article.stop";

async function selected(view,id) {
    const article = view.locator(notes+"#"+id);
    await article.waitFor();
    assert.equal(await view.locator(notes+":visible").count(),1,"Only "+id+" should be open");
    const stop = stops.find(s=>s.id===id);
    assert(await article.getByRole("heading",{name:places[id]}).isVisible(),stop.name);
    assert(await article.getByText(stop.scene).isVisible(),id+" is missing its scene");
    assert.equal(await pin(view,id).getAttribute("aria-current"),"location");
    assert.equal(await view.locator("#pick").inputValue(),id);
}

async function embeddedImages(view,minimum) {
    const images = view.locator("img");
    assert(await images.count()>=minimum,"Missing illustration");
    await images.evaluateAll(nodes=>Promise.all(nodes.map(img=>{
        if (!img.src.startsWith("data:image/")) throw Error("Illustration is not embedded");
        return img.decode();
    })));
}

async function sheet(view) {
    await view.locator("#map").waitFor();
    const pins = view.locator("#map a.pin:visible");
    assert.equal(await pins.count(),stops.length);
    assert.deepEqual((await view.locator(notes).evaluateAll(nodes=>nodes.map(n=>n.id))).sort(),
        stops.map(s=>s.id).sort());
    await embeddedImages(view,2);
    assert.equal(await view.locator(".routes details.leg:visible").count(),routes.length);
    for (const route of routes) {
        const leg = view.locator(".routes details.leg").filter({hasText:route.name});
        const summary = leg.locator("summary");
        if (!await leg.evaluate(el=>el.open)) await summary.click();
        assert(await leg.getByText(route.out).isVisible(),route.name+" outward");
        assert(await leg.getByText(route.back).isVisible(),route.name+" return");
        await summary.click();
    }
}

async function fit(view,width) {
    const [client,scroll] = await view.locator("html").evaluate(el=>[el.clientWidth,el.scrollWidth]);
    assert.equal(client,width);
    assert(scroll<=client+1,"Horizontal overflow at "+width+"px ("+scroll+"px)");
}

async function toggle(page) {
    const labels = page.locator("button#labels");
    await labels.click();
    assert.equal(await page.locator("#map .pin:visible").count(),0);
    await labels.click();
    assert.equal(await page.locator("#map .pin:visible").count(),stops.length);
    const button = page.locator("button#paths");
    const overlay = page.locator("#map svg#"+await button.getAttribute("aria-controls"));
    const initial = await overlay.isVisible();
    for (const visible of [!initial,initial]) {
        await button.click();
        assert.equal(await button.getAttribute("aria-pressed"),String(visible));
        await overlay.waitFor({state:visible?"visible":"hidden"});
        if (visible) {
            // A crossing may have multiple strokes along the same line.
            const lines = await overlay.locator("polyline:visible").evaluateAll(
                nodes=>nodes.map(n=>n.getAttribute("points")));
            assert.equal(new Set(lines).size,routes.length,"Missing route lines");
        }
    }
}

async function staticPreview(page,file) {
    await page.setContent('<iframe width="320" height="820" sandbox></iframe>');
    await page.locator("iframe").evaluate((el,src)=>{el.srcdoc=src;},fs.readFileSync(file,"utf8"));
    return page.frameLocator("iframe");
}

async function activeRealm(page,id) {
    const article = page.locator("article.realm#"+id);
    await article.waitFor();
    assert.equal(await page.locator("article.realm:visible").count(),1,"Only "+id+" should be open");
    assert.equal(await article.locator("details.site:visible").count(),id==="mingdu"?1:4,id);
}

async function worldMap(page) {
    // The geography study has no population assignments. Each anchor is a journey stop.
    assert(!("peoples" in geography));
    for (const region of geography.realms) {
        assert.deepEqual(Object.keys(region).sort(),["anchor","capital","id","realm"]);
        assert(stops.some(stop=>stop.id===region.anchor));
    }
    const frame = await staticPreview(page,south);
    await frame.locator("article.realm#mingdu").waitFor();
    assert(await frame.locator(".intro").getByText(geography.status,{exact:false}).isVisible());
    assert.equal(await frame.locator("article.realm:visible").count(),6);
    assert.equal(await frame.locator("article.realm details.site:visible").count(),21);
    assert.equal(await frame.locator("#trade details.leg:visible").count(),8);
    await embeddedImages(frame,1);
    await fit(frame,320);

    const viewport = page.viewportSize();
    await page.setViewportSize({width:320,height:820});
    await page.goto(southURL);
    assert((await page.locator(".intro").innerText()).includes(geography.form));
    await activeRealm(page,"straits");
    await embeddedImages(page,1);
    assert.equal(await page.locator("#map .pin:visible").count(),6);
    assert.equal(await page.locator("#trade details.leg:visible").count(),8);
    for (const id of Object.keys(realms).reverse()) {
        await pin(page,id).click();
        await page.waitForURL(southURL+"#"+id);
        await activeRealm(page,id);
        await fit(page,320);
    }
    await page.locator('a[href="journey.html"]:visible').first().click();
    await page.waitForURL(journeyURL);
    await selected(page,"gate");
    await page.setViewportSize(viewport);
}

async function directions(page) {
    const file = path.join(path.dirname(south),"directions.html");
    const titles = {A:"The Hollow Sun",B:"The Inverted Bloom",C:"The Sleeping Maw"};
    const frame = await staticPreview(page,file);
    await frame.locator("article#C").waitFor();
    assert.equal(await frame.locator(".published").getAttribute("id"),"A");
    assert(await frame.locator("#A").getByText(/Selected direction/).isVisible());
    assert.equal(await frame.locator("a[href], button[data-pick]:visible").count(),0);
    for (const [id,title] of Object.entries(titles)) {
        const card = frame.locator("article#"+id);
        assert(await card.locator("h2").filter({hasText:title}).isVisible(),title);
        await card.locator('img[src^="data:image/"]:visible').evaluate(img=>img.decode());
    }
    await fit(frame,320);

    const viewport = page.viewportSize();
    await page.setViewportSize({width:320,height:820});
    await page.goto(pathToFileURL(file).href);
    assert(await page.locator('a[href="index.html"]:visible').count()>0);
    const pressed = page.locator('button[data-pick][aria-pressed="true"]');
    const result = page.locator("output#pick-result");
    assert.equal(await pressed.getAttribute("data-pick"),"A");
    for (const id of ["B","A","C"]) {
        const title = titles[id];
        await page.locator('article#'+id+' button[data-pick="'+id+'"]').click();
        assert.equal(await page.locator(".published").getAttribute("id"),"A");
        assert.equal(await pressed.getAttribute("data-pick"),id);
        assert(await result.isVisible() && (await result.innerText()).includes(title),title);
        assert.equal(await page.locator("article:visible").count(),3);
        await fit(page,320);
    }
    await pressed.click();
    assert.equal(await pressed.count(),0);
    assert(!(await result.innerText()).includes(titles.C));
    await page.reload();
    assert.equal(await pressed.getAttribute("data-pick"),"A");
    await page.locator("#A .art button").click();
    await page.keyboard.press("ArrowLeft");
    assert((await page.locator("#art-title").innerText()).includes(titles.C));
    await page.keyboard.press("Escape");
    assert(!await page.locator("dialog").isVisible());
    await page.setViewportSize(viewport);
}

async function integration(page) {
    async function search(query,file,id) {
        const anchor = id ? "#"+id : "";
        const href = "south/"+file+anchor;
        await page.goto(atlasURL);
        await page.locator("#query").fill(query);
        await page.locator('#results a[href="'+href+'"]').click();
        await page.waitForURL(new URL(href,atlasURL).href);
    }
    await search(name,"index.html");
    await activeRealm(page,"straits");
    for (const [id,query] of Object.entries(realms)) {
        await search(query,"index.html",id);
        await activeRealm(page,id);
    }
    for (const [id,query] of Object.entries(places)) {
        await search(query,"journey.html",id);
        await selected(page,id);
    }
    const boarding = atlasURL+"#LW/D6";
    await page.goto(boarding);
    await page.locator('a[href="south/journey.html#gate"]:visible').first().click();
    await page.waitForURL(journeyURL+"#gate");
    await selected(page,"gate");
    assert(await page.locator(".external:visible").count()>0);
    await page.locator('a[href$="index.html#LW/D6"]:visible').first().click();
    await page.waitForURL(boarding);
    await page.locator(".detail").getByText("Southern ways").first().waitFor();
}

async function test() {
    assert.deepEqual(stops.map(s=>s.id).sort(),Object.keys(places).sort());
    assert.equal(routes.length,8);
    const html = fs.readFileSync(journey,"utf8");
    const browser = await chromium.launch({channel:"chrome",headless:true});
    try {
        const page = await browser.newPage({reducedMotion:"reduce"}), errors = [];
        page.setDefaultTimeout(5000);
        page.on("pageerror",e=>errors.push(e.message));
        const host = "https://preview.invalid/";
        await page.route(/^https?:/,route=>{
            errors.push(route.request().url().slice(0,120));
            return route.abort();
        });
        await page.route(host,route=>route.fulfill({contentType:"text/html",body:"<!doctype html>"}),{times:1});
        await page.goto(host);
        for (const permission of ["","allow-scripts"]) {
            await page.setContent('<!doctype html><body style="margin:0"><iframe style="display:block;border:0;width:100%;height:100vh" sandbox="'+permission+'"></iframe>');
            await page.locator("iframe").evaluate((el,src)=>{el.srcdoc=src;},html);
            const frame = page.frameLocator("iframe");
            await sheet(frame);
            assert.equal(await frame.locator(".external:visible").count(),0);
            if (permission) {
                for (const {id} of stops) {
                    await pin(frame,id).click();
                    await selected(frame,id);
                }
                await frame.locator("#pick").selectOption("bones");
                await selected(frame,"bones");
            } else {
                // In a srcdoc frame an ordinary fragment link would load the preview host.
                assert.equal(await frame.locator("a[href]").count(),0);
                await frame.locator("#map a.pin").last().click();
                assert.equal(await frame.locator(notes+":visible").count(),stops.length);
                for (const width of widths) {
                    await page.setViewportSize({width,height:820});
                    await fit(frame,width);
                }
            }
        }

        await page.goto(journeyURL+"#mingdu");
        await selected(page,"mingdu");
        await sheet(page);
        await toggle(page);
        await pin(page,"gate").click();
        await page.waitForURL(journeyURL+"#gate");
        await selected(page,"gate");
        await page.goBack();
        await page.waitForURL(journeyURL+"#mingdu");
        await selected(page,"mingdu");
        for (const width of widths) {
            await page.setViewportSize({width,height:820});
            for (const {id} of stops) {
                await pin(page,id).click();
                await selected(page,id);
                await fit(page,width);
            }
        }
        await directions(page);
        await worldMap(page);
        await integration(page);
        assert.deepEqual(errors,[]);
        console.log("Passed offline southern atlas, 21 unassigned sites, 8 inter-realm routes, sandbox previews, directions, history, search and passage,",
            stops.length,"stops,",routes.length,"crossings and",widths.length,"widths.");
    } finally {
        await browser.close();
    }
}
test().catch(e=>{console.error(e);process.exitCode=1;});
