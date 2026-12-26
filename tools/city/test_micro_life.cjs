// Optional offline Chrome checks for the generated guide, with and without scripts.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {dir,join,packet} = require("./micro_life.cjs");
const source=path.join(dir,"index.html");
const url=pathToFileURL(source).href;
const book=join();
const stops=book.destinations.flatMap(d=>d.stops.map(s=>s.ref));

async function test() {
    for (const d of book.destinations) {
        const p=packet(book,d.id);
        assert(p.segments.every(s=>s.first && s.second));
        assert.equal(p.segments.length,book.segments.filter(r=>r.a.startsWith(d.id+".")||r.b.startsWith(d.id+".")).length);
    }
    const browser=await chromium.launch({channel:"chrome",headless:true});
    try {
        const page=await browser.newPage(), errors=[];
        page.setDefaultTimeout(5000);
        page.on("pageerror",e=>errors.push(e.message));
        const html=fs.readFileSync(source,"utf8"), host="https://preview.invalid/";
        await page.route("**/*",route=>{
            if (route.request().url()===host)
                return route.fulfill({contentType:"text/html",body:"<!doctype html>"});
            errors.push(route.request().url().slice(0,100));
            return route.abort();
        });
        await page.goto(host);
        async function preview(permissions) {
            await page.setContent('<iframe width="728" height="720" sandbox="'+permissions+'"></iframe>');
            await page.locator("iframe").evaluate((el,src)=>{el.srcdoc=src;},html);
            const f=page.frameLocator("iframe");
            await f.locator("#places .grid").waitFor();
            return f;
        }
        const plain=await preview("");
        assert.equal(await plain.locator(".stop:visible").count(),stops.length);
        assert.equal(await plain.locator(".route:visible").count(),book.segments.length);
        assert(!await plain.locator("#query").isVisible());
        assert.equal(await plain.locator("a[href]").count(),0);
        await plain.locator(".grid a").nth(1).click();
        assert.equal(await plain.locator(".chapter").count(),book.destinations.length);
        await plain.locator(".grid img").evaluateAll(nodes=>Promise.all(nodes.map(el=>el.decode())));
        const sandbox=await preview("allow-scripts");
        await sandbox.locator('.grid a[href="#LW"]').click();
        await sandbox.locator('#LW .local a[href="#LW.D2"]').click();
        assert.equal(await sandbox.locator(".current h3").innerText(),"Tide Stage");
        assert.equal(await sandbox.locator(".external:visible").count(),0);
        await sandbox.locator('header a[href="#routes"]').click();
        await sandbox.locator('.roads a[href="#RP.H3-RC.H1"]').click();
        assert.match(await sandbox.locator(".limit").innerText(),/high-realm/);

        await page.unrouteAll();
        await page.goto(url+"#SJ.H2-LW.H1");
        await page.locator('.route:visible .ends a[href="#LW.H1"]').click();
        await page.locator(".current").waitFor();
        assert.equal(await page.locator(".current").getAttribute("id"),"LW.H1");
        await page.goBack();
        await page.locator(".route:visible").waitFor();
        assert.equal(await page.locator(".route:visible").getAttribute("id"),"SJ.H2-LW.H1");
        const query=page.locator("#query");
        await query.fill("wIdOw’s     span");
        assert.equal(await page.locator("#hits a").first().getAttribute("href"),"#WS");
        await query.fill("gauge pegs");
        assert.equal(await page.locator("#hits a").first().getAttribute("href"),"#TP.D4");
        await query.fill("unknown-route-code");
        assert.match(await page.locator("#count").innerText(),/No matches/);
        await query.fill("lw/D2");
        await page.locator("#hits a").first().click();
        await page.locator(".current").waitFor();
        assert.equal(await page.locator(".current").getAttribute("id"),"LW.D2");
        assert(await page.locator('.current a[href="../index.html#LW/D2"]').isVisible());

        await page.locator('header a[href="#recognise"]').click();
        await page.locator("#clues .motion").waitFor();
        const dealt=await page.evaluate(names=>{
            const ids=[], el=id=>document.getElementById(id);
            for (const stop of document.querySelectorAll(".stop")) {
                if (el("clues").children.length!==3 || el("answer").textContent) throw Error("Previous answer visible");
                el("people").click();
                if (el("clues").children.length!==4 || names.some(n=>el("clues").textContent.includes(n)))
                    throw Error("Clue missing or answer visible");
                el("reveal").click();
                const id=el("answer").querySelector("a").hash.slice(1);
                if (el(id).querySelector(".trace").textContent!==el("clues").querySelector(".trace").textContent)
                    throw Error("Wrong answer "+id);
                ids.push(id);
                el("next").click();
            }
            return ids;
        },book.destinations.map(d=>d.name));
        assert.deepEqual(dealt.sort(),stops.slice().sort());

        const refs=await page.locator('a[href^="#"]').evaluateAll(nodes=>nodes.map(a=>a.hash.slice(1)));
        const ids=await page.locator("[id]").evaluateAll(nodes=>nodes.map(el=>el.id));
        assert.equal(new Set(ids).size,ids.length);
        assert.deepEqual(refs.filter(ref=>!ids.includes(ref)),[]);
        for (const key of [...stops,...book.segments.map(r=>r.id)]) assert(refs.includes(key),key);
        const widths=[320,390,610,640,768,841,1100,1360];
        for (const width of widths) {
            await page.setViewportSize({width,height:820});
            // Display all chapters at once to check their full content at each width.
            const overflow=await page.evaluate(()=>{
                document.querySelectorAll("main > section").forEach(s=>s.hidden=false);
                const vw=document.documentElement.clientWidth;
                return [...document.querySelectorAll("main > section,header,footer")].filter(
                    s=>s.getBoundingClientRect().left+s.scrollWidth>vw+1).map(s=>s.id||s.tagName);
            });
            assert.deepEqual(overflow,[],"Overflow at "+width+"px in "+overflow.join(", "));
        }
        assert.deepEqual(errors,[]);
        console.log("Passed static and sandboxed guides, offline search, route links, history,",
            dealt.length,"blind reveals and",widths.length,"widths.");
    } finally {
        await browser.close();
    }
}
test().catch(e=>{console.error(e);process.exitCode=1;});
