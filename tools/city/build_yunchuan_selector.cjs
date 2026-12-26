// Publish the visual selector as one portable HTML file. Only thumbnail generation needs sharp.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { createHash } = require("node:crypto");
const dir = path.resolve(__dirname, "../../docs/atlas/area-studies");
const file = name => path.resolve(dir,name);
const read = name => fs.readFileSync(file(name),"utf8").replace(/\r\n/g,"\n");
const source = read("book.html");
const output = "index.html";

// Evaluate the same data as the multi-file reader without running its DOM code.
function records() {
    const context = vm.createContext({});
    for (const [,src,inline] of source.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g)) {
        const script = new vm.Script(src ? read(src) : inline, {filename:src || "book.html"});
        if (src !== "book.js") script.runInContext(context);
    }
    return vm.runInContext("({legend,places,routes,modes,themes,siteNotes,routeNotes})",context);
}

const esc = s => s.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const plate = id => file("plates/"+id.toLowerCase()+".png");
const fingerprint = (id,webp) => createHash("sha256").update(fs.readFileSync(plate(id))).update(webp).digest("hex");
function render(data, previews) {
    const {legend,places,routes,themes} = data;
    const ids = Object.keys(legend).filter(id=>themes[id]);
    // Drop the geometry. The selector only reads regions and stop labels.
    const stops = {};
    for (const id of ids) {
        const {region,sites} = places[id];
        stops[id] = {region,sites:Object.fromEntries(Object.entries(sites).map(([key,s])=>[key,s.slice(0,4)]))};
    }
    const snapshot = {...data,places:stops,routes:routes.map(r=>r.slice(0,4))};
    const js = Object.entries(snapshot).map(([key,record])=>
        "const "+key+" = "+JSON.stringify(record).replaceAll("<","\\u003c")+";").join("\n");
    const panels = ids.map((id,i)=>{
        const image = previews.get(id);
        if (!image) throw new Error("Missing embedded preview for "+id);
        const {opts,keep,pick} = themes[id];
        const labels = opts.map((opt,j)=>{
            const key = "ABC"[j], active = key===pick;
            return '<label><input type="radio" name="'+id+'" value="'+key+'"'+(active?' checked':'')+'> '+
                key+' · '+esc(opt.title)+(active?' (atlas selection)':'')+'</label>';
        }).join("\n");
        return '<details'+(i===0?' open':'')+'><summary>'+esc(legend[id][0])+'</summary><div>\n'+
            '<img data-plate="'+id+'" data-check="'+fingerprint(id,image)+'" src="data:image/webp;base64,'+image+
            '" alt="'+esc(opts.map(o=>o.title).join(" / ")).replaceAll('"',"&quot;")+'">\n'+
            '<div><p>'+esc(keep)+'</p>'+labels+'</div></div></details>';
    });
    const fallback = '<main id="volume">\n<h1>Visual studies</h1>\n'+
        '<p>Open a destination to compare A, B and C from top to bottom. Enable scripts to save or export your choices.</p>\n'+
        '<div class="plates">'+panels.join("\n")+'</div>\n</main>';
    return source
        .replace("<head>","<!-- Generated from book.html by tools/city/build_yunchuan_selector.cjs -->\n<head>")
        .replace(/<link rel="stylesheet" href="([^"]+)">/g,(_,name)=>"<style>\n"+read(name)+"</style>")
        .replace(/<main id="volume">[\s\S]*?<\/main>/,()=>fallback)
        .replace(/<script[\s\S]*<\/script>/,()=>"<script>\n"+js+"\n</script>\n<script>\n"+read("book.js")+"</script>");
}

// Reuse the embedded WebPs when checking so validation needs only Node. The
// fingerprint covers the PNG and its preview and catches a stale or damaged pair.
function current(data) {
    const html = read(output);
    const previews = new Map(Array.from(html.matchAll(/data-plate="(\w+)" data-check="\w+" src="data:image\/webp;base64,([\w+/=]+)"/g),
        ([,id,bytes])=>[id,bytes]));
    return Object.keys(data.themes).every(id=>previews.has(id)) && html===render(data,previews);
}

async function build() {
    const sharp = require("sharp");
    const data = records(), previews = new Map();
    for (const id of Object.keys(data.themes)) {
        const webp = await sharp(plate(id)).resize(352).webp({quality:50,effort:5}).toBuffer();
        previews.set(id,webp.toString("base64"));
    }
    const html = render(data,previews);
    fs.writeFileSync(file(output),html);
    console.log(previews.size,"plates ·",Buffer.byteLength(html),"bytes ·",file(output));
}

module.exports = {records,current};
if (require.main===module) build().catch(error=>{console.error(error); process.exitCode=1;});
