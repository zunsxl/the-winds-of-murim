places.RM = {
    region:"Eastern delta", title:"A town in two harvests", datum:"summer river", tone:"delta",
    bounds:[0,0,664,538],
    lead:"From the last dry trestle the roofs seem to float. The first harvest goes west on wheels as rolled reed mats. The second comes in on a pole at dusk, wriggling in the eel baskets of the southern hamlet.",
    terrain:[
        ["earth","M0 0H664V538H0Z"],
        ["hill","M0 0H474L451 61 374 105 257 97 211 157 185 228 0 258Z"],
        ["grove","M0 0H253L195 57 220 139 147 129 80 156 42 133 0 155ZM306 0H496L459 60 364 84 310 48Z"],
        ["field","M0 312L77 321 131 364 153 431 105 538H0Z"],
        ["reed","M188 169Q232 140 284 182T398 168L378 203 297 218 207 203 179 240ZM0 224L77 231 134 267 127 318 0 294Z"],
        ["reed","M476 0H664V538H567L600 421 545 359 515 268 563 190 502 127ZM157 538L208 399 326 380 382 415 438 474 503 538Z"],
        ["mud","M574 0L652 0 611 119 648 258 584 330 540 252 584 192 554 130ZM218 319L247 341 260 408 217 445 183 394Z"],
        ["reed","M303 300Q393 255 435 287L486 267 506 338 458 394 370 410 310 390Z"],
        ["water","M22 0Q39 95 95 114Q153 131 142 187L107 277Q94 318 155 356Q222 388 168 445L124 538H159L197 465Q266 378 178 334Q130 309 140 276L178 184Q196 116 122 89Q69 76 58 0Z"],
        ["water","M321 333Q345 289 399 301Q474 289 477 333Q471 377 416 380Q324 409 321 333ZM558 297Q586 274 631 286L638 319 583 354 547 328Z"],
        ["water","M664 0V538H610Q632 484 603 443T604 370L639 291Q610 238 643 184L618 89Z"],
        ["water","M354 538Q380 464 433 481T493 495L548 504 557 516 527 523 470 511Q408 488 397 538Z"],
        ["contour","M155 9Q184 73 258 82T440 48M18 57L36 128 17 167M220 429Q341 442 381 473"]
    ],
    sites:{
        D1:[338,239,3,"Binding yard","Open a 6 m roll against the worn measuring strip. Buyers stand beneath the exchange eave while haulers pivot on a 28 × 22 m apron. At midday an argument over the last roll can turn into a staff bout."],
        D2:[210,264,1.2,"Comb landing","The long teeth are sculling poles in a rack, each with a different hand grip. Hire a skiff at the lower step or bring a recovered pole through the repair shed. A dry ledge behind the boats leads back to the trestle."],
        D3:[452,185,5,"Mat lofts","Follow the drumming of split stems to an open upper room. Watch weavers change the pattern at a patched treadle. The uphill gables form a short run above the work lane. A landing over the rinse trough gives a way down."],
        D4:[290,326,3.5,"Ox rub","A polished granite post marks the last firm turn from Goldrice. Take a bundle by barrow round the southern pool or send it straight across by punt. Lead the ox behind the shelter before bringing a cart through."],
        D5:[491,421,2,"Eel hamlet","Under a row of low roofs, basket makers put narrow throats into the traps. A raised table doubles as a fish counter and an evening supper bench. Follow the clean path on the landward side to the smoking shed."],
        H1:[555,495,1.8,"First eel weir","Shell pairs mark the start of the coastal walk. A fisher shakes the night’s catch out over a wet tray. Collect a basket for a cutter waiting on the upper path, or lower yourself to the mud shelf for a hidden meeting."],
        H2:[56,408,5,"Stray boundary","Parallel field lines break apart at a leaning stone. Walk the length of a loose survey cord and notice the hole where a second stone stood. A plaited fence around the raised road keeps stock above the wet plots."],
        H3:[166,492,0,"Paired flags","Enter by boat from Widow’s Span. Match the knot below each reed flag to a household mark on the sculling poles. A scrape of bright mud on the east bank marks a haul-out below the bridge."],
        H4:[34,207,8,"Raft shelter","The footpath from Danyang emerges under a smoke-stained roof. An empty cradle fits the medicine bundles snagged farther upriver. Carry one across the trestle and look back for the first dark gap into the foothills."],
        H5:[131,51,7,"Alder stair","Work upstream by the alder roots toward the two falls. A folded paper boat caught in a branch can be traced back to a runner. Test the high stair as a dry route when the low path is under spray."],
        H6:[601,131,1.5,"Singing mud","Hide where air pops through the flats. Watch a trail of bubbles reveal another person approaching behind the reeds. A short climb to the old cutting track leaves the soft ground without disturbing nesting birds."]
    },
    walk:[3.5,"H4 98,206,5 192,206,3 D2 244,264,2.4 305,239,3 D1 380,239,4 D3"],
    ways:[
        ["trail",3.5,"0,188 H4"],["bridge",4,"109,206 186,206"],
        ["street",4,"0,416 H2 122,375 254,375 D4 312,274 D1"],["bridge",5,"156,375 239,375"],
        ["steps",3,"108,0 H5 157,70.91"],["trail",3,"157,70.91 195,100 215,153 192,206"],["street",4,"215,153 295,126 360,132 410,142 D3"],
        ["trail",3,"D2 234,303 D4 254,375 274,404 363,427 412,421 D5"],
        ["trail",3,"D3 498,231 520,298 512,357 D5 523,464 H1 594,538"],
        ["trail",2.8,"D3 523,151 H6 612,193 572,251 498,231"],["trail",3,"D1 383,269 452,263 498,231"],
        ["pier",3,"D2 171,267 138,267"],["boat",8,"141,538 H3 187,448 203,409 201,381 168,346 130,313 124,278 150,209 160,174 148,135 106,102"],
        ["boat",5,"124,278 138,267"],["pier",3,"D4 303,344 339,345"],["pier",3,"512,357 462,348"],
        ["boat",4,"339,345 396,328 462,348"],["view",3,"D4 D5"],
        ["trail",2.5,"274,404 243,435 215,444"],["pier",3,"215,444 187,448"],["pier",2.8,"H1 538,513 524,511"]
    ],
    courts:[["Measuring strip",338,239,28,22],["Turn",290,326,16,14],["Supper table",491,421,14,12]],
    houses:[
        ["D1","Reed exchange",338,203,24,16,2,"S",338,239],
        ["D2","Pole repair",241,230,20,12,1,"S",241,264],
        ["D3","Pattern loft",448,147,24,16,2,"S",448,188],
        ["D4","Ox shelter",268,287,15,13,1,"S",268,316.96],
        ["D5","Smoking shed",529,420,18,11,1,"W",491.33,420],
        ["H4","Raft shelter",64,176,12,10,1,"S",64,206.53],
        ["H1","Cutter’s cot",571,469,12,9,1,"S",571,512.64]
    ],
    lanes:[
        ["D1","256,259.08 293,243.92",3.5,"Sheaf straps|Mat broker/2|Cord burnisher","Shoulder pads|Hauler’s lunch|Oilcloth covers",8],
        ["D3","234,146.59 283,130.05",4,"Mud boots|Reed splitter|Fibre bins|Weaver family/2","Stem sorter|Drying battens|Sedge tea|Canopy sewer/2",9],
        ["D3","308,127.2 350,131.08",4,"Dye mixer|Rinse room|Treadle maker","Weaver’s aunt/2|Apprentice beds/2|Pole cook",8],
        ["D3","399,224.75 438,195.5",3.5,"Edge binding/2|Cloth sample/2|Pale mats/2","Dry twine|Clipped stems|Shuttle fitter|Rinsed reed",9],
        ["D5","415,421 468,421",3,"Trap canes|Net weights|Mending family|Trap repair|Basket moulds","Oar racks|Salted catch|Cold stove|Boat family|Fish baskets",7],
        ["D5","504,438.47 523,464",3,"Clay cups|Wire hooks|Shell sorter","Eel broth|Hearth tiles",7],
        ["D4","266,358.67 281,338.25",4,"Harness pegs|Barrow axle","Sedge hay|Work gloves",7]
    ],
    traverse:"Track a rolled mat from the loft to the landing, then look back from below the overhanging edge. A rider crosses at the southern bridge. A walker from the hills takes the low trestle. A skiff can turn under either crossing. To reach the eel hamlet in a hurry change boats at the ox rub and pole across the separate pool.",
    job:["Whose pole is missing?","A trap line has been cut. At the landing one pole has a new grip over an older family mark. Take it to the cutter and negotiate the return of the catch, or expose the mark on the exchange floor. The first choice opens a seat at supper. The second secures an escort for the next mat shipment. A swept-away pole lodges at the lower flags."],
    life:"At dawn eel baskets knock against the smoking shed. Porters take finished rolls down at noon and bring back orders measured in arm spans. A daughter ties a spare flag for her mother’s boat before supper. In rain, weighted mat edges fall over the shed fronts. After dark the last cook turns a bowl upside down and the two ladder lamps stay low.",
    section:"Raise the west trestle to +4 m over the middle 12 m of the channel. Keep 8 × 3 m clear under its beams. The wider stock crossing sits on two stone shoulders with a 14 m central opening. Along the 3 m landing leave one boat length clear of the rack and fit a ladder on the quiet side. Set the mat loft 2 m higher than the exchange so its drying rail reads above the heads in the yard.",
    room:["Reed exchange","A long roll can enter straight through the south pair of doors. Turn it across the measuring table outside. Inside, the clients stand east and the porters work west. The tally stair rises behind the seller.",[
        ["Uncut stock",1,2,8,3],["Porter cradles",2,10,7,4],["Orders",14,3,4,2],["Dry samples",16,8,6,5],["Tally stair",20,1,3,6]
    ]],
    tests:[
        ["H4","D2","Summer mist","Break the reed wall at the trestle. Show the low deck, reflected sky, pole rack and dry landing before the loft roofs resolve."],
        ["D3","D1","Damp noon","Follow a carrier down the gable lane. Keep the length of the mat, its far end turning and a clear way past the binding yard in one moving view."],
        ["D4","D5","Dusk after rain","Two work lamps sit above an irregular black reed edge. Lose one behind a punt, then recover the supper table through a gap in the rushes."],
        ["H3","D2","Low winter light","Enter by skiff under the stock bridge. Check the flags and timber joints in silhouette. The shallow mud exit must still show after frost."]
    ]
};
