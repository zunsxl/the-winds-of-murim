places.RH = {
    region:"Eastern cliffs", title:"Between two falls", datum:"lower plunge pool", tone:"autumn",
    bounds:[0,0,666,600],
    lead:"The first fall drowns out the courier calling from its foot. She holds a case above her head with both hands. Carry it up the wet steps. Where the roar softens, a second white fall and four roofs rise on opposite sides of a copper canopy.",
    terrain:[
        ["hill","M0 0H666V600H0Z"],
        ["cliff","M0 0H394L345 46 270 62 238 97 106 77 35 105 0 89ZM0 344L78 320 152 340 223 312 312 347 449 387 542 352 612 302 666 352V446L560 467 480 457 378 480 256 435 191 455 115 412 0 441Z"],
        ["rock","M141 169L216 164 222 219 187 292 224 337 135 361 111 298ZM173 395L251 359 323 413 275 432 304 466 261 492 208 469Z"],
        ["autumn","M0 99L75 71 127 136 111 210 64 219 0 197ZM0 270L61 272 135 302 113 336 0 352ZM229 118L284 67 388 86 480 20 532 123 549 234 490 354 381 358 277 307 258 247Z"],
        ["autumn","M0 493L103 461 211 489 243 571 319 600H0ZM394 486L487 449 577 463 666 405V600H536L503 532 463 570 397 530Z"],
        ["pine","M475 0H666V239L595 182 514 141 532 104Z"],
        ["earth","M241 519L358 484 422 416 521 413 556 368 594 429 547 501 396 552 314 570ZM205 222L238 135 311 101 435 129 525 112 548 175 541 355 501 382 299 377 265 335 214 300Z"],
        ["garden","M304 152H511V373H304ZM210 207L222 195 259 223 280 218 292 266 276 324 228 307Z"],
        ["autumn","M211 146L243 112 239 160 219 197 214 221 194 242 190 206ZM279 133L304 115 297 214 280 254 273 206ZM294 300L290 367 243 342 214 352 190 305 203 284 230 326Z"],
        ["paving","M315 244H497V303H315ZM383 199H430V373H383Z"],
        ["water","M175 0L155 67 153 95Q103 119 128 176L154 211 156 263 130 319 145 363 134 424Q72 445 100 498L55 600H99L144 527Q208 491 171 423L178 366 166 327 190 262 185 216Q239 200 218 136L180 96 192 68 215 0Z"],
        ["pool","M131 130Q157 85 198 127L219 166Q201 206 158 190Q110 171 131 130ZM123 448Q156 420 176 460T130 508Q79 490 123 448Z"],
        ["contour","M16 62L68 30 135 47M6 365L76 350 113 373M202 355L260 346 354 391 453 396 494 378M210 373L259 361 349 403 431 416 500 389M239 29Q364 0 419 63M463 19Q588 30 555 172L595 240 564 309"]
    ],
    sites:{
        D1:[300,474,43,"Case ledge","Climb two switchbacks behind the wet rock. A deep undercut shelters a drying room and a stone bench. Match the warped edge of a courier’s case to a pale patch on the seat. On the turn downhill the low pool flashes through a cleft."],
        D2:[406,341,74,"Guest terrace","Beneath the paired gate roofs, paper slippers lie in one dry stripe. A host receives a sealed case on the left. Injured visitors turn right to a warm room. The east passage stays open through a challenge."],
        D3:[406,278,79,"Falling Leaf court","A 24 × 30 m floor crosses the line from the gate to the tower. A teacher releases a leaf beside a low white wall. Try to deflect a practice blade as the leaf passes the opponent’s elbow. A visible wrist turn gives the same cue in winter."],
        D4:[406,236,82,"Tower foot","Four sets of deep eaves shade quieter rooms on the way up. In the lowest one, try the same exchange behind a paper screen. A copyist above keeps diagrams of the wrist action. Look from the highest rail down through the long opening to the guest steps."],
        D5:[251,254,66,"Paper ledge","Gather fallen leaves on the upper bank. Students press their contours into the paper used for copying forms. Spread a sheet beneath the weighted frame to expose a watermark shared by the courier and a name in the tower."],
        D6:[478,278,76,"Sleeve walk","Washed sleeves and sparring wraps dry above a drainage run. Two folds at the cuff distinguish a senior student from a novice at full stride. Reach a service stair by following the folded linen, or climb to the low roofs from the rail."],
        H1:[195,541,4,"Spray shelter","On the path up from Reedmere a runner waits below the lower fall. Take the uphill turn beside her or reach the haulers’ path behind the paper porters. A chipped step beside a new one identifies the way back down."],
        H2:[41,274,62,"Last drying frame","The last of the timber frames straddles the path from Foxglove Wood. A stripped peg marks the cut down to the water. An intact top rail frames the tower in the east, above the nearer roofs."],
        H3:[204,96,84,"Second lip","Crouch behind a waist-high stone trough and pass water into a bamboo pipe. A clog here leaves a press dry below. On a clear morning use the ledge beside the stream to practise breathing while the upper fall fills the pool."],
        H4:[568,386,63,"Litter rest","Two porters change ends in a roofed recess on the longer approach. A soft band of old cloth wraps the patched carrying pole. Enter by the side gate for treatment or follow the upper track to the lookout."],
        H5:[594,115,119,"Sea notch","A glimpse of sea interrupts the dark uphill pines. Follow a thin line of copper leaves to the crest or return along the sheltered rock by the tea room. Watch the falling water disappear behind three layers of roof."]
    },
    walk:[3.6,"H1 240,527,10 302,550,18 366,519,28 363,497,32 D1 316,436,51 385,426,61 406,402,67 D2 D3 D4"],
    ways:[
        ["trail",3,"151,600 H1"],["steps",3.6,"363,497 D1 316,436 385,426 406,402"],
        ["street",4,"D2 333,341 333,278 D3 D6 478,341 D2"],
        ["street",4,"333,278 333,181 406,181 478,181 D6"],
        ["trail",3,"0,278 H2 97,254 131,254 215,254 D5 279,278 333,278"],
        ["bridge",3.5,"131,254 215,254"],["steps",3,"D5 266,214 243,174 264,132 248,84 H3"],
        ["trail",3,"248,84 327,57 386,91 406,151 406,181"],
        ["trail",3.4,"240,527 323,586 438,545 526,513 592,460 H4 535,330 531,278 D6"],
        ["trail",3,"H4 513,411 449,404 406,402"],
        ["steps",2.6,"H4 627,354 592,281 640,187 H5 518,89 454,132 406,143 406,151"],
        ["wall",2.4,"303,270 303,151 397,151"],["wall",2.4,"415,151 513,151 513,270"],
        ["wall",2.4,"513,286 513,375 415,375"],["wall",2.4,"397,375 303,375 303,286"],
        ["view",4,"D5 H3"],["view",4,"D4 D2 406,402"]
    ],
    courts:[
        ["Case rest",300,474,17,11],["Guests",406,341,30,16],["Deflection",406,278,24,30],
        ["Press",251,254,18,18],["Linen",478,278,18,16],["Litter turn",568,386,10,12]
    ],
    houses:[
        ["D1","Case drying room",277,474,15,12,1,"E",300,474],
        ["D2","Guest hall",366,317,28,15,2,"S",366,341],
        ["D2","Warming room",449,320,21,12,1,"S",449,341],
        ["D2","Bell keeper",367,360,18,13,2,"N",367,341],
        ["D2","Door steward",449,360,18,13,2,"N",449,341],
        ["D3","Practice blades",363,260,24,16,1,"S",363,278],
        ["D3","Empty hand hall",449,259,20,15,1,"S",449,278],
        ["D4","Folded Leaf tower",406,210,34,28,4,"S",406,236],
        ["D4","Diagram vault",362,211,22,16,2,"W",333,211],
        ["D4","Listener’s room",450,214,20,14,1,"E",478,214],
        ["D5","Fibre mill",226,232,16,11,1,"S",226,254],
        ["D5","Paper loft",263,304,19,20,2,"N",263,264.29],
        ["H1","Porters’ refuge",269,511,21,12,1,"S",269,537.76],
        ["H3","Trough keeper",269,92,16,12,1,"W",250.67,92],
        ["H4","Litter shed",538,386,17,13,1,"S",538,399.64],
        ["H5","Notch tea",586,154,14,11,1,"E",618.92,154]
    ],
    lanes:[
        ["D2","333,293 333,327",4,"Boot racks|Cloak room|Travel ink","Guest meals|Case repair|Straw shoes",7],
        ["D3","333,189 333,263",4,"","Practice cloth|Wooden swords|Blade care|Spare hilts|Staff lengths|Arm guards|Practice mats",8],
        ["D4","339,181 398,181",4,"Brush rinsing|Pale ink|Tracing plates|Margin notes|Old diagrams","",8],
        ["D4","415,181 468,181",4,"Copyist beds/2|Lamp oil|Quill repair|Bindings|Cloth rolls","",8],
        ["D6","478,192 478,258",4,"Linen keeper|Rinse bowls|Cotton drying|Patch tailor|Second robes|Novice dorm/2","",8],
        ["D6","478,293 478,328",4,"Liniment|Folding room|Bed rolls","Cuff maker|Thread chests|Belt ties",7],
        ["D5","245.3,178 263.7,210",3,"Copper leaves|Stem sorting|Fibre boil","Screen repair|Press blocks|Pulp trays",7],
        ["H4","456,538.45 509,519.18",3.4,"Carry poles|Foot wraps|Leg splints|Boiled water","Shelter mats|Tea cakes|Tallow pots|Weather capes",7]
    ],
    traverse:"Take the wet stair to the south gate. Move through the court before turning west. Only when the paper workers step aside can you see the far end of the ridge crossing. On the return, keep the tower on your left and take the east stair to meet the litter carriers. Failed roof moves end in the linen lane. Both banks have a dry route out.",
    job:["The missing stroke","A courier says a pupil stole the last page of a form. Press the torn sheet against the wood grain in the loft. Show the hidden mark to the pupil first to learn a counter, or challenge the accuser on the floor for a public retraction. Losing the match costs the bandages used in the warming room. The copyist will still hear a quiet appeal."],
    life:"Millers beat fibre before dawn. A student carries the dry sheets uphill in a slatted case and brings worn diagrams back for pulping. Over supper a senior folds a spare cuff for the injured runner. At night the students take down the lower frames. Rain turns the exposed stair black while the case shelf under the rock stays dusty.",
    section:"Put the two falls on either side of the +63 m pool. Carry the 3.5 m ridge crossing on masonry seats outside the flow with a 40 m clear middle span. On the south stair rise 31 m from the case ledge to the guest terrace in twelve flights of fifteen equal rises, with level pauses at the bends. In the tower use a stone base, four diminishing timber floors and a deep bracketed eave over the southwest reading seat.",
    room:["Folded Leaf tower","From the south, look through the sliding screens to a quiet plaster wall. Two students can circle within a 12 × 14 m clear patch. Carry the case along the eastern side to a stair with a waiting bench outside the turn.",[
        ["Practice racks",2,3,3,11],["Folding screens",7,10,2,9],["Floor cushions",3,21,6,4],
        ["Copy tables",24,7,4,9],["Case seat",25,19,6,3],["Upper stair",30,2,3,14]
    ]],
    tests:[
        ["H1","D1","Heavy rain","Read the courier’s two raised hands and the rock lip. The upper fall stays hidden while the lower pool catches an open patch of sky."],
        ["D2","D4","Clear autumn noon","Keep all four eaves distinct from the cliff. Walk a practice blade through the light on the court, then turn south into the gate shadow."],
        ["D5","H3","Wind after rain","Frame copper leaves and a pale fall through the gap above the press. With spray off, the paper watermark and the return step must still read in daylight."],
        ["H4","D6","Winter dusk","Carry a litter past the wet sleeves. A turned cuff and a side entrance must remain visible with the red foliage gone."]
    ]
};
