places.MB = {
    passage:3,
    region:"Western marches", title:"A bell in the wrong string", datum:"lower watering pool", tone:"heart",
    bounds:[0,0,550,424],
    lead:"In the pack cut you hear the bells before you can see a single animal. The first mule rounds the wall alone. At the crest a whole string of them comes into view, moving east while their loads go west on human shoulders.",
    terrain:[
        ["earth","M0 0H550V424H0Z"],
        ["hill","M0 0H198L233 76 177 104 159 146 108 189 72 224 0 240ZM340 0H550V143L472 119 421 155 331 122 305 72Z"],
        ["rock","M0 0H106L143 29 138 67 163 98 101 137 65 198 0 203ZM380 0H534L504 43 449 84 391 76Z"],
        ["sand","M146 0H355L313 37 272 60 232 41Z"],
        ["scree","M0 213L79 209 94 240 58 271 19 262ZM311 80L380 35 389 88 356 100Z"],
        ["grove","M0 287L83 269 145 294 115 342 49 367 0 353ZM430 223L495 192 550 199V302L495 276 467 314 429 275Z"],
        ["field","M0 365L95 350 145 325 221 331 290 314 289 378 222 424H0ZM439 325L550 304V424H417L454 379Z"],
        ["orchard","M0 393L75 371 97 397 76 424H0Z"],
        ["pool","M400 387Q415 363 446 373Q460 397 432 404L405 400Z"],
        ["paving","M204 181L268 172 307 193 275 219 216 222ZM362 188L404 183 419 213 392 235 362 219Z"],
        ["contour","M21 179L72 151 102 93 139 80M0 223L42 209 121 168 145 136 163 116 206 89M356 0L340 39 393 110 465 116 512 76 550 74M299 103L323 139 390 158 486 127M320 385L294 356 237 403 205 424M501 380L532 349 550 347"]
    ],
    sites:{
        D1:[328,305,9,"Split-log rack","Hitch the lead animal beside a worn timber trough. The feed bay holds two waiting loads clear of the turn. Cut straps drape over a new pale end post. Step round it to find the porter stair."],
        D2:[391,205,14,"Remount ring","The capital relay changes horses on an oval of rammed earth. Stand by the eastern end to compare gait on the stones. An injured animal can take the long bend south to the trough while the rider continues with a fresh mount."],
        D3:[264,196,17,"Pairing floor","Lay two panniers on the stones in front of the hall. A beam swings out of the east door, then settles with its pointer between two brass studs. The porter queue runs behind the western post. The through road remains clear on the east."],
        D4:[203,273,13,"Clapper lane","Tap a bell in an armorer’s felt cradle. A name scratched inside the rim survives a change of harness. Bring it across to the family supper bench or climb the repair stair to the inn loft to watch the next string leave."],
        D5:[184,130,20,"Drovers’ saddle","A sand circle above the pens doubles as a practice yard. Show a pole form to the caravan guards before the evening roll call. Keep one side open toward the red shelf and a low rail between practice and stock."],
        H1:[375,391,1,"Millers’ turn","A dark hoof track climbs from the basin beside the last open water. One set of marks breaks off onto the short stair. Lead the string round the outer curve and send a runner up the steps with the mill pin."],
        H2:[494,161,10,"Relay grove","Dismount where the grass meets the broad cut for Danyang. The remount book hangs beneath the grooms’ eave. A shortcut under the trees meets the back of the ring, out of view of the road agent."],
        H3:[262,33,27,"Grass ties","Bound stems survive the first red drift. Check a load in the lee of the rock, then look along the row of knots to pick out the shelf toward Saltwind Fort. The empty lashings face downhill."],
        H4:[36,259,23,"First bell post","End the animal trail at the hitching rail. Fold the load across a shoulder pole before the narrow way to the karst. A cold bronze bell stays within reach of tired porters coming back from Cloudstep Hall."],
        H5:[94,372,9,"Old stock meadow","Follow hoof prints through the high grass. A retired lead mule waits at the orchard gate for a call from the lane. A low stile returns to the trough beneath the pack road."]
    },
    walk:[5,"H1 423,358,4 401,329,6 D1 321,260,12 D3 260,146,20 216,111,23 H3"],
    ways:[
        ["street",5,"386,424 H1"],["street",5,"H3 235,0"],
        ["street",7,"D3 326,188 D2 H2 550,144"],
        ["street",5,"D1 396,266 D2"],["street",4,"D1 269,302 D4 229,244 D3"],
        ["street",4,"D4 143,266 98,237 H4"],["trail",3,"H4 0,282"],
        ["street",4,"98,237 115,177 D5 216,111"],["trail",3,"D5 198,166 246,156 260,146"],
        ["steps",3,"H1 344,365 317,349 D1"],
        ["trail",3,"D4 168,324 H5 143,386 245,354 D1"],
        ["trail",3,"H2 500,210 446,245 396,266"],
        ["wall",1,"400,348 378,340 351,333"],["wall",1,"302,252 281,226"],
        ["view",4,"D1 321,260 D3"],["view",3,"D5 H3"]
    ],
    courts:[["Watering",328,305,21,16],["Relay",391,205,36,24],["Pairing",257,196,22,24],
        ["Supper",203,273,18,18],["Practice",184,130,24,18],["Hitching",42,257,18,10]],
    houses:[
        ["D1","Feed shelter",338,327,16,10,1,"N",338,308.29],
        ["D2","Fresh mount stable",381,168,28,13,1,"S",381,202.38],
        ["D2","Gait examiner",419,217,13,12,1,"N",419,193.15],
        ["D3","Pairing hall",230,196,24,16,1,"E",264,196],
        ["D4","Bell keeper’s inn",206,308,20,12,2,"N",206,274.32],
        ["D5","Pole school",180,102,20,12,1,"S",180,132.72],
        ["H2","Grooms’ lodge",500,136,16,10,1,"S",500,159.18],
        ["H4","Porter rest",60,228,13,9,1,"S",60,250.48],
        ["H5","Old drover’s cottage",109,343,12,9,1,"S",109,362.27]
    ],
    lanes:[
        ["D1","343,296.4 384,272.88",5,"Grass sandals|Pack forks|Dry meal|Harness grease","",8],
        ["D2","396,258 393,221",5,"Girth tester|Hoof picks|Groom’s kitchen","Cooling shed|Wet blankets|Tack washer",8],
        ["D2","440,184.27 481,166.76",7,"Remount clerk/2|Horse doctor|Salt licks|Hay loft/2","",9],
        ["D3","280,193.94 309,190.19",7,"Beam maker|Brass studs|Seal cutter","Meal weights|Freight writer/2|Lost freight/2",8],
        ["D3","335,190.35 363,197.68",7,"New baskets|Pin turner|Rod mender","Bond office/2|Receipt tea/2|Cloth slings",8],
        ["D4","148,266.58 185,270.9",4,"Bell moulds|Felt cradles|Tongue fitter|Strap punch","Drover family/2|Public stove|Dry bun stall|Washed aprons/2",8],
        ["D4","225,282.67 257,296.73",4,"Clapper trader/2|Harness patch|Ring buyer","Courier bunks/2|Packers’ tea/2|Stable blankets",8],
        ["D5","124,170.87 164,143.62",4,"Pen keeper|Lead rope|Fence repair|Stable boy’s room","",8]
    ],
    traverse:"Bring a pack from the lower pool to the red shelf. Take the bent road with the animal, then repeat on foot by the stair. The first sight of the high saddle comes above the hanging baskets at the pairing floor. Return along Clapper Lane. The loft stair lets a runner drop back to the supper bench without crossing a pen. Only foot traffic continues beyond the western rail.",
    job:["The bell that came home","Two handlers claim the stray mule. Take its bell to the fitter for a name or walk it down to the old leader and watch which pack knot the animals recognise. The written claim earns a paid relay east. Returning both animals to their keeper frees a porter to guide you west. If the caravan leaves early, its duplicate tag stays in the pairing hall."],
    life:"At dawn a groom walks a fresh mount while the innkeeper lays six bowls on a bench. Salt comes down in two panniers. The mill sends a new beam pin back up. By dusk the last team has eaten and two families share the bench. The keeper stuffs the bells with felt at night. A shower leaves dark hoof crescents beneath the fresh straw.",
    section:"Run the 5 m climb between low stone cheeks. Set pack ties 2 m back at the rack. Give the 36 × 24 m remount ring a firm outer track and a soft centre. Keep the pairing beam under a 4.8 m tie, the swings inside its own bay and a 3 m lane open through the hall. A vent under each gable releases dust above the carriers.",
    room:["Pairing hall","Enter from the east along the aisle between the sample baskets and scales. A second handler can take the north side to the weights without crossing under the beam. Mark new timber at the post where the previous pin split.",[
        ["Beam and sling",14,1,8,4],["Spare pins",7,1,4,2],["Test weights",1,2,4,3],["Sample pair",17,11,5,4],["Dry records",2,11,8,3]
    ]],
    tests:[
        ["H1","D1","Dust at first light","Follow a mule up the long way. Keep feet, tail and lead rope apart. Lose the rack behind the wall, then recover the pale repair at the turn."],
        ["D3","D2","Dry noon and wet afternoon","Back a porter through the open door with both panniers. A fresh horse can leave the ring while the load swings. Read the pointer and the exit together."],
        ["D5","H3","Evening roll call","Test two pole sweeps with the guards gathered. Keep the red saddle visible over their shoulders after the yard lamp goes out."],
        ["H4","D4","Return in winter","Trace the change from shoulder loads to pack saddles by the rail and the rubbed post. The inn roof takes over as the guide at the next bend."]
    ]
};
