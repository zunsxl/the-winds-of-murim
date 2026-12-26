// Join the editorial records to the same plans and routes used by the field atlas.
// All read-only checks and the JSON export run with Node alone.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const root = path.resolve(__dirname, "../../docs/atlas");
const dir = path.join(root, "micro-life");
const read = file => fs.readFileSync(file,"utf8").replace(/^\uFEFF/,"").replace(/\r\n/g,"\n");
const fields = ["work","fauna","trace","motion","change"];
const times = ["dawn","day","dusk","night","weather","season"];
const passage = ["out","middle","back",...fields.slice(1)];

function atlas() {
    const context = vm.createContext({});
    for (const [,src] of read(path.join(root,"index.html")).matchAll(/<script src="([^"]+)"/g)) {
        if (!["draw.js","atlas.js"].includes(src))
            vm.runInContext(read(path.join(root,src)),context,{filename:src});
    }
    return vm.runInContext("({legend,places,routes,modes,themes,makePlan})",context);
}

function keys(record, expected, label) {
    assert(record && typeof record==="object" && !Array.isArray(record),label+" must be an object");
    assert.deepEqual(Object.keys(record).sort(),[...expected].sort(),label+" has missing or unexpected keys");
}

function join({legend,places,routes,modes,themes,makePlan}=atlas()) {
    const locations={}, links={}, source=path.join(dir,"data");
    for (const file of fs.readdirSync(source).filter(n=>n.endsWith(".json"))) {
        const data=JSON.parse(read(path.join(source,file)));
        const map=file.startsWith("routes-") ? links : locations;
        for (const [id,row] of Object.entries(data)) {
            assert(!Object.hasOwn(map,id),"Duplicate micro-life record "+id+" in "+file);
            map[id]=row;
        }
    }
    const codes=Object.keys(legend);
    keys(locations,codes,"Destinations");
    keys(links,routes.map(([a,b])=>a+"-"+b),"Crossings");
    const seen=new Map();
    function prose(o,names,id) {
        for (const name of names) {
            const s=o[name], label=id+"."+name;
            assert(typeof s==="string" && s.trim()===s && s.split(/\s+/).length>=5 &&
                !/\b(?:TBD|TODO|FIXME)\b|\uFFFD|[\r\n]/.test(s),label+" needs finished prose");
            const key=s.toLowerCase().replace(/[^a-z0-9]+/g," ");
            assert(!seen.has(key),"Repeated passage at "+label+" and "+seen.get(key));
            seen.set(key,label);
        }
    }
    const destinations=codes.map(id=>{
        const [name,kind]=legend[id], {sites,region}=places[id], life=locations[id], theme=themes[id];
        const overview=["signature","exchange","habitat","rest","test"];
        keys(life,[...overview,"sites","rhythm"],id);
        prose(life,overview,id);
        keys(life.rhythm,times,id+" rhythm");
        prose(life.rhythm,times,id);
        keys(life.sites,Object.keys(sites),id+" sites");
        for (const key of [life.test,life.rest,life.exchange].join(" ").match(/\b[DH]\d+\b/g)||[])
            assert(sites[key],id+" refers to unknown stop "+key);
        const plan=makePlan(id);
        const stops=Object.entries(sites).map(([key,[east,south,height,title]])=>{
            const ref=id+"."+key, s=life.sites[key];
            keys(s,fields,ref);
            prose(s,fields,ref);
            return {ref,title,east,south,height,lots:plan.areas[key].lots,...s};
        });
        const lots=stops.flatMap(s=>s.lots);
        assert.equal(lots.length,plan.lots.length,id+" missing local assignments");
        assert.equal(new Set(lots).size,lots.length,id+" duplicate lot assignment");
        const choice=theme ? theme.pick : null;
        const direction=theme ? theme.opts["ABC".indexOf(choice)].title : "Two crossings";
        return {id,name,kind,region,choice,direction,signature:life.signature,exchange:life.exchange,
            habitat:life.habitat,rest:life.rest,test:life.test,rhythm:life.rhythm,stops};
    });
    const segments=routes.map(([a,b,mode,title,metres,width])=>{
        const id=a+"-"+b, entry=links[id];
        keys(entry,passage,id);
        prose(entry,passage,id);
        return {id,a,b,mode,travel:modes[mode],title,metres,width,...entry};
    });
    return {destinations,segments};
}

// A handoff includes the opposite endpoint of every incident route. Both teams
// receive the same route record in atlas order, even on the return journey.
function packet(book,id) {
    const destination=book.destinations.find(d=>d.id===id);
    assert(destination,"Unknown atlas code "+id);
    const ends=new Map(book.destinations.flatMap(d=>d.stops.map(s=>[s.ref,d.name+" · "+s.title])));
    return {destination,segments:book.segments.filter(s=>[s.a,s.b].some(end=>end.startsWith(id+".")))
        .map(s=>({...s,first:ends.get(s.a),second:ends.get(s.b)}))};
}

module.exports={read,root,dir,join,packet,fields,times,passage};
if (require.main===module) {
    const book=join(), id=process.argv[2];
    process.stdout.write(JSON.stringify(id ? packet(book,id.toUpperCase()) : book,null,2)+"\n");
}
