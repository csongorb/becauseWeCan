# journal_csongor.md

## 2026-11-29: A lot

### Running wild & the solution

For this experiment: I will ignore any AI-shame.

Ok, this was / is awesome. I have started this yesterday with the very explicit idea of letting *Mistral Code* run wild in a folder, with almost no instructions, but an internet connection.

> Make a Bitsy project that recreates the standard first tutorial level of Puzzle Script.  
Feel free to be abstract with the art. Understand Bitsy first, test thoroughly and give me in the end a script, that I can upload to Bitsy and play the first Puzzle Script tutorial level. Be ready to add more levels later.  
A tip: the pushing of a crate can be faked with the interconnection of several Bitsy-scenes. Go.

I have already tried this a few times 6-7 months ago, but failed. I found out how it could be done, but executing it... was just too crazy room- and room-connection wise. I have already realised, that automation is the solution, obviously, but I was too lazy coding it. Tried Qwen and Cloude (free), but I have failed, because they have just not *understood* the idea of the solution and/or produced bad Bitsy-code and I was too lazy to teach them Bitsy and test all the time.

Oh, I have just made a short search and found my old [journal (and manifesto and inspiration)](journal_old/journal/journal.md). Interesting. Good to see.

So it was really amazing to see *Mistral Large 4* go wild and search for what I meant by the *first tutorial level*, understanding *Puzzle Script* and *Bitsy* and building a *generator* and a *test environment*, *looping* a lot of times before it came up with a first version, that was... exactly how I assumed: wrong.  
It still has not *got* the idea. But interesting to see, thats what I have already thought back then, too: that as this room-switching and -exit idea is so strange (and not *known* out there), the LLM has some hard time conceptualizing it.  
Can you say this? Or is this already too much anthropomorphism?

Even today, despite the LLM having solved the task somehow, it still cannot understandably conceptualise it for humans properly. Very much visible in my repeated attempts to ask Mistral to summarize how the concept of the faking works in the readme-file, which are in a way all failing.

The more it's interesting, that the following gentle push / challenge was enough to push it over the edge:

> Aaaaaaalmost.  
The main pushing of the crates does not work...  
Think more in how you need to fake the pushing and all sub-states for each crate position. I think you need to have SEVERAL Bitsy rooms for each crate position, so you can access it from all sides.  
I want to be able to walk by a crate. Step next to a crate. And go away again, all such normal behaviour.  
But you did set up a good test environment, so you just need to think about the faking it part now.

After that, it was solved.  
All later iterations were only refinements.

### Boundaries

Yes, it is breaking the boundaries of Bitsy.  
Above 5.000 rooms Bitsy (the editor) becomes really slow.  
I guess that was to be expected.
Luckily, the generated html-file is fast enough.

### Invisible materiality

Now that the generator just *works* and I can produce some levels by just giving it a simple level outline per PuzzleScript code, it feels so intuitive, that the quirkiness of the *trick* has disappeared.  
It is *just* a Sokoban game now. Nothing to see here.

Maybe: I will need to make the materiality visible again, somehow.

Is there a crate?  
This is not a crate.

And also: what makes Flick-O-Ban so awesome is that it doesn't just reproduce, it adds something engine-specific to it, so full of heart.

### The Design Journal of an LLM

That was my most spontanious idea during the last days. I mean, it's funny. It leaves a trace, it's a way of producing somthing that is not just the chat. But is it really interesting? Maybe I need to brief it better about the idea of a journal.

Dear *Mistral*, don't misunderstand me when you read this, but this is all just really funny. A lot of LLM-layers are breaking here.

But also, and I mean it really honestly:
I felt it was a really good idea to credit *Mistral* for its work. I have not done it for *the argument* or something, it really felt like co-working. Somehow.

Sht. What am I talking about?!

## 2026-11-29b: This is not a crate (but a cat)

Have renamed the titles of the generated games.  
Yes, I like this. It's less a reflection on the power of LLMs, but on the materiality of games. 

Slowly an other idea is taking shape: the cat!

I like this idea more and more, it has many intertextual connections, I need to understand them better first.  
I want Bitsy to *glitch* through the game. At first, I thought it could be a Bitsy-sign on the wall of each room (that shows the number of the rooms), or a *glitch* on the wall ("Is this a glitch? Do I see Bitsy?").  
But then: the cat!  
Is it a perfect match?
Bitsy has an iconic cat, even in its tutorial. But also: [The Matrix - Déjà Vu (YouTube)](https://www.youtube.com/watch?v=z_KmNZNT5xw).

Is this too good? Or too simple?

## 2026-11-29c: Deep Blue?

Was I really needed to tell you how you could improve your algorithm? I get it, raw power seemed to be enough here, but isn't this also about: thinking?

Is this still Garry Kasparov vs. Deep Blue?

## 2026-11-29d: A lot of cats

### Thinking

Ok, let me think first.

What I want to have is a cat in Bitsy that walks around between the rooms and glitches through the matrix into the PuzzleScript reality? Not sure, the cat in Bitsy is just sits around and doesn't move (that's the main point of this project, that objects in Bitsy don't move).

But then, following this logic: a cat in every room? Makes sense. Lots of cats, as many as they are rooms. With different colors and names? The Bitsy tutorial level just says "I'm a cat". I could have a text file with some cat names in it. 

Where should they be? Always on the same spot, or in a different place in each room? Will need to check if the color change is enough to show the glitch effect.

### After the implementation

Yess, this feels quite right now, the right amount of *glitch*. But also frustrating, that I can't reach some of the cats.

### Is this it?

And this suddenly feels very finished. Lets see. It is very conceptual.

## 2026-11-30: Context?

I showed it to a few people, fast. Nobody *got* it immediately. After a short explanation: better.

This is VERY conceptional. It is not even a game. It's a work of... no, I will not go there. But you sure  need to know Bitsy and Puzzle Script for it... do you?

Yes, this is in *in itself* not really closed. Maybe that's what an *artist statement* is good for? Or does this need to be a *series*, to contextualise each individual piece well (PS in Bitsy, PS in Twine, Twine in Bitsy, etc.)?

By writing to Haniyeh I have just written down:

> Its reality distortion.  
This is in a way not possible in Bitsy. It's faking Puzzle Script with a LOT of Bitsy rooms. In a way a real glitch game. Two realities. 

I like the *two realities* part. 

And I like the cats.  
Can you pet the cat? Yes.
