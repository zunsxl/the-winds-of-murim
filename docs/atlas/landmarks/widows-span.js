places.WS = {
    region:"Eastern delta", title:"A road across a sounding line", datum:"feeder at low water", tone:"delta",
    bounds:[0,0,480,408],
    lead:"From the pear road the parapet looks almost level. At the crown, a line vanishes between your feet and a tiny skiff far below. The road to the rice fields crosses the feeder here, upstream of the market island.",
    terrain:[
        ["field","M0 0H480V408H0Z"],["earth","M0 122L162 78 316 146 440 137 480 222V354L321 306 175 281 0 211Z"],
        ["hill","M257 0H480V109L409 144 342 113 269 92ZM0 248L144 268 151 364 0 355Z"],
        ["grove","M289 16L463 4 451 106 396 119 334 85Z"],
        ["rock","M166 76L269 56 278 245 243 313 145 299 174 236Z"],
        ["water","M207 0L195 65Q190 99 209 144L210 207Q189 275 134 314L0 376V408H480V362L285 318Q221 291 248 221L251 142Q216 80 261 0Z"],
        ["contour","M186 3Q139 76 192 153L193 210 145 272M287 72Q320 187 279 247T335 304"]
    ],
    sites:{
        D1:[313,183,17,"East rope rail","At a widening in the parapet a small frame holds three spare coils. The keeper will lower a line if the alarm reaches her. Step down beside the frame for the sheltered abutment route."],
        D2:[230,183,24,"The crown","A single 46 m stone opening spans the cut. Look down through an offset service slit behind the guard to judge the drop. Keep the central 5 m free of shrines, ropes and carts."],
        D3:[149,183,17,"West rest","Travellers leave a plain cup at a roofed stone recess. Wash clay off a seal in the trough. An iron ring on the inside wall leads to a stair beneath the western seat."],
        D4:[185,233,7,"Mason’s shelf","Reach the underside by the west stair. A line of replacement stone stops short of one missing wedge. Catch the lowered line at a projecting ledge, then return up the dry stair."],
        H1:[444,233,20,"Pear road","A low sun catches old charcoal on a cart apron. The innermost retaining wall turns the first view away from the crossing. A passing pack train can wait behind the wall."],
        H2:[34,133,11,"Willow fork","A split willow divides a stone causeway from the soft ditch. The first grain flails can be heard across the lower plots. Dry loads stay on the upper bank."],
        H3:[270,333,0.8,"Two pilots’ step","The creek joins the wide estuary here. A lower ladder from the east side meets a public skiff float. Choose the mainland mud banks for Lantern Ward or the deep poles toward Shuangjin."],
        H4:[224,31,0,"Upstream reed cut","Beyond the bridge the high cut falls away. A paddle snagged in rushes points to the feeder up to Reedmere. A shingle notch on the west side allows a swim exit."]
    },
    walk:[5,"H1 393,214,19 364,181,18 D1 253,183,22 D2 207,183,22 D3 102,145,14 H2"],
    ways:[
        ["bridge",5,"286,183 174,183"],["street",5,"480,240 H1"],["street",5,"H2 0,141"],
        ["steps",3,"D3 130,213 155,245 D4"],["pier",3,"D4 174,267 160,292"],
        ["steps",3,"D1 326,216 293,244 322,275 295,303 267,296 270,304"],
        ["pier",3,"270,304 H3"],["boat",8,"228,0 H4 214,81 230,147 229,202 219,253 229,295 H3 357,383 424,408"],
        ["boat",10,"H3 234,365 200,408"],["view",3,"D2 H3"]
    ],
    courts:[["Passing bay",326,176,18,14],["Cup recess",141,176,12,10]],
    houses:[
        ["D1","Sounding room",312,152,16,12,1,"S",312,183],
        ["D3","Stone keeper",113,193,13,10,1,"N",113,154],
        ["H1","Charcoal rest",415,193,12,9,1,"S",415,222]
    ],lanes:[],
    traverse:"Cross high to reach the fields or go down at the east rail to change to a boat. On the return pass under the bridge and use the pilot’s step. From the west, test the low shelf as a separate visit. There is no walkable ford on the riverbed.",
    job:["A weight on the line","A skiff snags a trailing coil. Signal the keeper to lift it, or take the west stair and free a hidden bundle first. A public rescue earns a free passage. Keeping the bundle gives the mason a reason to name you at the next toll. A missed catch drifts to the float."],
    life:"The keeper measures depth at dawn and the mason copies her knots in chalk. Pilots leave clay cups on the west rest after work. A runner carries them back east before dark. A wet rope swells inside its cradle. At night only a small lantern beneath the weighing beam stays lit.",
    section:"Bring the west and east arch seats to E207 and E253. Above low water keep a central 10 × 12 m opening. Recess the service slit in a 2 m bay outside the clear deck. Break the 10 m shelf descent into five runs and rest behind solid masonry at every turn.",
    room:["Sounding room","Bring a wet coil through the south door to the left. Keep the chalk board under the dry wall. A visitor can see the depth weight from the deck without standing in the return aisle.",[
        ["Coil cradle",1,6,4,4],["Depth weight",2,1,3,3],["Dry ledger",10,1,5,2],["Line rack",12,5,2,5]
    ]],
    tests:[
        ["H1","D2","Clear noon","The crown interrupts the road without revealing the drop. Move to the service recess before the feeder fills the view."],
        ["H4","H3","Rain below the arch","Keep the navigation opening, a hanging line outside it and the exit ladder separate at skiff height."],
        ["D4","D1","After sunset","Verify the empty ledge below the repair and a continuous stair home. A player who drops into water must see a way out."]
    ]
};
