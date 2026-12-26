places.RC = {
    passage:6,
    region:"Northern ascent", title:"Garden of Immortals", datum:"lower lotus pool", tone:"celestial",
    bounds:[0,0,704,522],
    lead:"Come up beside falling water. The first thing you can touch is the underside of a flowering branch. Ahead, a low gallery gives way to a moon bridge, then a pair of warm doors. Look over the parapet. The mountain you climbed is still there, between the falls.",
    terrain:[
        ["cloud","M0 0H704V522H0Z"],
        ["shadow","M120 219Q90 332 171 430L209 457 251 450 277 479 340 456 393 477 438 451 480 465 539 416 554 382 588 345 574 222Z"],
        ["cliff","M94 168L165 115 267 109 501 115 595 176 579 241 602 268 573 340 539 395 511 403 481 445 447 426 402 449 351 434 293 458 235 434 196 438 124 382 96 317 112 277 86 224ZM9 219L83 216 64 261 38 294 26 257ZM607 192L694 189 670 248 652 270 630 239Z"],
        ["garden","M94 168Q118 114 173 112L201 80Q245 44 292 75L345 51 397 69Q480 32 557 86L555 138 592 170 572 222 602 264 565 324 558 365 502 393 407 419 351 410 294 432 183 402 121 358 98 306 119 269 87 224ZM9 219Q35 170 83 215L68 247 33 258 13 242ZM607 192Q635 149 683 176L694 194 670 233 631 235Z"],
        ["paving","M389 100L426 89H516L544 137 538 216 487 222 460 254 388 247ZM199 278H283V315H258V361H234V398H184V361H194ZM286 78H379V130H286ZM388 372L424 356 446 396 402 414ZM29 202H57V243H29ZM633 179H669V222H633Z"],
        ["pool","M331 130H346V169Q401 194 364 228L339 263 339 297Q395 322 362 363L327 417 271 424 279 387Q250 352 283 320L297 298 297 252Q244 225 286 190L331 167Z"],
        ["lotus","M291 201Q322 171 349 197L353 219 315 236 288 227ZM294 328L315 318 358 343 333 379 290 371Z"],
        ["pool","M116 230Q141 206 169 226L179 246Q162 260 140 249L117 239 95 249 92 236ZM544 265Q561 229 591 248L589 277 574 292 548 288Z"],
        ["water","M275 403L313 399 317 459 304 491 297 451 286 505 280 462ZM92 236L107 243 104 301 95 339 96 276ZM577 276L596 265 588 350 578 375ZM54 247L68 239 60 289 56 306ZM663 223L677 213 674 283 669 307Z"],
        ["pine","M105 161L136 119 166 126 157 172 123 203ZM365 361L391 348 400 378 379 396ZM490 360L514 315 545 313 530 360 502 381ZM554 158L582 172 566 193 548 180Z"],
        ["blossom","M131 149Q99 119 158 103Q139 63 211 81Q227 51 273 82L269 114Q309 141 262 154Q260 187 220 164Q170 183 162 152ZM100 267Q129 249 136 282L114 297ZM235 307Q271 297 279 329L260 358 240 339ZM499 235Q516 214 527 247L509 258ZM614 200Q631 184 637 203L631 218Z"],
        ["rock","M186 163Q225 156 220 114L238 117 221 158 239 172 210 165 193 177Z"],
        ["contour","M146 363L200 398 266 411M342 398L400 404 472 389 494 367M408 221L456 230 490 224M396 231L455 240 500 219M98 175Q126 119 169 119M398 83Q457 56 534 87"]
    ],
    sites:{
        D1:[232,294,12,"Gallery of arrivals","From a low gallery pass beneath a forked branch and a single hanging bell. A host takes a damp travelling cloak and returns a dry sash. The western porch hides the central bridge until the final pair of posts."],
        D2:[318,281,17,"Long moon bridge","Stand at the convex crown and let blue-green water show between the pale balusters. One side looks back to the tree. On the other, a figure waits against the first landing. The clear way stays open during any ceremony."],
        D3:[466,177,27,"Sanctuary terrace","Climb to the highest inhabited court. The ridge ornaments catch a little gold, but the strongest light comes from the open threshold. Two side courts let a visitor walk around a gathering and return to the falling water."],
        D4:[183,188,21,"Ancient peach","Wide stone collars stop short of the roots. Take a fallen petal to the paper maker, or sit where a low branch interrupts the view of the sanctuary. Keep this western crown broader than a pavilion roof in silhouette."],
        D5:[340,116,25,"Spring instrument","Move a bronze tongue through a finger of water. A single ordered line runs upstream when the two channels agree. Read the angle against a worn scale in the spill stone. The main pool continues to flow with the instrument at rest."],
        D6:[501,309,14,"Lotus tenders","A shaded room stores weighted poles, baskets and young plants. Reach the eastern pool along a shelf cut just above the rim. A doubled paw print on the ledge leads to an empty sleeping mat in the sun."],
        D7:[137,304,13,"Western guest court","Wake to a little fall on the other side of the guest wing. Return the dry sash beneath the low arcade. The smaller moon bridge crosses a narrow arm of the pool on the way back to the tree."],
        H1:[203,378,11,"Pale landing","Arrive only by the high-realm passage from Rime Peak. A 32 m apron takes a gliding arrival clear of the gallery posts. For descent face the break in the cloud between two pale stones and settle into the same mountain bowl."],
        H2:[46,235,14,"Listening islet","Fly a short arc over clear air to a single open pavilion. A small fall sounds under the floor. Listen for the quiet beat between drops to catch the west chime, then return to the guest stair."],
        H3:[651,214,20,"Eastern lookout","From a second detached terrace the hall and the flowering canopy finally share a skyline. Borrow a sighting ring at the pavilion. Compare the interval between two gold finials against the empty sky below the island."],
        H4:[412,394,10,"Lip of the veil","Follow a carved return to the last flat stone above the falling sheet. Look down for Rime Peak through the break in the two plumes. Water separates into threads before it disappears into mountain cloud."]
    },
    walk:[5,"H1 196,336,11 D1 267,281,12 288,281,12 D2 348,281,12 380,281,12 414,245,18 466,245,18 D3"],
    ways:[
        ["flight",32,"160,522 187,445 H1"],
        ["street",4,"D1 193,316 167,319 D7 145,263 145,215 D4"],
        ["bridge",4,"145,262 145,215"],["bridge",6,"288,281 D2 348,281"],
        ["street",4,"D4 237,177 273,134 299,116 D5 388,116 388,208 434,208 D3"],
        ["street",4,"D3 493,207 531,207 526,292 D6"],
        ["street",4,"D6 448,323 398,284 380,281"],["street",3,"D6 463,353 H4 391,338 398,284"],
        ["street",3,"145,263 118,263"],["flight",8,"118,263 93,274 H2"],["trail",3,"H2 42,227"],
        ["street",3,"531,207 558,210"],["flight",8,"558,210 600,227 H3"],["trail",3,"H3 652,207"],
        ["view",6,"H3 D4"],["view",5,"D2 H4"],["view",3,"H4 385,501"]
    ],
    courts:[
        ["Arrival",203,378,32,22],["Root seat",183,188,22,14],["Spring",340,116,24,14],
        ["Audience",466,177,44,26],["Guests",137,304,18,14],["Baskets",501,309,16,14],
        ["Falls",412,394,16,12],["Chime",46,235,12,10],["Ring",651,214,14,10]
    ],
    houses:[
        ["D1","Cloak gallery",225,335,24,14,1,"N",225,301.94],
        ["D1","Host’s chamber",170,359,17,12,1,"E",199.83,359],
        ["D3","Hall of the open sky",466,118,56,28,2,"S",466,177],
        ["D3","Petition pavilion",412,166,18,38,1,"E",466,177],
        ["D3","Offering pavilion",510,166,18,38,1,"W",466,177],
        ["D3","Threshold keeper",432,225,16,11,1,"S",432,245],
        ["D4","Petal paper studio",222,205,22,14,1,"N",222,180.06],
        ["D5","Spring keeper",332,89,21,14,1,"S",332,116],
        ["D6","Lotus store",476,283,24,14,1,"S",476,315.6],
        ["D6","Tenders’ rest",505,336,18,12,1,"N",505,306.28],
        ["D7","Guest wing",140,334,22,12,2,"N",140,305.5],
        ["H2","West chime",42,214,16,12,1,"S",46,235],
        ["H3","East pavilion",652,191,22,16,1,"S",651,214]
    ],
    lanes:[
        ["D3","388,142 388,185",4,"","Music room|Zither case|Flute tutor|Attendants",7],
        ["D6","529.82,227 527.24,271",4,"Silk netting|Pole bench|Seed bowls|Basket repair","",7],
        ["D5","351,116 379,116",4,"Bronze tongues|Stone carver|Spring records","",7]
    ],
    traverse:"From the arrival ledge reach the sanctuary over the long moon bridge. Return by the spring, the peach root and the small west arch. Every main terrace can be walked after landing. The two detached pavilions are optional flight visits with a clear apron on each side. A missed arc returns to its departure stone. The low branch at the gallery marks the way down to the mountain.",
    job:["A petal against the current","A lotus tender finds a petal moving upstream. Carry it intact around the long shore to the spring instrument, or test the two chimes by flying to the listening islet. The long walk reveals a worn line on the stone. The flight lets a second practitioner hold the note. Both open a meditation exercise at the sanctuary. A broken note leaves the petal on the first return ledge."],
    life:"In the morning a tender pushes a basket of cut stems to the guest court. A scribe presses one blossom into pulp for each visitor. After the evening audience, attendants collect the dry sashes and place the unfinished sheets behind a screen. At night the paper shutters glow only at occupied doors. Cloud drifts through the falls while the upper water still reflects the bridge.",
    section:"Start the moon bridge at +12 m on both shores. Rise 5 m over each 30 m half, easing onto a short level crown. Leave 6 m clear between parapets above a 42 m central opening. From the east landing climb 15 m in two stages. Place the 56 m hall on the final dry terrace with sage tiles, warm stone and aged metal over carved timber. Keep a band of open air beneath the whole island.",
    room:["Hall of the open sky","Use seven 8 m bays. The two central door leaves open south to a 6 m passage. Leave a wide pale practice floor before the pair of carved screens. Hold the most saturated light at the jambs, with a quieter ivory return on the seated figures.",[
        ["West screen",7,6,15,1],["East screen",34,6,15,1],["Offering table",6,11,8,3],["Bronze stand",42,11,8,3],["Guest mats",5,19,12,5],["Keeper mats",39,19,12,5],["Record stair",51,1,3,11]
    ]],
    tests:[
        ["H1","D1","Arrival in thinning cloud","Test the realm lock and the safe return. Keep the foreground branch, landing edge and guest door legible against the mountain snow at one exposure."],
        ["D1","D2","Ordinary daylight","Darken formation light entirely. Follow a moving foot over the ivory bridge against blue-green water. Preserve the change of grade and the second landing."],
        ["H3","D4","Late afternoon","Separate hall, blossom and the long falling sheet. Remove gold effects and verify the tree and roof remain unmistakable above open air."],
        ["D3","D2","Night exercise","Turn from the sanctuary jamb through the side court. Keep an opponent’s hand, the moon bridge tread and the cloud gap distinct through a short gold formation."],
        ["H4","H1","Reverse descent","Recover the arrival ledge from the falls. Keep detail in the water as the cloud takes it and leave the snowy peak visible between plumes."]
    ]
};
