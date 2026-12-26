// Run with Node from any directory. No package install or web server required.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.resolve(__dirname, "../../docs/atlas");
const read = name => fs.readFileSync(path.resolve(root, name), "utf8").replace(/\r\n/g, "\n");
const study = JSON.parse(read("cities/shuangjin/plan/index.html")
    .match(/<script id="dataset" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const snapshot = ["// Derived from the measured plan for file:// use. Refresh with",
    "// node tools/city/check_yunchuan_atlas.cjs --refresh", "const study02 = {"];
for (const key of ["lots","streets","water","trees","courts","edges","profile"]) {
    snapshot.push("    " + key + ": [", study[key].map(row => "        " + JSON.stringify(row)).join(",\n"), "    ],");
}
snapshot.push("};", "");
const copy = "cities/shuangjin/study02.js";
if (process.argv.includes("--refresh")) fs.writeFileSync(path.resolve(root, copy), snapshot.join("\n"));

let failures = 0;
function check(ok, ...args) {
    if (!ok) {
        console.error(...args);
        failures++;
    }
}
check(read(copy) === snapshot.join("\n"), "Shuangjin drawing changed. Review its margins before --refresh.");
const scripts = [...read("index.html").matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
const context = vm.createContext({});
for (const src of scripts) {
    const script = read(src);
    new vm.Script(script, {filename:src}); // Parse UI code too, without needing a DOM.
    if (!["atlas.js","draw.js"].includes(src)) vm.runInContext(script, context, {filename:src});
}
const {places, legend, routes, makePlan, exits, gap, offset} = vm.runInContext(
    "({places,legend,routes,makePlan,exits,gap,offset})", context);
const selector = require("./build_yunchuan_selector.cjs");
const records = selector.records();
const {themes, siteNotes, routeNotes} = records;
const guide = read("area-studies/README.md").split("\n").filter(row=>/^\| \d+ \|/.test(row));
const written = text => typeof text === "string" && text.trim().length > 0;
function hasPngHeader(file) {
    if (!fs.existsSync(file)) return false;
    const fd = fs.openSync(file,"r"), header = Buffer.alloc(8);
    try {
        fs.readSync(fd,header);
        return header.toString("hex")==="89504e470d0a1a0a";
    } finally { fs.closeSync(fd); }
}
function checkStudy(id, stations) {
    const t = themes[id], opts = Array.isArray(t?.opts) ? t.opts : [];
    check(["A","B","C"].includes(t?.pick) && written(t.keep) && written(t.why),id,"invalid selection");
    const index = studies.indexOf(id), row = guide[index] || "";
    const option = opts["ABC".indexOf(t?.pick)];
    check(row.startsWith("| "+(index+2)+" | ["+legend[id][0]+"](index.html#"+id+") | [**"+
        t?.pick+" · "+option?.title+"**](plates/"+id.toLowerCase()+".png) | "),id,"stale guide selection");
    const stops = [...row.matchAll(/\[([DH]\d+) · ([^\]]+)\]\(index\.html#(\w+)\/(\w+)\)/g)];
    check(stops.length===2 && stops[0][1]===option?.site && stops[0][1][0]!==stops[1][1][0] &&
        stops.every(([,key,name,dest,site])=>id===dest && key===site && stations[key]?.[3]===name),
        id,"check centre and surrounding stops in guide");
    check(opts.length === 3 && new Set(opts.map(o=>o?.title)).size === 3,id,"need three distinct options");
    for (const [i,o] of opts.entries()) {
        const key = id+" "+"ABC"[i];
        check(["title","visual","art","trade"].every(field=>written(o?.[field])),key,"incomplete option");
        check(Object.hasOwn(stations,o?.site),key,"unknown station",o?.site);
        check(/^(?:[\da-f]{6} ){3}[\da-f]{6}$/i.test(o?.colors),key,"invalid palette");
    }
    const plate = path.join(root,"area-studies/plates",id.toLowerCase()+".png");
    check(hasPngHeader(plate),id,"missing PNG plate, check Git LFS",plate);
    const notes = siteNotes[id] || {};
    check(Object.keys(notes).length === Object.keys(stations).length,id,"station note count");
    for (const key of Object.keys(stations)) check(written(notes[key]),id,key,"missing visual note");
}
const eps = .015;
const segments = way => way.points.slice(1).map((b,i) => [way.points[i], b]);
function distance([x,y], [[a,b],[c,d]]) {
    const u=c-a, v=d-b;
    const t=Math.max(0, Math.min(1, ((x-a)*u + (y-b)*v)/(u*u+v*v || 1)));
    return Math.hypot(x-a-t*u, y-b-t*v);
}
function corners(lot) {
    return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j]) =>
        offset(lot.center, lot.angle, i*lot.w/2, j*lot.d/2));
}
function project(points, a) {
    const values = points.map(([x,y]) => x*Math.cos(a) + y*Math.sin(a));
    return [Math.min(...values), Math.max(...values)];
}
// Separating axes for two oriented rectangles. Touching walls are legal.
function overlap(a,b) {
    if (gap(a.center,b.center) > (Math.hypot(a.w,a.d)+Math.hypot(b.w,b.d))/2) return false;
    const ca = corners(a), cb = corners(b);
    return [a.angle, a.angle+90, b.angle, b.angle+90].every(deg => {
        const [u,v] = project(ca,deg*Math.PI/180), [s,t] = project(cb,deg*Math.PI/180);
        return Math.min(v,t) - Math.max(u,s) > eps;
    });
}
function leg([a,b], width) {
    return {center:[(a[0]+b[0])/2,(a[1]+b[1])/2], w:gap(a,b), d:width,
        angle:Math.atan2(b[1]-a[1], b[0]-a[0])*180/Math.PI};
}
const near = (p,way) => segments(way).some(s => distance(p,s) <= way.width/2 + eps);
function connected(a,b) {
    return a.points.some(p => near(p,b)) || b.points.some(p => near(p,a)) ||
        segments(a).some(s => segments(b).some(t => overlap(leg(s,a.width),leg(t,b.width))));
}
function reachable(start, items, join) {
    const seen = new Set([start]);
    for (const item of seen) for (const next of items) {
        if (!seen.has(next) && join(item,next)) seen.add(next);
    }
    return seen;
}
let sites = 0, outer = 0, lots = 0, views = 0;
const ids = Object.keys(legend);
// Shuangjin keeps its existing direction and measured Study 02.
const studies = ids.filter(id=>id!=="SJ");
check(guide.length===studies.length,"guide selection count");
for (const book of [themes,siteNotes]) {
    check(Object.keys(book).length===studies.length && studies.every(id=>Object.hasOwn(book,id)),"visual study coverage");
}
check(Object.keys(routeNotes).length===routes.length,"route note count");
const vision = read("../vision.md");
const mapSize = 2592;
const inImage = p => p.every(n => Number.isFinite(n) && n>=0 && n<=mapSize);
check(ids.length === 21 && ids.length === Object.keys(places).length, "Check the destination census");
const census = {"City":3, "Town":7, "Sect seat":4, "Landmark":6, "High realm":1};
for (const [kind,n] of Object.entries(census)) {
    check(Object.values(legend).filter(p => p[1]===kind).length === n, "Wrong count",kind);
}
for (const id of ids) {
    const [name,,pin,[u,v,span,high]] = legend[id];
    check(vision.includes("**"+name+"**"),id,"check name against vision",name);
    check(inImage(pin) && inImage([u,v]) && inImage([u+span,v+high]) && span>0 && high>0,id,"invalid pin");
    const place = places[id];
    check(place, "Missing sheet", id);
    if (!place) continue;
    if (studies.includes(id)) checkStudy(id,place.sites);
    const plan = makePlan(id);
    const [x,y,w,h] = place.bounds;
    const within = ([east,south]) => east >= x-eps && east <= x+w+eps && south >= y-eps && south <= y+h+eps;
    const ground = plan.ways.filter(way => ["street","trail","walk","bridge","pier","steps"].includes(way.kind));
    const moves = plan.ways.filter(way => !["wall","view","ridge"].includes(way.kind));
    const walking = reachable(ground[0],ground,connected);
    const reachableOnFoot = p => Array.from(walking).some(w => near(p,w));
    const islet = area => id==="RC" && (area==="H2" || area==="H3");
    // The west chime and eastern lookout are detached. Boats must never join two streets in the foot check.
    for (const way of ground) {
        check(walking.has(way) || (id==="RC" && ["H2","H3"].some(k=>near(place.sites[k],way))),
            id,"isolated ground route",way.points[0]);
    }
    const connectedWays = reachable(ground[0],moves,connected);
    if (connectedWays.size !== moves.length) {
        for (const way of moves) check(connectedWays.has(way), id, "disconnected", way.kind, way.points[0]);
    }
    for (const way of plan.ways) {
        check(way.width > 0 && way.points.length >= 2 && way.points.every(within),id,"invalid way",way);
    }
    for (const [key,p] of Object.entries(place.sites)) {
        sites++;
        if (key.startsWith("H")) outer++;
        check(p.length===5 && within(p) && Number.isFinite(p[2]) && p[3] && p[4],id,key,"invalid stop");
        check(/^[DH][1-9][0-9]*$/.test(key),id,key,"invalid area ID");
        check(moves.some(w => near(p,w)),id,key,"no approach",p.slice(0,2));
        check(plan.areas[key]?.approaches.length > 0,id,key,"missing approach in area register");
        const byBoat = moves.some(w => w.kind==="boat" && near(p,w));
        check(reachableOnFoot(p) || islet(key) || (key.startsWith("H") && byBoat),id,key,"missing walk");
        for (const e of exits(id).filter(e=>e.from===key)) {
            check(e.mode==="boat" ? byBoat : reachableOnFoot(p),id,key,"departure mode",e.title);
        }
    }
    check(Object.keys(place.sites).filter(k=>k.startsWith("H")).length >= 3, id, "missing surrounds");
    check(new Set(plan.lots.map(l=>l.id)).size === plan.lots.length,id,"duplicate lot ID");
    const lotIDs = new Set(plan.lots.map(l=>l.id));
    for (const [a,b] of plan.roofs) check(a!==b && lotIDs.has(a) && lotIDs.has(b),id,"invalid roof pair",a,b);
    const roads = ground.flatMap(way => segments(way).map(s => leg(s, way.width)));
    const yards = plan.courts.map(([name,x,y,w,d,angle=0])=>({name, center:[x,y], w,d,angle}));
    const walls = plan.ways.filter(way => way.kind==="wall").flatMap(way => segments(way).map(s=>leg(s,way.width)));
    for (const wall of walls) for (const yard of yards) {
        check(!overlap(wall,yard),id,"wall in court",yard.name);
    }
    // Most views are clear at ground level. These ones deliberately frame buildings
    // or look down across lower roofs. Check their real heights in a playable section.
    const visibleRoofs = {
        SJ: {"291,259":["D6-02"], "409,516":["D6-02","D6-31","D6-34"]},
        PF: {"101,53":["D3-01"]},
        SF: {"84,195":["D4-01"]},
        SC: {"222,99":["D6-01"], "544,173":["D6-03","D8-01"]}
    };
    for (const view of plan.ways.filter(w=>w.kind==="view")) {
        const expected = visibleRoofs[id]?.[view.points[0].join(",")] || [];
        for (const lot of plan.lots) {
            const crosses = segments(view).some(s => overlap(leg(s,view.width),lot));
            check(crosses===expected.includes(lot.id),id,"check view",view.points[0],lot.id,lot.name);
        }
    }
    for (const wall of walls) for (const road of roads) {
        check(!overlap(wall,road),id,"wall crosses way",wall.center,road.center);
    }
    for (const lot of plan.lots) {
        lots++;
        const label = id+" "+lot.id+" "+lot.name;
        check(place.sites[lot.area] && lot.w>=3 && lot.d>=3 && lot.floors>=1 && corners(lot).every(within),label,"dimensions");
        check(ground.some(w => near(lot.approach,w)),label,"approach misses street",lot.approach);
        check(reachableOnFoot(lot.approach) || islet(lot.area),label,"no foot access");
        check(within(lot.door) && within(lot.approach) && /^[NESW]$/.test(lot.side),label,"invalid door");
        if (id==="SJ") continue; // The measured drawing has its own court and access conventions.
        const path = leg([lot.door,lot.approach],2);
        for (const other of plan.lots) {
            if (lot === other) continue;
            if (other.id < lot.id) check(!overlap(lot,other),label,"overlaps",other.id);
            check(!overlap(path,other),label,"door blocked by",other.id);
        }
        for (const road of roads) check(!overlap(lot,road),label,"in public way",road.center);
        for (const yard of yards) check(!overlap(lot,yard),label,"in court",yard.name);
        for (const wall of walls) check(!overlap(lot,wall) && !overlap(path,wall),label,"wall through structure or approach");
    }
    const [room,,fittings] = place.room;
    const hall = plan.lots.find(l => l.name===room);
    check(hall, id,"missing room footprint",room);
    if (hall) {
        const side = "NS".includes(hall.side);
        const {passage,doors} = plan.room;
        check(passage>=2 && doors[0][2]>=passage,id,"principal opening");
        const landings = [];
        for (const [wall,at,width] of doors) {
            const horizontal="NS".includes(wall);
            check(/^[NSWE]$/.test(wall) && at>=width/2 && at+width/2<=(horizontal?hall.w:hall.d) &&
                width>=1.6,id,"door width");
            landings.push({center:horizontal?[at,wall==="N"?1:hall.d-1]:[wall==="W"?1:hall.w-1,at],
                angle:0, w:horizontal?width:2, d:horizontal?2:width});
        }
        if (place.elevation) check(read(place.elevation[0]).includes("<svg"),id,"missing elevation");
        const aisle = {center:[hall.w/2,hall.d/2],angle:0, w:side?passage:hall.w,d:side?hall.d:passage};
        const fixtures = fittings.map(([name,x,y,w,d])=>({name,center:[x+w/2,y+d/2],angle:0,w,d}));
        for (const f of fixtures) {
            check(corners(f).every(([x,y])=>x>=0 && x<=hall.w && y>=0 && y<=hall.d),id,f.name,"outside");
            check(!overlap(aisle,f),id,f.name,"in aisle");
            for (const approach of landings) check(!overlap(approach,f),id,f.name,"blocks a door");
            for (const g of fixtures) if (f!==g) check(!overlap(f,g),id,f.name,"overlaps",g.name);
        }
    }
    const p = plan.profile;
    check(p.length>=3 && p[0].distance===0 && p.at(-1).distance>0 && p.every(s=>Number.isFinite(s.z)),id,"walk profile");
    check(p.every((s,i)=>within(s.at) && (!i || s.distance>p[i-1].distance)), id,"walk order or bounds");
    check(place.tests.length>=3,id,"missing views");
    for (const [a,b,when,what] of place.tests) {
        views++;
        check(place.sites[a] && place.sites[b] && a!==b && when && what,id,"invalid view",a,b);
    }
    if (process.argv.includes("--counts")) console.log(id, Object.keys(place.sites).length, plan.lots.length,
        plan.roofs.length, p.at(-1).distance, "m");
}
for (const [a,b,mode,title,length,width,bends,out,back] of routes) {
    check(written(routeNotes[a+"-"+b]),title,"missing route treatment",a,b);
    for (const end of [a,b]) {
        const [id,key] = end.split(".");
        check(key.startsWith("H") && places[id]?.sites[key],title,"missing edge",end);
    }
    check(length>0 && width>0 && bends.length && bends.every(inImage) && out && back,title,"incomplete");
    check(["road","foot","boat","flight"].includes(mode),title,"unknown travel mode");
    check((mode==="flight") === (a.startsWith("RC.") || b.startsWith("RC.")),title,"realm gate");
    const ends = [a.split(".")[0],b.split(".")[0]].sort().join("/");
    if (ends==="LW/SJ") check(mode==="boat",title,"open water");
    if (mode==="flight") check([a,b].sort().join("/")==="RC.H1/RP.H3",title,"invalid realm crossing");
}
check(routes.filter(r=>r[2]==="flight").length===1,"single realm crossing");
check(new Set(routes.map(r=>r[3])).size===routes.length,"duplicate route title");
const connectedBy = modes => reachable("SJ", ids, (a,b) => exits(a).some(e=>e.to===b && modes.includes(e.mode)));
check(connectedBy(["foot","road"]).size===20,"Missing overland return");
check(connectedBy(["foot","road","boat"]).size===20,"Grounded reach");
check(connectedBy(["foot","road","boat","flight"]).size===21,"High realm reach");
if (!failures) check(selector.current(records),"Stale comparison selector. Run node tools/city/build_yunchuan_selector.cjs");
if (!failures) check(require("./build_yunchuan_south.cjs").current(),"Stale southern chart. Run node tools/city/build_yunchuan_south.cjs");
if (!failures) {
    const book = require("./micro_life.cjs").join();
    check(require("./build_micro_life.cjs").current(book),"Stale micro-life guide. Run node tools/city/build_micro_life.cjs");
    console.log(book.destinations.length,"micro-life studies ·",book.destinations.flatMap(d=>d.stops).length,
        "local studies ·",book.segments.length,"two-way crossings");
}
console.log(ids.length, "places ·", sites-outer, "inner areas ·", outer, "surrounds ·", routes.length,
    "links ·", lots, "footprints ·", views, "views ·", failures, "failures");
console.log(studies.length, "visual studies ·", Object.values(themes).reduce((n,t)=>n+t.opts.length,0),
    "options ·", Object.values(siteNotes).reduce((n,t)=>n+Object.keys(t).length,0),"local notes ·",
    Object.keys(routeNotes).length, "route notes");
if (failures) process.exitCode = 1;
