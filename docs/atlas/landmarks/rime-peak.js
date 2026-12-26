places.RP = {
    region:"Northern ascent", title:"A summit with two ways home", datum:"lower snow bowl", tone:"alpine",
    bounds:[0,0,588,464],
    lead:"The last shelter has a roof small enough to fit in the palm of a hand. The same outline lies far below, warm against the abbey wall. Walk past the shelter and an island appears overhead. Even a climber who has never flown can finish the climb, ring the summit bell and bring a party home.",
    terrain:[
        ["rock","M0 0H588V464H0Z"],
        ["cloud","M0 0H588V96Q523 70 466 105T342 40Q290 18 240 75T86 130Q26 96 0 141Z"],
        ["cliff","M0 81L74 115 138 75 201 92 246 44 320 28 376 66 393 113 455 92 478 119 550 67 588 89V261L539 208 521 145 455 183 399 137 328 202 266 167 198 221 137 196 42 269 0 259Z"],
        ["snow","M0 287L89 248 119 160 192 147 229 107 282 65 327 64 364 83 386 131 481 144 526 203 474 226 512 308 588 372V464H520L394 392 333 356 305 425 266 393 222 464 121 426 36 464 0 421Z"],
        ["ice","M14 286L79 267 126 182 156 152 202 159 176 228 117 314 45 331ZM341 256L400 201 460 211 400 258 419 303 366 280ZM337 370L362 430 349 464H291Z"],
        ["rock","M191 281L224 209 253 163 283 174 251 228 241 267ZM264 154L342 110 394 154 369 184 335 155 295 175ZM402 337L471 322 511 377 458 400 434 376Z"],
        ["scree","M0 400L66 346 127 359 99 422 0 451ZM492 166L537 202 547 277 501 304 477 239Z"],
        ["paving","M403 290L451 277 467 312 430 329 397 316ZM249 105L277 94 292 122 270 143 244 137Z"],
        ["contour","M0 218L87 198 111 138 175 127 206 110M0 197L51 166 95 172 121 119 171 106M231 104L273 62 332 51 374 76M239 172L213 198 198 253 167 268M340 203L375 188 420 145 463 155M374 104L435 128 481 113 513 159M79 463L132 404 207 426M235 352L306 339 337 307 371 322 453 357"]
    ],
    sites:{
        D1:[434,306,20,"Last warm lintel","Touch the small carved roof at the entrance to a half-buried refuge. The keeper lays a felt hood over every brazier that goes out. Follow the wear on the windward step to find the safe side of the ridge."],
        D2:[307,283,45,"Joined tracks","The direct stair and the procession line meet at a shelf with two benches. Check the number of returning pilgrims against a set of sliding wooden beads. A shoulder of rock keeps the summit out of sight."],
        D3:[270,211,63,"Ribbon saddle","The lee wall ends halfway along the saddle. Read the gust first in loose snow, then in the cloth on the marker pole. Cross with the slower pilgrims in the sheltered interval. A lower cut leads back to the refuge."],
        D4:[266,121,83,"Summit bell","At the high cairn fit the borrowed hood over a brazier and ring the bell. A dry hollow behind the plinth gives room for quiet practice. Turn north through the gap between the two highest stones to see the garden separate from the cornice."],
        D5:[191,287,36,"Cairn repair","An empty socket in the stone marks a missing route post. Search the scoop below it or borrow a rod from the small rope shed. Refit the post where the two western paths divide."],
        H1:[540,392,5,"Abbey fence end","The white procession climbs out of the southeast. The last windbreak has a recessed bench and the first place to rest a hot brazier cover. Look back for the bright cut of the rill below."],
        H2:[68,398,9,"Rescue shelf","The older path from Heaven’s Lock emerges from the west. A lower shelf intercepts a slip off the ice steps. Use the split post to choose the inner stair or the open line across the snow bowl."],
        H3:[324,89,86,"Petal bowl","A path on stone ends at a broad, level bowl. Only high-realm cultivators can lift off here toward the Courts. Watch one petal rise against the falls. For everyone else, an inner lip leads back past the summit bell to both downhill routes."],
        H4:[459,177,54,"Cornice walk","Stay on the rock side of a low pin rail. A bright overhang shows how far the snow projects into open air. The sheltered return to the refuge begins behind an upright slab of blue ice."],
        H5:[149,169,64,"Blue window","Crouch in a hollow under the west fin to see the flat reservoir between dark ribs. A displaced marker lies below a seam in the ice. Dry steps on the inside of the fin descend to the empty socket."]
    },
    walk:[3,"H1 514,352,11 465,346,16 D1 393,319,27 354,285,37 D2 332,242,53 D3 239,195,68 265,161,75 D4 H3"],
    ways:[
        ["trail",3,"588,408 H1"],["trail",2.5,"20,464 H2 117,373 149,319 D5 251,315 D2"],
        ["steps",2.5,"H2 56,358 122,346 126,291 D5"],
        ["steps",3,"D5 213,244 156,217 H5 200,155 216,113 D4"],
        ["trail",3,"D3 339,179 383,195 H4 480,222 456,260 D1"],
        ["trail",2.8,"D2 353,244 383,195"],
        ["flight",32,"H3 354,53 380,0"],["wall",1.5,"399,167 440,152 478,168 491,192"],
        ["wall",1.5,"302,232 274,223 254,212"],["view",5,"D4 264,41"],["view",4,"H5 H2"]
    ],
    courts:[["Bead count",307,283,18,14],["Stone bell",266,121,18,18],["Safe arrival",324,89,32,26]],
    houses:[
        ["D1","Covered ember refuge",429,283,22,13,1,"S",429,307.59],
        ["D5","Rope shed",186,310,12,9,1,"N",186,287.32]
    ],lanes:[],
    traverse:"Follow the covered braziers up from the abbey. At the summit choose a descent by the blue window to the old stair or return over the saddle and take the cornice walk. All three climbing lines stay walkable with no flight or vault. The upward flight uses a separate approach through clear air. A failed lift or a descent from the garden sets down inside the petal bowl, facing the bell.",
    job:["One bead left","At the count a bead remains on the uphill string. Seek the missing marker near the blue window and guide a lost pilgrim down the old steps, or let a waiting party shelter in the refuge while you retrace the high route. The rescued pilgrim can later mend a frayed strap. A patient search yields a signed summit rubbing. If the tracks vanish, the bell brings an answering tap from the lee hollow."],
    life:"Before light the keeper counts the braziers and borrows felt covers from the procession. At noon the two parties exchange dry mitts on the bench. The bell sounds at the last return. The hood goes over the fire at night and the beads stay visible in reflected snow. In a storm deep drifts collect beyond the pin rail and leave the dark inside stones exposed.",
    section:"Give the final 20 m rise four flights of thirty equal risers with flat rests cut into the turns. Reserve 32 × 26 m of firm ground for departure and recovery. Set the first flight line clear of the overhang. Keep the island above a band of sky wide enough to see a figure lift against it. The summit walk terminates on stone.",
    room:["Covered ember refuge","Pass through the south wind lobby. Hand a hot cover to the right, then sit against the warm north wall. Rack wet wool over a stone trough and keep the path to the rear shutter clear for a returning stretcher.",[
        ["Felt pegs",1,9,5,2],["Melt trough",1,5,6,2],["Bench",2,1,7,2],["Hot brick bed",14,1,6,3],["Cover rack",16,6,5,2],["Hood stand",15,10,4,2]
    ]],
    tests:[
        ["D3","D4","Noon after snow","Check the exposed return with haze disabled. Keep a dark hem clear of the wind slab, the edge rail and the moving ribbon."],
        ["D4","H3","Dawn, effects down","Pan from the bell across the whole garden. Identify spreading blossom, hall roof and falls above distinct white ridges at one exposure."],
        ["H3","D4","Descent through broken cloud","Test a locked ascent, a failed takeoff and a full return. In each case stand on solid ground with the way back to the bell visible."],
        ["H5","D5","Dusk in a crosswind","Read the dark stair between ice and rock. Return a dropped post to the socket with the camera at both shoulder distances."]
    ]
};
