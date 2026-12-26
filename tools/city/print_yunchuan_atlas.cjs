// Optional A3 edition. Run from the repository root with Playwright, Chrome,
// Python (ReportLab and Pillow) and the standard Windows Georgia and Segoe UI fonts.
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {execFileSync} = require("node:child_process");
const {chromium} = require("playwright");

const root = path.resolve(__dirname, "../..");
const source = path.join(root, "docs/atlas/index.html");
const dest = path.join(root, "Saved/AtlasPrint");
fs.mkdirSync(dest, {recursive:true});

async function printAtlas() {
    execFileSync(process.execPath, [path.join(__dirname, "check_yunchuan_atlas.cjs")], {stdio:"inherit"});
    const browser = await chromium.launch({channel:"chrome", headless:true});
    try {
        const page = await browser.newPage({viewport:{width:900, height:860}, deviceScaleFactor:2.55});
        const errors = [];
        page.on("pageerror", e=>errors.push(e.message));
        page.on("requestfailed", r=>errors.push(r.url()));
        await page.goto(pathToFileURL(source).href);
        const data = await page.evaluate(()=>({
            legend, routes, modes, places,
            plans:Object.fromEntries(ids.map(id=>[id,planFor(id)])),
            exits:Object.fromEntries(ids.map(id=>[id,exits(id)]))
        }));
        fs.writeFileSync(path.join(dest,"catalog.json"),JSON.stringify(data));
        await page.evaluate(()=>{
            observer.disconnect();
            document.body.innerHTML='<div id="drawing"></div>';
            document.documentElement.style.background="#eee8d6";
        });
        const save = key=>page.locator("#drawing").screenshot({path:path.join(dest,key+".png")});
        for (const [id,place] of Object.entries(data.places)) {
            const n = await page.evaluate(id=>{
                const p=places[id], host=document.querySelector("#drawing");
                const w=800, h=Math.round(w*p.bounds[3]/p.bounds[2]);
                host.style.width=w+"px";
                host.innerHTML='<svg width="'+w+'" height="'+h+'" style="display:block" viewBox="'+p.bounds.join(" ")+'">'+
                    baseDrawing(id,planFor(id))+annotations(id,p.bounds,w,"")+"</svg>";
                host.querySelectorAll('[data-layer="high"],[data-layer="views"]').forEach(g=>g.remove());
                return host.querySelectorAll('rect[fill-opacity]').length;
            },id);
            if (n!==Object.keys(place.sites).length) throw Error(id+" has missing labels");
            await save(id);
            if (place.elevation) {
                await page.evaluate(async src=>{
                    const img=new Image();
                    img.src=src;
                    await img.decode();
                    img.style.cssText="width:100%;display:block";
                    document.querySelector("#drawing").replaceChildren(img);
                },place.elevation[0]);
                await save(id+"-front");
            }
        }
        await page.evaluate(async ()=>{
            const host=document.querySelector("#drawing");
            host.style.width="896px";
            host.innerHTML='<svg width="896" height="797" viewBox="48 236 2496 2220" style="display:block">'+
                worldDrawing([],[],true)+'</svg>';
            await host.querySelector("image").decode();
        });
        await save("routes");
        if (errors.length) throw Error(errors.join("\n"));
    } finally {
        await browser.close();
    }
    execFileSync(process.env.PYTHON || "python", [path.join(__dirname,"yunchuan_book.py")],
        {cwd:root, stdio:"inherit"});
}

printAtlas().catch(e=>{console.error(e);process.exitCode=1;});
