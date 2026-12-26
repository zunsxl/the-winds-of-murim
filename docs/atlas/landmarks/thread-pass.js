places.TP = {
    region:"Western karst", title:"Two hands on the same rope", datum:"ravine floor", tone:"karst",
    bounds:[0,0,480,410],
    lead:"A porter on the opposite needle puts down a basket. A moment later the rail lifts in your palm. Watch for the next dip to learn how many people are coming through the slit between the rocks.",
    terrain:[
        ["grove","M0 0H480V410H0Z"],
        ["shadow","M65 0H288L256 53 320 114 277 204 323 288 268 354 193 410H71L147 330 101 251 180 194 150 104Z"],
        ["cloud","M133 0H253Q201 54 257 100T241 208Q224 249 277 288T237 410H140Q219 327 189 288T213 177L198 89Z"],
        ["cliff","M0 35L86 50 143 100 161 153 196 180 217 238 192 290 125 321 75 380 0 334ZM288 0L258 62 272 112 257 151 281 221 313 247 329 315 402 354 480 308V0Z"],
        ["rock","M0 107L47 82 89 114 138 109 165 168 189 181 183 207 201 227 170 253 101 281 38 247 0 258ZM272 18L334 0H463L444 49 480 119V250L430 202 354 224 284 184 291 137 263 83Z"],
        ["hill","M0 301L46 244 104 235 184 248 207 274 150 300 120 342 41 395 0 369ZM329 203L418 174 480 194V306L414 301 389 353 354 299Z"],
        ["pine","M0 120L63 94 98 112 90 158 21 176 0 151ZM97 154L112 124 140 136 147 172 128 185ZM268 21L327 0 319 46 300 90 277 66ZM370 0H480V128L438 106 405 69Z"],
        ["earth","M335 125L359 155 408 146 430 193 398 223 348 202 313 166 307 123ZM74 210L103 170 146 182 159 201 122 225 91 236Z"],
        ["scree","M279 210L305 224 332 294 294 268ZM21 301L62 267 79 291 50 322Z"],
        ["contour","M65 60L139 111 146 154 177 178 201 235 183 273 126 302M55 71L128 119 139 168 172 182 190 229 166 256M263 55L282 111 267 154 293 211 332 241 340 301M278 53L298 108 284 173 313 203 344 231 350 287M38 365L63 325 115 299M400 334L429 308 466 308"]
    ],
    sites:{
        D1:[324,154,102,"East cleat","A rock fin hides the long span until the last three steps. Set a shoulder pole into a pair of notches to rebind a swinging load. A strip of pale new hemp leads out between two dark anchor blocks."],
        D2:[236,176,96,"Hanging middle","On the low board the two needles separate. A narrow stripe of sky opens at shoulder height. Sound the loose board with a heel, then guide an approaching file to the opposite rail. Cant the posts out over the drop so a stumbling traveller can catch the hemp without striking a post."],
        D3:[148,198,102,"West cleat","The deck ends against a cut face. Turn right toward a split pine for the lookout or left past a brazier for the descent. An inclined haul line carries the baskets out over the southern lip to a shelf below."],
        D4:[390,194,96,"Splice yard","Lay a full coil between two gauge pegs in the yard. Rehearse a pole feint on the empty 16 × 12 m centre after the mender moves the test weights. The eastern lane stays open behind the waiting porters."],
        D5:[163,269,76,"Catch shelf","A lower work stand catches dropped loads from the west pulley. Recover a leaking flask before it rolls into a drain. Black handprints point up the steep repair stair. Walk a wounded companion west to the gentler descent."],
        H1:[452,209,92,"Twin mortises","Two old sockets survive in the outer wall of the spillway path. Lay a replacement coil between them. Water noise masks footsteps until the first rope clacks against a pole."],
        H2:[347,36,132,"Lower anchor","The last suspended stair from Cloudstep Hall and its fixed bypass meet at a broad anchor shoe. A novice waits out of the wind here. Take the direct stair down or show them the quieter back of the east needle."],
        H3:[58,364,48,"Bare trunks","Light catches the unbranched tops over a flight of root steps. Pick out a glint from Mirror Pools before the canopy closes. A porter rinses an abraded strap where the cold seep crosses the trail."],
        H4:[400,368,50,"Flask exchange","At the first low overhang, mix a fresh oil shipment with the empty flasks coming up from Sunken Court. A greasy pair of handholds marks the uphill bypass. Keep a dry space behind the rack for a carrier to sleep."],
        H5:[49,147,117,"Forked pine","Work around the west shoulder for a patch of open coast framed by a forked pine. A folded practice leaf sits beneath a loose stone. Looking inland, watch an approaching file bend the deck before its feet appear."]
    },
    walk:[2.8,"H2 363,65,126 321,103,113 D1 292,162,102 D2 180,190,102 D3 104,228,96 132,250,88 110,282,78 88,305,69 85,337,58 H3"],
    ways:[
        ["bridge",2.8,"292,162 D2 180,190"],
        ["trail",2.8,"365,0 H2"],["steps",3,"363,65 407,126 433,183 H1"],
        ["trail",3,"D1 361,184 D4 H1 480,218"],
        ["steps",3,"D4 352,233 393,273 371,311 H4"],["trail",3,"H4 454,410"],
        ["steps",2.6,"D3 187,220 160,239 D5"],["trail",3,"D5 110,282"],
        ["trail",2.6,"H3 29,410"],["trail",2.6,"D3 113,171 82,173 H5"],
        ["view",3,"H5 D2"],["view",4,"D3 D1"]
    ],
    courts:[["Coil test",390,194,16,12],["West rest",148,198,12,10],["Catch",163,269,14,8]],
    houses:[
        ["D4","Splice shed",390,169,18,12,1,"S",390,194],
        ["D3","Porters’ hearth",112,195,14,10,1,"S",112,222.55],
        ["H4","Oil shelter",425,355,12,9,1,"S",425,387.44]
    ],lanes:[],
    traverse:"Descend from the anchor to the bridge by the rock fin. At the west cleat the upper stair goes directly to the bare trunks. The repair stair gives an earlier view of the forest floor and rejoins at the elbow below the shelf. Return by the brazier. A pole laid across both notches points to the eastern way out.",
    job:["The cut binding","A loose belly strap tips one oil basket at the west cleat. Take the repair stair to salvage the flasks or stay on the rim to catch the porter testing the next strap with a blade. A saved shipment keeps the lower bath open after dusk at Sunken Court. A witness can clear the accused mender. If both get away the clipped binding remains in the pulley."],
    life:"At dawn the mender hangs two stones on a new splice. Porters tap the gauge pegs as they exchange loads at noon. A pupil takes hot soup from the hearth to the last waiting novice. After dark the stones come down and a banked coal keeps the hearth warm. A gust twists the loose fibres first. Wet hemp slaps the wood with a lower note.",
    section:"Between E180 S190 and E292 S162, hang 115.45 m in plan with 6 m of sag to the low board. Hold the 2.8 m deck clear between rails. Carry each cable 33 m inland onto its own stone bed. Leave 4 m of level approach before the turn. Check passing with loaded shoulder poles. Limit motion at the landing so a resting foot reads against the plank.",
    room:["Splice shed","Come in from the south along a worn floor strip. The left bench has a polished slot from drawing the strand tight. A charcoal tally on a dry post records the last test. Let the carrier turn a full coil back toward the open yard.",[
        ["Twisting bench",1,2,6,2],["Hemp bins",1,7,4,4],["Stone rack",11,1,5,2],["Gauge frame",13,5,3,4],["Finished coil",10.5,8,2,2]
    ]],
    tests:[
        ["D1","D3","Clear morning and ridge mist","Move out from behind the fin. Read the near cable, sag and far landing against the slit of sky. Pass a porter's pole at both camera distances."],
        ["D5","D3","After rain","Track a falling basket to the stand. Its wet rope must separate from the dark face. Turn to find both the drain and the return stair."],
        ["D4","D1","Noon, then late dusk","From the shed step past the pegs. Keep a tied load, a dark sleeve and the open public lane in view before the bridge appears."],
        ["H5","D2","Side wind","Look across the bridge in profile. The suspension changes under a moving load. Check the low board against the lower canopy with mist disabled."]
    ]
};
