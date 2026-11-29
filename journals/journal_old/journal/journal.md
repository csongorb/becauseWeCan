# Bits-O-Ban

Gedankenspiel:
Ist das Spiel Sokoban im Bitsy denkbar? Also ist es möglich drauf zu kommen? Ist diese Idee möglich?
Also es ist möglich es umzusetzen, hier ist ja der Beweis, aber kann man es denken?

KI steuer experiments, wie kontrolliere ich die KI?

wäre die KI auf meine Lösung gekommen?
irgendwie denke ich nicht... wäre aber ein Versuche wert...
also die Zusammenarbeit sieht so aus, dass ich mir die Lösung er-experimentire, dann die blöde Arbeit machen lasse...
(mal angenommen, dass die originelle Idee von mir nicht an sich blöd war.)

irgendwie auch: 
Why? Bacause AI can? Can it?

## 2026-04-02c: Minimalism?

If I interpret my own idea well I need to go minimal here:  
Only Bitsy vanilla.  
And because the inspiration by Increpare: the tutorial of [PuzzleScript](https://www.puzzlescript.net/editor.html)?

The idea is good, but it has already two crates and the room is 7x5 tiles, this are already 500 possible crate-positions. But it would be nice. Would it?  

Or I could recreate [Flick-O-Ban](/inspiration/flickgame.html).  
But is that not too simple without the nice love story in the end?  
I could add the love story in a Bitsy-specific way...

## 2026-04-02b: A direction

Yes, pushing crates is in not possible in Bitsy. I suppose that's good?

My original idea was to set up a room for each crate-position and to jump between them. The issue is that I can't place an exit *on* a crate, because I can't check the direction. And if I add four exits from all sides next to a crate, that generally works, but the main character jumps over one tile, it's not the original behaviour.

The [solution](/tests/20260402.html) (works only for *one* push from the left) seems to be that I need five rooms for each crate-position:

- one to allow me to walk around the room and approach the crate, with four exits next to the crate so I can check from which direction I'm coming from
- four with the player directly next to crate from each side
	- with an exit *on* the crate to *push it*
	- and three other exits to be able to walk around in the room again

Does this make sense? Not really, but that's the idea.  
I feel the solution might be to work directly in the `*.bitsy`-code (and NOT in the editor) to generate all the rooms and connections. To brute-force it.

## 2026-04-02: Because

Why? Because I can? Can I?

Heavily inspired by Increpare's (he's a good inspiration I guess) *Sokoban in Flickgame / Flick-O-Ban*, my brain went into idea flow mode during today's run (yes, I'm running again!) and it stuck to my head: can I do this in Bitsy?

After some initial research it seems to be easily possible with modifications, but not really with vanilla Bitsy. There are no objects that fit the idea of pushable crates, only sprites to look at, or exits, or items to pick up (but no logic to put them down again).

So this seems to be a nice exercise, it is possible?  
Let's try.

The inspiration:

- here is the [Bluesky post](https://bsky.app/profile/increpare.bsky.social/post/3mie3bs3dac2o) from Increpare regarding Flick-O-Ban (he is reworking the Flickgame UI for mobile)
- I saved the [game (Flick-O-Ban)](/inspiration/flickgame.html) because I'm afraid it will disappear once he has finished the beta
