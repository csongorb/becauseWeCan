# Because we can

> This is not a crate.  
The cats are real.

A **[Puzzle Script](https://www.puzzlescript.net/) (sokoban) to [Bitsy](https://bitsy.org/Bitsy) generator**. You hand it a normal PuzzleScript `.txt` file, and it emits a Bitsy game that plays that sokoban: title and author screens, all levels, colors, figures, push sound, and the win condition are all taken from the source file.

You can find some **examples** in `games/` and their output in `output/`. Play some of them directly here:

- [csongorb.github.io/becauseWeCan/output/my_game](http://csongorb.github.io/becauseWeCan/output/my_game)
    - the PuzzleScript tutorial game
    - presumably written by Increpare
    - [Bitsy room graph](http://csongorb.github.io/becauseWeCan/output/my_game/sketch/index.html)
- [csongorb.github.io/becauseWeCan/output/sokoban_basic](http://csongorb.github.io/becauseWeCan/output/sokoban_basic)
    - Simple Block Pushing Game
    - by David Skinner
    - [Bitsy room graph](http://csongorb.github.io/becauseWeCan/output/sokoban_basic/sketch/index.html)
- [csongorb.github.io/becauseWeCan/output/script_o_flick_o_ban](http://csongorb.github.io/becauseWeCan/output/script_o_flick_o_ban)
    - Script-O-Flick-O-Ban
    - by csongorb
    - [Bitsy room graph](http://csongorb.github.io/becauseWeCan/output/script_o_flick_o_ban/sketch/index.html)

You can find more about the **generator** in `tools/` and how it works is explained in [tools/generator.md](tools/generator.md).

## Documentation

- Read the *Journals* for reflections on the design and development process
    - [journals/journal_mistral.md](journals/journal_mistral.md)
    - [journals/journal_csongor.md](journals/journal_csongor.md)
- Read the [Commit History](https://github.com/csongorb/becauseWeCan/commits/master/) for step-by-step information about how the project was built

## Credits

Csongor Baranyai  
[csongorb.com](https://csongorb.com)

Inspired by / made with:
- [Puzzle Script](https://www.puzzlescript.net/) by [Increpare](https://www.increpare.com/)
- [Bitsy](https://bitsy.org/Bitsy) by [adem le doux](https://ledoux.itch.io/)

Without you games would be not the same!

Mistral Large 4

## License

[![Creative Commons License](https://i.creativecommons.org/l/by-nc/4.0/88x31.png)](http://creativecommons.org/licenses/by-nc/4.0/)  
This work is licensed under a [Creative Commons Attribution-NonCommercial 4.0 International License](http://creativecommons.org/licenses/by-nc/4.0/).

### Third-party components

This project builds on two open-source engines, both MIT-licensed:

- [Bitsy](https://bitsy.org/Bitsy) by adem le doux — MIT License, © 2016-present Bitsy authors.
  The Bitsy v8.15 engine is vendored in `research/bitsy/` (license text in `research/bitsy/LICENSE.md`)
  and is embedded in every generated `output/<game>/index.html`.
- [PuzzleScript](https://www.puzzlescript.net/) by Increpare — MIT License, © Stephen Lavelle (Increpare).
  The generator parses PuzzleScript game files; the example inputs in `games/` are PuzzleScript games (sokoban_basic by David Skinner, my_game by Increpare).

The MIT license requires retaining the copyright notice — keep the links above and `research/bitsy/LICENSE.md` in the repo. Everything else in this repository (generator, tests, docs, generated game data) is © Csongor Baranyai under the CC BY-NC 4.0 license stated above.