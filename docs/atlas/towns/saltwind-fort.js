places.SF = {
    region:"Western marches", title:"One roof above the flats", datum:"salt pan floor", tone:"desert",
    bounds:[0,0,594,464],
    lead:"An ochre wall runs level with the horizon. The wind lays a strip of dust across it and a single square bastion remains. Enter by a turn in the windbreak and the loudest sound is a bowl filling under a stone lid.",
    terrain:[
        ["sand","M0 0H594V464H0Z"],
        ["hill","M0 0H594V50L493 67 381 49 296 79 171 49 76 135 0 155ZM0 277L85 303 132 338 132 373 59 397 0 375Z"],
        ["rock","M0 0H275L205 38 150 29 107 92 50 109 0 92ZM382 0H594V47L543 40 471 12 423 33ZM0 315L44 300 83 326 36 345 0 339Z"],
        ["scree","M330 20L387 0 446 35 404 55 377 49 318 67ZM0 104L79 108 57 144 0 152Z"],
        ["earth","M94 112L175 73 317 90 428 76 479 162 449 223 486 285 409 379 238 375 159 359 106 284Z"],
        ["paving","M142 106H418V350H142Z"],
        ["sand","M186 159H343V221H240V274H365V328H260L185 291ZM291 170L399 166 401 275 322 283 272 215Z"],
        ["mud","M442 96L500 72 580 90 594 129V209L561 195 512 224 471 163ZM41 187L97 158 122 188 100 251 66 265 25 223Z"],
        ["pool","M260 33Q266 19 287 23L297 33Q275 48 260 33Z"],
        ["contour","M1 140L62 126 106 74 153 48 206 63 241 45M72 169L135 98 208 78 320 83 375 63 451 77M65 292L110 319 146 366 251 384 360 388 427 376M94 412L183 400 295 417 371 399M466 130L506 91 577 110 594 174M456 181L501 231 568 204 594 214"]
    ],
    sites:{
        D1:[374,246,10,"Bent gate","Lead animals through two offset wind walls. A 12 m throat opens into a separate unloading yard beside the pack stable. Read a mark in the salt crust under a saddle pad before a groom brushes it off."],
        D2:[330,246,10,"Salt beam","Pale blocks from the pans arrive in dark baskets. Move one to the inspector’s side and check the weight against a wet sample. The merchant queue runs north to the office. Drivers retain a clear line to the reservoir."],
        D3:[269,246,10,"Covered reservoir","A pair of bronze taps sits at child height in the sheltered south face of the water exchange. Follow a scratched level line around the buried tank. Guards collect a sealed skin on the east, families weigh open jars on the west."],
        D4:[193,183,14,"Wind bastion","Climb the short internal stair beside a damaged pennant. The square roof rides above every other ridge. A slatted west shutter frames the dry pan. The rest of the wall turns into a narrow patrol walk below the firing ports."],
        D5:[320,314,10,"Roll-call yard","Two shallow verandas face the packed drill floor. Let a patrol break its formation around a returning water bearer. After a shift change, challenge a spear instructor here or ask the quartermaster for a night escort."],
        H1:[475,384,3,"Caravan elbow","The inside shelf from Mulebell ends under a short wind screen. Watch salt creep over shallow wheel ruts while the drivers wait to be counted. A low post on the return side points down to the first grass ties."],
        H2:[58,347,5,"Dry outlet","The road narrows at a wedge of red stone. Fill a skin in the lee of the south gate before walking to the old escarpment cistern. A split in the rock frames the first green spire beyond the dust."],
        H3:[536,116,2,"White pan","A line of dark stepping stones stands above a film of brine. Cross with the mountain carriers toward Heaven’s Lock or walk the dry shoulder to recover a burst sack. Keep the last pair of stones visible in blowing dust."],
        H4:[84,195,1,"Empty salt beds","Stand at a chipped mould and line up the square bastion with a broken rake. The sight fixes the edge of an abandoned brine trench. The high rim carries a concealed footpath back to the south outlet."],
        H5:[276,43,16,"Catchment lip","A shallow seep fills a covered stone run beneath the north wicket. Ease sand from its clay grate or follow wet footprints across the spill shelf. A yellow stain runs down the wall whenever the grate sticks."]
    },
    walk:[5,"H1 502,313,6 467,264,8 427,246,9 D1 D2 D3 232,220,11 232,183,12 D4"],
    ways:[
        ["street",5,"446,464 H1"],["street",4,"D1 382,246 382,314 D5 237,314 170,314 170,183 D4"],
        ["street",4,"170,246 D3 269,314"],["street",4,"232,183 382,183 382,246"],
        ["street",4,"232,183 232,135 382,135 382,183"],["trail",3,"302,183 302,135 302,83 H5"],
        ["street",4,"237,314 237,383 161,407 110,390 H2"],["trail",3,"H2 0,398"],
        ["trail",3,"467,264 487,226 464,168 H3 594,121"],
        ["trail",3,"H2 99,287 H4 103,146 107,94 171,65 H5 393,66 441,81 464,168"],
        ["wall",5,"420,239 420,104 305,104"],["wall",5,"299,104 140,104 140,352 231,352"],
        ["wall",5,"243,352 420,352 420,253"],
        ["wall",2,"444,220 444,246"],["wall",2,"458,264 458,288 472,294"],
        ["wall",2,"480,356 466,345 462,323"],
        ["view",4,"H4 171,143"],["view",4,"D1 D3"]
    ],
    courts:[["Saddle brushes",374,246,24,19],["Beam",330,246,25,17],["Draw court",269,246,24,18],
        ["Drill",320,314,32,22],["Wicket",302,111,12,8],["Salt pans",528,136,32,18,-12]],
    houses:[
        ["D1","Arrival office",364,215,17,13,1,"S",364,246],
        ["D1","Pack stable",355,278,24,14,1,"S",355,314],
        ["D2","Salt inspector",329,214,22,13,1,"S",329,246],
        ["D3","Water exchange",269,214,26,16,1,"S",269,246],
        ["D4","Square bastion",171,143,23,22,3,"S",171,183],
        ["D4","Watch relief",204,146,16,13,1,"S",204,183],
        ["D5","Spear store",315,282,24,13,1,"S",315,314],
        ["D5","Patrol kitchen",288,283,12,11,1,"W",269,283],
        ["H1","Caravan shelter",456,374,14,10,1,"E",478.8,374],
        ["H2","Last water rack",139,370,16,9,1,"S",139,399.67],
        ["H4","Rake shed",63,177,14,9,1,"E",88,184.68]
    ],
    lanes:[
        ["D1","382,260 382,303",4,"Saddle sweeper|Basket patch|Packed tea|Freight seals","",9],
        ["D2","314,183 367,183",4,"Clean salt|Basket seals|Sieve weaver|Tasting cups|Block ledger","Scale repair|Sample jars|Weight cutter|Trade ink|Tongue scraper",8],
        ["D3","193,246 241,246",4,"Stopper carver|Jug turner|Pitch room|Waterskins","Sand filters|Pipe repair|Jar tally|Seam awls",9],
        ["D3","247,135 288,135",4,"Grate tender|Wall plaster|Spare channels|Stone plugs","Collector family|Runner’s room|Meal bowls|Wet wraps",8],
        ["D4","170,202 170,234",4,"Rake keeper|Folding screens|Shutter slats","Signal cord|Sand glasses|Drum house",8],
        ["D4","170,259 170,296",4,"Repair plaster|Patrol boots|Stitch room|Dust hoods","Messenger bunks|Hood washer|Pack meals|Tea fire",8],
        ["D5","180,314 224,314",4,"East watch|Trainee family|Spear tutor|Poultices","Visitors’ mats|South runner|Roster clerk|Gate steward",8]
    ],
    traverse:"Follow a loaded string around both returns of the east windbreak to the beam. Leave the animals at the watering apron. Turn north along the buried tank, find the pennant and take the covered stair to the high shutter. Reverse through the shaded west stalls and roll-call yard. The foot circuit outside the wall links the three approaches even when the traders close.",
    job:["A ration too heavy","A merchant presents damp blocks and blames the seep keeper for a shortage of drinking water. Reweigh a dried sample in public to secure the guard’s signature, or follow the chalky prints through the wicket to return a diverted skin before roll call. The signature wins a patrol escort. The family shares its water through the next dust storm. If the sample blows away, a second crust remains inside the carrying basket."],
    life:"Before dawn the grate tender sends a cup of clear water to the cook. Salt cutters trade fresh blocks for sealed skins at midday. Children carry the chipped cups home for supper. At night the guard winds the shutter cord around a worn peg. A sudden rain cuts orange channels through old white plaster. Keep the tank lip dry beneath its patched eave.",
    section:"Seat a 5 m thick earthen curtain on dark stone. Keep ordinary clay ridges below the +16 m parapet. Give the bastion three inhabited levels and a +28 m ridge. From the old beds the line to that ridge clears the curtain at about +19 m. At the outer bend leave 18 m between the ends of the staggered screens along the north–south axis. Give the exchange a 4 m deep shaded apron within the front bay. Fall 6 m from the catchment to the draw court along a closed channel.",
    room:["Water exchange","Pass through the south opening between the two jar stands. Keep a dry route to the inspection lid in the rear bay. The keeper can transfer a skin from the hoist to the seal table without stepping into the family queue.",[
        ["Jar stand",2,11,7,3],["Skin stand",17,11,7,3],["Cistern lid",3,2,6,4],["Rope hoist",16,1,4,5],["Seal table",21,3,3,5],["Dry cloth",4,8,5,1]
    ]],
    tests:[
        ["H4","D4","Dry noon and drifting dust","Only one square roof rises over the long wall. Find it in grayscale. Keep the near rake, a firm edge to the trench and a safe line home."],
        ["H1","D1","Dawn caravan","Pass a fully laden mule between both screen ends. Reveal the dark gate at the second turn. Show a waiting driver out of the animals’ line."],
        ["D3","D2","First rain","Cross the drip line twice with a wet skin. Separate the shaded clay, the brass weight and the salt crust at the same exposure."],
        ["D5","D1","Night patrol","Walk a spear past the dispersing line. A second figure must fit beside the open stable door with a clear view back to the drill floor."]
    ]
};
