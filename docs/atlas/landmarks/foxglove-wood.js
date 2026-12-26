places.FW = {
    region:"Eastern foothills", title:"The witness in the clearing", datum:"brook at the south boundary", tone:"forest",
    bounds:[0,0,620,512],
    lead:"The hoofprints stop at a rail. Beyond it a bird keeps taking flight from the same place. Round the stream bend and see an empty patch of grass ringed with bells of foxglove. A second pair of footsteps has been keeping pace on the opposite bank.",
    terrain:[
        ["grove","M0 0H620V512H0Z"],
        ["hill","M0 0H355L390 89 276 163 221 155 195 233 124 264 67 251 0 276Z"],
        ["pine","M0 0H350L299 69 245 100 167 63 112 164 57 132 0 208ZM426 372L515 321 620 396V512H493Z"],
        ["rock","M91 0L173 17 119 39 57 123 34 108ZM223 117L252 90 266 171 284 199 253 220 219 183ZM322 310L355 264 398 273 450 337 391 369ZM480 382L537 374 578 420 516 452 473 416Z"],
        ["autumn","M279 0H620V308L549 268 475 302 414 248 401 190 321 175 287 90ZM91 118L186 76 236 134 206 177 167 159 121 204ZM0 356L78 379 62 440 0 464Z"],
        ["grove","M377 0L515 0 490 66 527 112 456 139 404 68 328 136ZM0 176L95 89 126 175 173 206 81 281 0 258Z"],
        ["scree","M0 302L80 254 138 286 100 343 35 332 0 377Z"],
        ["earth","M194 512L232 449 220 387 235 349 276 361 301 384 271 442 291 497 269 512ZM411 112L475 109 507 170 476 200 393 181ZM123 225L142 165 176 148 205 162 218 222 176 233Z"],
        ["garden","M262 223Q295 192 317 181L365 187 383 231 347 253 303 254 285 243ZM246 342L241 307 258 271 295 258 310 301Z"],
        ["water","M205 0L222 63Q239 107 220 139Q218 168 244 183L241 229Q228 260 251 281L257 303Q220 331 175 334Q130 338 145 371L196 412 181 512H203L215 408 166 363Q162 351 194 348Q239 340 276 308L264 276Q247 255 258 233L264 182Q232 148 237 136Q252 96 239 60L222 0Z"],
        ["pool","M223 129Q219 103 243 98Q264 133 226 149Z"],
        ["contour","M0 146L99 74 121 19M0 159L100 90 145 21M40 192L110 145 134 113M294 38L348 82 400 105 442 86 491 99M434 354L500 307 594 353M423 370L511 332 599 376M67 399Q107 450 105 512"]
    ],
    sites:{
        D1:[271,379,11,"Hitch rail","Give the last horse room to turn on packed earth. A messenger leaves a split bamboo tube beneath a folded blanket. A fresh burr on the upper strap suggests someone reached across from the woodland side."],
        D2:[295,304,10,"Kingfisher bend","The cut bank hides the clearing. Watch a blue bird move from the west lip to a root opposite. Beneath it the water breaks around a submerged step. A person on the far bank can follow you as far as the upper footbridge."],
        D3:[333,216,16,"Foxglove ring","A cool grass floor takes a 26 × 20 m sparring space. Tall flower stalks lift around its edges. Step through a crushed patch to see the end of a witness’s cloak behind the stump. In winter the empty seed bells keep the circle legible."],
        D4:[451,169,28,"Frame hollow","Between two banks, workers stretch sheets for the Redleaf copyists. Slide a screen along the covered rail to admit one shaft of light. Compare a translucent seal with a pierced pattern in the frame."],
        D5:[187,195,24,"Hollow yew","Sit above a tangle of roots where the brook narrows. A square of pale bark records a traveller’s meditation. Follow a cut root down to the public bridge or use a low bough to practise a short leap onto the rock shelf."],
        H1:[245,463,6,"Last two pines","The ruts from Danyang merge above a wet dip beside two equally tall pines. Meet the rider here. When the dip fills, lead the horse along the raised fence and let the square gate roof appear behind it."],
        H2:[570,200,25,"Saw cut","A straight incision in a wind-thrown trunk splits the approach to the copper ridge. Step over a shallow ditch to reach the drying frames, or follow it south through shaded leaves and approach the clearing from behind."],
        H3:[42,310,11,"Cold kiln","Touch a pale stone to the split end of the billet stack. Its black crescent matches a scuff at the rock shortcut toward Heaven’s Lock. An empty charcoal basket makes a seat protected from wind."],
        H4:[133,54,41,"Grain peg","Hang a bowl beside the last deciduous tree before the climb toward Snowmelt Abbey. A missing scoop and tiny spill lead to a winter shelter beyond the cut. Two high pine trunks give the snowbound return a large shape to aim for."],
        H5:[517,423,28,"Empty hide","The hunter’s roof is pegged together from old drying poles. Crouch behind the low side to see deer feeding in the hollow. Leaving them undisturbed reveals a quiet return around a patrol at the hitch rail."]
    },
    walk:[3,"D1 313,355,12 D2 282,267,11 299,249,13 D3"],
    ways:[
        ["street",4,"220,512 H1 237,432 D1"],
        ["trail",3,"D3 291,211 222,211 D5 153,121 H4 111,0"],["bridge",3,"280,211 224,211"],
        ["trail",3,"D5 130,233 103,286 H3 0,354"],["trail",3,"103,286 151,304 211,305 D2"],
        ["bridge",3,"238,304.68 282,304.15"],["steps",2.8,"D3 367,166 401,179 D4"],
        ["trail",3,"D4 513,205 H2 620,238"],["trail",2.6,"H2 525,265 452,300 381,272 D3"],
        ["trail",3,"D1 354,407 442,398 H5 560,376 525,265"],
        ["trail",2.6,"H4 170,89 270,89 313,123 367,166"],["bridge",3,"201,89 266,89"],
        ["ridge",2,"D5 209,169 217,159"],["view",3,"299,249 D3"],["view",3,"D4 H2"]
    ],
    courts:[["Horse turn",271,379,18,12],["Grass ring",333,216,26,20],["Sun frames",451,169,22,16],["Kiln apron",42,310,14,12]],
    houses:[
        ["D1","Messenger stable",234,380,19,12,1,"E",271,379],
        ["D4","Frame house",449,138,20,14,1,"S",449,169.4],
        ["H3","Kiln watch",77,321,12,8,1,"N",77,296.23],
        ["H5","Deer hide",510,456,14,10,1,"N",510,420.67]
    ],lanes:[],
    traverse:"Leave the horse at the rail and follow the bird upstream. Take the lower footbridge to intercept the shadow or keep to the inner bank for the surprise of open grass. Either way home, the taller gable of the stable appears between trunks. For a return in seclusion, climb from the yew to the grain peg and cross the headwater before turning back to the clearing.",
    job:["A torn half of the levy","A gatherer hiding in the ring has half of a levy notice. The matching half is in the messenger’s tube. Hold both to the screen and show the rider the false seal, or quietly guide the witness out by the kiln. In public the collector loses his escort. In private the gatherers share their secluded practice ledge. If a pursuer wins the bout, recover the damp papers under the lower bridge."],
    life:"At dawn a keeper brings oats up the rutted track. Collectors return timber screens to the frame house before the sun moves off the ledge. The keeper’s sister leaves a bowl on the grain peg for a pilgrim. At dusk only the empty frames tap. In rain, drops follow the rails into a catch trough while the stretched sheets move indoors.",
    section:"Keep the first 3 m of the inside bend under root shade. Lower the bank over the last 18 m into the grass ring to uncover a strip of sky. On the west loop give both footbridges a 3 m deck, long earth approaches and a shallow 24 m stone arch. Break the climb above the yew into level pauses. A third bridge above the spring pool returns grain carriers to the frame house.",
    room:["Frame house","Come in from the south without folding a newly stretched sheet. Set a moving frame beside the long east window and a dry table beyond it. The wall behind the west bench holds the oldest patterns.",[
        ["Old patterns",1,1,2,8],["Peg bench",4,2,4,3],["Drying table",13,1,5,4],["Sliding frame",17,7,2,5],["Paper chest",4,10,4,3]
    ]],
    tests:[
        ["D2","D3","Mist off, then light rain","Turn up through root shade. The final bend should uncover the pale floor and a human figure separately. Keep the wet bank usable even if the bird is out of view."],
        ["D5","D3","Winter afternoon","Look back over the upper crossing. Preserve the seed heads, a low stone seat and the light opening through bare branches. Walk down to check the landing below the bough."],
        ["D4","H2","Autumn side light","Lift the sheet against the open wall. The pattern should read against the ridge without losing the carpenter’s hands or the uphill exit."],
        ["D1","H1","Rainy dusk","Turn a mount behind the rail. Find the two pines and the sheltered tube before the keeper brings the lantern outside."]
    ]
};
