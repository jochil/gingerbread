# The Gingerbread manual

Gingerbread is a small language for Advent of Code. You write your solution as short English
sentences in `dayNN.gb`, and `gb` turns it into a plain, readable `dayNN.py` next to it. The Python
looks hand-written, uses only the standard library, and keeps every sentence as a comment above the
code it became. So you can always read what happened, and drop down to Python whenever you like.

```gingerbread
This is the tale of day 1, 2025.
Note: a safe's dial starts at 50; count how often a rotation leaves it at 0.
The elves unwrapped the gifts as lines called rotations.

Part one:
    Let dial be 50.
    0 is called zeros.
    For each rotation in rotations:
        Let clicks be the number in rotation.
        If rotation starts with "L":
            dial is now (dial minus clicks) modulo 100.
        Otherwise:
            dial is now (dial plus clicks) modulo 100.
        If dial is 0:
            Increase zeros.
    Santa receives a star for zeros.
```

New to Gingerbread? The [tutorial](TUTORIAL.md) teaches it step by step, in 13 short lessons with
exercises.

This manual covers the whole language: milestones **M1** to **M4** are complete (sacks, chimneys,
workshops and spans, recipes, string patterns, `Unpack` and `Swap`, floorplans, the `Search` block,
garlands, families, maps of roads, combinatoric loops, loops over states, binary search and
polygons). Everything in a `gingerbread` block in this file is tested: it transpiles, and where an
input is shown, it prints exactly the output shown.

Contents:

1. [Quick start](#quick-start)
2. [A 10-minute tour](#a-10-minute-tour)
3. [Examples](#examples): [simple programs](#simple-programs) and
   [past Advent of Code puzzles](#past-advent-of-code-puzzles)
4. [How a program is built](#how-a-program-is-built)
5. [Cheat sheet](#cheat-sheet), including [loops over states](#loops-over-states),
   [sacks](#sacks-stacks), [chimneys](#chimneys-queues), [garlands](#garlands-rotating-lists),
   [workshops](#workshops-priority-queues), [spans](#spans-inclusive-ranges),
   [families](#families-union-find) and [maps of roads](#maps-of-roads-graphs)
6. [Reading messy input](#reading-messy-input): [patterns](#patterns),
   [`matches`](#whole-lines-matches), [`Read … as`](#reading-a-line-you-know-read--as),
   [scanning](#scanning-for-each-match-of-and-every-match-of) and [`Unpack` and `Swap`](#unpack-and-swap)
7. [Recipes](#recipes)
8. [Floorplans](#floorplans): [finding places](#finding-places),
   [turning and flipping the grid](#turning-and-flipping-the-grid), [arrows](#arrows) and
   [a guard on patrol](#example-a-guard-on-patrol)
9. [Searching](#searching): [the short form](#the-short-form), [the full block](#the-full-block),
   [the shortest way](#the-shortest-way), [the cheapest way](#the-cheapest-way),
   [every reachable state](#every-reachable-state), [every way](#every-way),
   [remembering the path](#remembering-the-path) and [roads](#roads-as-a-search-space)
10. [More algorithms](#more-algorithms): [binary search](#binary-search) and [polygons](#polygons)
11. [Phrasebook: Python → Gingerbread](#phrasebook-python--gingerbread)
12. [Errors and how to fix them](#errors-and-how-to-fix-them)
13. [The gb command](#the-gb-command)
14. [Highlighting in VS Code](#highlighting-in-vs-code)
15. [What's next](#whats-next)

## Quick start

### Install

Gingerbread needs Python 3.11 or newer and has no dependencies. Install the `gb` command with
[uv](https://docs.astral.sh/uv/):

```sh
uv tool install "gingerbread[aocd] @ git+https://github.com/jochil/gingerbread"
```

The `[aocd]` part adds [aocd](https://github.com/wimglenn/advent-of-code-data), which `gb new` uses
to download your puzzle input. Leave it out if you'd rather save the input files yourself.
`pipx install` works the same way.

### Set up a workspace

Go to the folder for your Advent of Code solutions (an empty one is fine) and run:

```sh
gb init
```

This writes `gingerbread.toml`, which marks the folder as a workspace, and `template.gb`, the
starting point for each new day. `gb` finds the workspace from any folder inside it. Each day lives
in its own folder, `YEAR/dayNN/`. Files that already exist are never overwritten.

Puzzle inputs are personal, and Advent of Code asks you not to share them. If the workspace is a
git repository, add `input` and `input_*` to its `.gitignore`.

### Start a new day

```sh
gb new 2025 1
```

This creates `2025/day01/` and downloads `input` and `input_example1`, `input_example2`, … with
aocd (set your AoC session token first, as the aocd documentation describes). It copies `template.gb` to `day01.gb`
with the day and year filled in, and builds `day01.py`. Files that already exist are never
overwritten; each one is skipped with a note.

The fresh `day01.gb` is a complete program that answers the number of input lines for both parts:

```gingerbread
This is the tale of day 1, 2025.
The elves unwrapped the gifts as lines called rows.

Part one:
    Santa receives a star for the size of rows.

Part two:
    Santa receives a star for the size of rows.
```

### Edit and run

Open `2025/day01/day01.gb`, write your solution, and run it on the first example:

```sh
cd 2025/day01
gb run --example 1      # builds day01.py, runs it on input_example1
gb run                  # the same on your real input
```

From anywhere else in the workspace, name the day instead: `gb run 2025 1 --example 1`. The output looks
like a hand-written solution's. For 2025 day 7, `gb run 2025 7 --example 1` prints:

```text
part1: 21
part2: 40
```

### Run on PyPy

For brute-force days, add `--pypy`: `gb run 2025 1 --pypy` runs `day01.py` on PyPy 3.11
instead of CPython. Install PyPy once with `uv python install pypy@3.11`; see
[The gb command](#the-gb-command).

### Rerun on every save

```sh
gb watch --example 1    # inside 2025/day01; or: gb watch 2025 1 --example 1
```

Each time you save `day01.gb`, the screen is cleared, and the file is rebuilt and run on
`input_example1`. Leave out `--example` to use `input`. Errors are shown in place, and Ctrl-C stops
watching.

### The generated dayNN.py, and dropping down to Python

`day01.py` has the usual shape of an Advent of Code solution: a `part1(lines)` and a `part2(lines)`
function and a main block that prints `part1: …` and `part2: …`. On top there is a `parse(lines)`
function for the shared setup. Each sentence of `day01.gb` appears as a comment, `# [L5] …`, above
the Python it became. `gb show` prints that Python without writing the file.

Line 1 of `day01.py` holds a hash of the rest of the file. That is how `gb` notices hand edits:

* You may edit `day01.py` freely, for example when a puzzle needs something Gingerbread cannot say.
  From then on, `gb run` and `gb watch` skip the build and run your edited file as it is, with a
  warning.
* `gb build` refuses to overwrite an edited file with
  `day01.py was edited by hand (or not generated by Gingerbread); use --force to overwrite`.
  `gb build --force` regenerates it and throws your edits away.
* `gb new` leaves an existing `dayNN.py` alone (for example one you wrote by hand). Run
  `gb build 2025 1 --force` if you want the Gingerbread version.

### When your solution crashes

`gb run` shows the sentence that caused the crash instead of a Python traceback, followed by the
Python error:

```text
day07.gb line 12: Santa receives a star for n divided by nobody.
ZeroDivisionError: integer division or modulo by zero
```

Anything printed before the crash, such as part 1's answer, still appears above it. Add `--trace`
(`gb run --example 1 --trace`) to also see the full Python traceback, which points into
`dayNN.py`. If you edited `dayNN.py` and removed its `# [Ln]` comments, `gb run` prints the plain
Python traceback. The exit code is always the solution's own.

## A 10-minute tour

Here is a whole solution, for 2025 day 1. A safe's dial shows the numbers 0 to 99 and starts at 50.
Each input line turns it left (`L`) or right (`R`) by some clicks. Part one counts how often a turn
ends on 0; part two counts every click that lands on 0.

```gingerbread
This is the tale of day 1, 2025.
The elves unwrapped the gifts as lines called rotations.

Part one:
    Let dial be 50.
    0 is called zeros.
    For each rotation in rotations:
        Let clicks be the number in rotation.
        If rotation starts with "L":
            dial is now (dial minus clicks) modulo 100.
        Otherwise:
            dial is now (dial plus clicks) modulo 100.
        If dial is 0:
            Increase zeros.
    Santa receives a star for zeros.

Part two:
    Let dial be 50.
    0 is called zeros.
    For each rotation in rotations:
        Let click be -1 if rotation starts with "L", otherwise 1.
        Repeat the number in rotation times:
            dial is now (dial plus click) modulo 100.
            If dial is 0:
                Increase zeros.
    Santa receives a star for zeros.
```

On the puzzle's example

```input
L68
L30
R48
L5
R60
L55
L1
L99
R14
L82
```

it prints

```output
part1: 3
part2: 6
```

Sentence by sentence:

* `This is the tale of day 1, 2025.` is the **header**. It is optional; `gb` warns if it disagrees
  with the folder the file is in.
* `The elves unwrapped the gifts as lines called rotations.` **unwraps** the input: `rotations` is
  the list of input lines, without their newlines. Other formats give you numbers, blocks or a
  grid (see [Unwrapping the input](#unwrapping-the-input)). Everything before `Part one:` is
  **shared setup**; both parts can use the names it creates.
* `Part one:` ends with a colon, so it **opens a block**: the lines below it, indented 4 spaces
  more, belong to it. Every sentence ends with `.`, or with `:` when it opens a block.
* `Let dial be 50.` and `0 is called zeros.` create **variables**. The two forms do the same thing;
  use whichever reads better.
* `For each rotation in rotations:` **loops** over a list. `rotation` is a new name, valid inside
  the loop.
* `the number in rotation` is the first whole number in a string, so `"L68"` gives `68`.
* `If rotation starts with "L":` … `Otherwise:` is a **condition** with two branches.
* `dial is now (dial minus clicks) modulo 100.` **changes** a variable that already exists. Word
  operators like `minus` and symbols like `-` mean the same; `modulo` never gives a negative result
  for a positive divisor, just like Python's `%`.
* `Increase zeros.` adds 1. `Increase zeros by 5.` adds 5.
* `Santa receives a star for zeros.` is the **answer** of the part: it returns from `part1`.
* In part two, `-1 if rotation starts with "L", otherwise 1` is a **conditional value**, and
  `Repeat N times:` runs its block N times.

The generated `day01.py` for part one looks like this:

```python
def part1(lines):
    rotations = parse(lines)
    # [L5] Let dial be 50.
    dial = 50
    # [L6] 0 is called zeros.
    zeros = 0
    # [L7] For each rotation in rotations:
    for rotation in rotations:
        # [L8] Let clicks be the number in rotation.
        clicks = ints(rotation)[0]
        # [L9] If rotation starts with "L":
        if rotation.startswith("L"):
            # [L10] dial is now (dial minus clicks) modulo 100.
            dial = (dial - clicks) % 100
        # [L11] Otherwise:
        else:
            # [L12] dial is now (dial plus clicks) modulo 100.
            dial = (dial + clicks) % 100
        # [L13] If dial is 0:
        if dial == 0:
            # [L14] Increase zeros.
            zeros += 1
    # [L15] Santa receives a star for zeros.
    return zeros
```

`ints` is a small helper that `gb` copies into the file because `the number in` needs it. A day
file never imports Gingerbread.

## Examples

Complete programs, each with its input and the output it prints. Every one is tested like the rest
of this manual, so you can copy one into a `dayNN.gb`, run it, and change it. The first section has
small classic exercises, the second section past Advent of Code puzzles on their official examples.
Both go from easy to harder.

### Simple programs

#### Sum and average

`as numbers called values` reads every whole number in the input, wherever it stands. `the sum of`,
`the least of` and `the greatest of` work on any list, and `divided by` rounds down, so the average
of these six numbers is a whole number.

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Santa receives a star for the sum of values.

Part two:
    Let mean be the sum of values divided by the size of values.
    The elves whisper "from", the least of values, "to", the greatest of values.
    Santa receives a star for mean.
```

```input
4 8 15
16 23 42
```

```output
part1: 108
from 4 to 42
part2: 18
```

#### FizzBuzz

The classic: say Fizz for multiples of 3, Buzz for multiples of 5, FizzBuzz for both, and the number
otherwise. It shows `If` … `Otherwise if` … `Otherwise`, `modulo`, and `whisper` for printing. The
answers count the Fizz-or-Buzz numbers and add up the plain ones, with `the count of … where` and
`the sum of … for each … where`.

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    For each n in values:
        If n modulo 15 is 0:
            The elves whisper "FizzBuzz".
        Otherwise if n modulo 3 is 0:
            The elves whisper "Fizz".
        Otherwise if n modulo 5 is 0:
            The elves whisper "Buzz".
        Otherwise:
            The elves whisper n.
    Santa receives a star for the count of n in values where n modulo 3 is 0 or n modulo 5 is 0.

Part two:
    Santa receives a star for the sum of n for each n in values where n modulo 3 is not 0 and n modulo 5 is not 0.
```

```input
1 3 5 7 9 10 15 22 30
```

```output
1
Fizz
Buzz
7
Fizz
Buzz
FizzBuzz
22
FizzBuzz
part1: 6
part2: 30
```

#### Counting vowels

A recipe counts the vowels in one text: `the characters of text` splits it into letters, and
`c is in "aeiou"` checks a letter against a string. Part two picks the line with the most vowels
with `the greatest of rows by …`, where `it` stands for each line in turn.

```gingerbread
The elves unwrapped the gifts as lines called rows.

To vowels of text:
    Report the count of c in the characters of text where c is in "aeiou".

Part one:
    Santa receives a star for the sum of vowels of row for each row in rows.

Part two:
    Santa receives a star for the greatest of rows by vowels of it.
```

```input
jingle bells
silent night
frosty the snowman
```

```output
part1: 10
part2: frosty the snowman
```

#### Reversing words

`the words of row` splits a line on spaces, `reversed` turns the list around and `joined by " "` glues
it back together. The parentheses matter: `the X of` takes the smallest value after it, so without
them `reversed` would apply to `row` itself, before `the words of` could split it.

```gingerbread
The elves unwrapped the gifts as lines called rows.

Part one:
    For each row in rows:
        The elves whisper (the words of row) reversed joined by " ".
    Santa receives a star for the sum of the size of the words of row for each row in rows.

Part two:
    Let backwards be (the characters of the first of rows) reversed joined by "".
    Santa receives a star for backwards.
```

```input
deck the halls
with boughs of holly
```

```output
halls the deck
holly of boughs with
part1: 7
part2: sllah eht kced
```

#### Palindromes

A line is a palindrome when it reads the same backwards. The recipe `mirrored of` reverses a text;
part one compares each line with its mirror, part two first drops the spaces with
`with " " replaced by ""`, so whole sentences count too.

```gingerbread
The elves unwrapped the gifts as lines called rows.

To mirrored of text:
    Report (the characters of text) reversed joined by "".

Part one:
    Santa receives a star for the count of row in rows where row is mirrored of row.

Part two:
    Let found be 0.
    For each row in rows:
        Let letters be row with " " replaced by "".
        If letters is mirrored of letters:
            The elves whisper row.
            Increase found.
    Santa receives a star for found.
```

```input
level
snow
step on no pets
racecar
never odd or even
santa
```

```output
part1: 3
level
step on no pets
racecar
never odd or even
part2: 4
```

#### Word frequency

A tally counts things: `Count word in seen.` adds one for each word, in shared setup, so both parts
can use it. `the 2 most common in seen` gives the top words with their counts, and `seen at word`
reads one count. Words that never appeared count 0, like Python's `Counter`.

```gingerbread
The elves unwrapped the gifts as text called story.
A tally called seen.
For each word in the words of story:
    Count word in seen.

Part one:
    Santa receives a star for the 2 most common in seen.

Part two:
    Santa receives a star for the count of word in seen where seen at word is 1.
```

```input
the elves wrap the gifts
and the reindeer eat the hay
and santa eats the cookies
```

```output
part1: [('the', 5), ('and', 2)]
part2: 9
```

#### A shopping list

Each line of the receipt says what was bought, how many and the price in cents. `Read row as …`
takes the line apart with a pattern, and its captures that are whole numbers become numbers. A ledger
with default 0 adds up the amount per item; part two lists it and picks the item bought most.

```gingerbread
The elves unwrapped the gifts as lines called receipt.
A ledger called basket with default 0.
Let spent be 0.
For each row in receipt:
    Read row as "{item}: {amount} at {price}".
    Increase basket at item by amount.
    Increase spent by amount times price.

Part one:
    Santa receives a star for spent.

Part two:
    For each item and amount in basket:
        The elves whisper item, amount.
    Santa receives a star for the greatest of the keys of basket by basket at it.
```

```input
milk: 2 at 99
bread: 1 at 250
apples: 6 at 30
milk: 1 at 99
```

```output
part1: 727
milk 3
bread 1
apples 6
part2: apples
```

#### Primes below N

The recipe `prime of n` tries every divisor up to the square root (`the square root of` rounds down)
and reports `no` as soon as one divides `n`. `For every n below limit:` counts from 0 up to
`limit - 1`. Part one collects the primes in a list, part two adds them up.

```gingerbread
The elves unwrapped the gifts as numbers called puzzle.
Let limit be the first of puzzle.

To prime of n:
    If n is less than 2:
        Report no.
    For every d from 2 to the square root of n:
        If n modulo d is 0:
            Report no.
    Report yes.

Part one:
    A list called primes.
    For every n below limit:
        If prime of n:
            Put n into primes.
    The elves whisper primes.
    Santa receives a star for the size of primes.

Part two:
    Let amount be 0.
    For every n below limit:
        If prime of n:
            Increase amount by n.
    Santa receives a star for amount.
```

```input
50
```

```output
[2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
part1: 15
part2: 328
```

#### Fibonacci, remembering

The textbook recursion calls itself twice per number, which takes forever for large `n`.
`, remembering` makes the recipe remember each answer, so `fib of 200` is instant. Note the
parentheses around the first call: [the last value of a call](#watch-out-the-last-value-of-a-call)
would otherwise swallow the `plus`.

```gingerbread
The elves unwrapped the gifts as numbers called wanted.

To fib of n, remembering:
    If n is less than 2:
        Report n.
    Report (fib of n minus 1) plus fib of n minus 2.

Part one:
    Santa receives a star for the list of fib of n for each n in wanted.

Part two:
    Santa receives a star for fib of 200.
```

```input
1 2 10 30
```

```output
part1: [1, 1, 55, 832040]
part2: 280571172992510140037611932413038677189525
```

#### Hot potato with a chimney

The elves stand in a circle and pass a hot potato; after a fixed number of passes, whoever holds it
leaves. A chimney is the circle: `Take` from the front and `Put` at the back passes the potato on.
The recipe takes the names and the number of passes, so both parts share it.

```gingerbread
The elves unwrapped the gifts as lines called names.

To winner of players and passes:
    Let circle be players as a chimney.
    While the size of circle is more than 1:
        Repeat passes times:
            Take holder from circle.
            Put holder into circle.
        Take loser from circle.
        The elves whisper loser, "is out".
    Take champion from circle.
    Report champion.

Part one:
    Santa receives a star for winner of names and 2.

Part two:
    Santa receives a star for winner of names and 7.
```

```input
Alabaster
Bushy
Pepper
Shinny
Sugarplum
Wunorse
```

```output
Pepper is out
Wunorse is out
Shinny is out
Bushy is out
Sugarplum is out
part1: Alabaster
Bushy is out
Sugarplum is out
Shinny is out
Alabaster is out
Wunorse is out
part2: Pepper
```

#### Balanced brackets with a sack

Openers go into a sack; each closer must match the opener on top, which `the top of waiting` shows
and `Take` removes. A ledger maps each closer to its opener. The recipe reports one of three
verdicts, and part two counts them all with `… as a tally`.

```gingerbread
The elves unwrapped the gifts as lines called rows.
Let partner be [(")", "("), ("]", "["), ("}", "{"), (">", "<")] as a ledger.

To verdict on text:
    A sack called waiting.
    For each c in the characters of text:
        If c is not in partner:
            Put c into waiting.
        Otherwise if waiting is empty or the top of waiting is not partner at c:
            Report "broken".
        Otherwise:
            Take opener from waiting.
    If waiting is empty:
        Report "balanced".
    Report "unfinished".

Part one:
    Santa receives a star for the count of row in rows where verdict on row is "balanced".

Part two:
    Let verdicts be (the list of verdict on row for each row in rows) as a tally.
    Santa receives a star for verdicts at "unfinished".
```

```input
([]{<>})
(]
{[()()]}
((
<{}>[]
)(
```

```output
part1: 3
part2: 1
```

#### A maze, with the short form of Search

`the place where maze shows "S"` finds the start, and one sentence finds the length of the shortest
way to `E`, stepping only up, down, left and right and never onto `#`. Part two uses the full
`Search` block for a flood fill: `every reachable state` gives every open place you can reach (see
[Searching](#searching)).

```gingerbread
The elves unwrapped the gifts as a floorplan called maze.
Let start be the place where maze shows "S".
Let goal be the place where maze shows "E".

Part one:
    The shortest way through maze from start to goal, avoiding "#", is called steps.
    Santa receives a star for steps.

Part two:
    Search maze for every reachable state, called reached:
        Starting from start.
        Avoiding "#".
    Santa receives a star for the size of reached.
```

```input
#########
#S..#...#
#.#.#.#.#
#.#...#E#
#.#####.#
#...#...#
#########
```

```output
part1: 12
part2: 23
```

### Past Advent of Code puzzles

Each puzzle is described in a sentence or two; read the full story on adventofcode.com. The input is
the puzzle's own example, and the answers are the puzzle's answers for it. Where the puzzle gives
none (such as 2024 day 11 after 75 blinks), the answer comes from a separate Python solution. More
puzzles are solved elsewhere in this manual: 2025 day 1 in [the tour](#a-10-minute-tour), 2025 day 5
under [spans](#spans-inclusive-ranges), 2025 day 4 and 2024 day 6 under [floorplans](#floorplans),
and 2025 day 11 under [recipes](#remembering) and [searching](#every-way).

#### 2024 day 1: Historian Hysteria

Two columns of numbers: part one pairs the smallest left number with the smallest right one, the
second smallest with the second smallest, and so on, and adds up the gaps. Part two multiplies each
left number by how often it appears on the right. It shows `number lines`, `sorted`, `paired with`
and a tally. `(rights sorted)` needs its parentheses: postfix forms apply left to right, so without
them `sorted` would sort the pairs.

```gingerbread
This is the tale of day 1, 2024.
The elves unwrapped the gifts as number lines called pairs.
Let lefts be the list of p at 0 for each p in pairs.
Let rights be the list of p at 1 for each p in pairs.

Part one:
    Let matched be lefts sorted paired with (rights sorted).
    Santa receives a star for the sum of the absolute of (a minus b) for each a and b in matched.

Part two:
    Let often be rights as a tally.
    Santa receives a star for the sum of a times often at a for each a in lefts.
```

```input
3   4
4   3
2   5
1   3
3   9
3   3
```

```output
part1: 11
part2: 31
```

#### 2021 day 1: Sonar Sweep

A list of depth readings: part one counts how often a reading is deeper than the one before. Part
two first adds up each three readings in a row, and counts how often such a sum grows.
`For every window w of 3 in` gives the threes, and one recipe counts the rises for both parts.

```gingerbread
This is the tale of day 1, 2021.
The elves unwrapped the gifts as numbers called depths.

To rises of values:
    Report the count of a in the windows of 2 in values where a at 1 is more than a at 0.

Part one:
    Santa receives a star for rises of depths.

Part two:
    A list called sums.
    For every window w of 3 in depths:
        Put the sum of w into sums.
    Santa receives a star for rises of sums.
```

```input
199
200
208
210
200
207
240
269
260
263
```

```output
part1: 7
part2: 5
```

#### 2020 day 1: Report Repair

Find the two expenses that add up to 2020 and multiply them; in part two, the three that do.
`For every pair` and `For every group … of 3` try each choice once, and the answer can be given
right inside the loop.

```gingerbread
This is the tale of day 1, 2020.
The elves unwrapped the gifts as numbers called expenses.

Part one:
    For every pair a and b in expenses:
        If a plus b is 2020:
            Santa receives a star for a times b.

Part two:
    For every group trio of 3 in expenses:
        If the sum of trio is 2020:
            Santa receives a star for the product of trio.
```

```input
1721
979
366
299
675
1456
```

```output
part1: 514579
part2: 241861950
```

#### 2023 day 1: Trebuchet?!

Each line hides digits among letters. Its calibration value is the two-digit number made of the
first and the last digit on the line; add them up. The digits are texts, so `plus` glues them
together, and `the number of` reads the two-digit text as a number. Part two of the puzzle comes with
a different example, so it is left out here.

```gingerbread
This is the tale of day 1, 2023.
The elves unwrapped the gifts as lines called document.

To calibration of row:
    Let found be the list of c for each c in the characters of row where c is in "0123456789".
    Let both be (the first of found) plus (the last of found).
    Report the number of both.

Part one:
    Santa receives a star for the sum of calibration of row for each row in document.
```

```input
1abc2
pqr3stu8vwx
a1b2c3d4e5f
treb7uchet
```

```output
part1: 142
part2: None
```

#### 2023 day 6: Wait For It

In each boat race, holding the button longer makes the boat faster but leaves less time to move.
Count the hold times that beat the record, and multiply the counts; in part two the digits of each
line form one long race. A recipe with two values (`for time and record`) does the counting, and
`joined by ""` with `the number in` glues the digits together.

```gingerbread
This is the tale of day 6, 2023.
The elves unwrapped the gifts as number lines called sheet.
Let durations be the first of sheet.
Let records be the last of sheet.

To winning holds for time and record:
    Let wins be 0.
    For every hold from 0 to time:
        If hold times (time minus hold) is more than record:
            Increase wins.
    Report wins.

Part one:
    Santa receives a star for the product of winning holds for t and r
            for each t and r in durations paired with records.

Part two:
    Let time be the number in durations joined by "".
    Let record be the number in records joined by "".
    Santa receives a star for winning holds for time and record.
```

```input
Time:      7  15   30
Distance:  9  40  200
```

```output
part1: 288
part2: 71503
```

#### 2024 day 3: Mull It Over

Corrupted memory hides `mul(a,b)` instructions; add up their products. In part two `don't()` turns
them off until the next `do()`. This uses the puzzle's second example, which has both; part one on
it still gives 161. Splitting by `"do()"` gives the stretches that start enabled, and the part of
each before any `"don't()"` is what counts. [Scanning](#scanning-for-each-match-of-and-every-match-of)
finds the instructions.

```gingerbread
This is the tale of day 3, 2024.
The elves unwrapped the gifts as text called memory.

To products of text:
    Let pairs be every match of "mul({a},{b})" in text.
    Report the sum of a times b for each a and b in pairs.

Part one:
    Santa receives a star for products of memory.

Part two:
    Let enabled be 0.
    For each piece in memory split by "do()":
        Let active be the first of (piece split by "don't()").
        Increase enabled by products of active.
    Santa receives a star for enabled.
```

```input
xmul(2,4)&mul[3,7]!^don't()_mul(5,5)+mul(32,64](mul(11,8)undo()?mul(8,5))
```

```output
part1: 161
part2: 48
```

#### 2023 day 2: Cube Conundrum

Each game lists handfuls of red, green and blue cubes taken from a bag. Part one adds up the IDs of
the games that fit a bag of 12 red, 13 green and 14 blue cubes. Part two finds the fewest cubes of
each colour that each game needs, and adds up their products. `Unpack … split by` removes the game label, `with … replaced
by` turns the handfuls into one list, and `Read … as` reads each `amount colour` pair into a ledger.

```gingerbread
This is the tale of day 2, 2023.
The elves unwrapped the gifts as lines called games.

To fewest cubes for game:
    Unpack game split by ": " into label and draws.
    A ledger called most with default 0.
    For each handful in (draws with ";" replaced by ",") split by ", ":
        Read handful as "{amount} {colour}".
        If amount is more than most at colour:
            most at colour is now amount.
    Report most.

Part one:
    Let possible be 0.
    For each game in games:
        Let most be fewest cubes for game.
        If most at "red" is at most 12 and most at "green" is at most 13 and most at "blue" is at most 14:
            Increase possible by the number in game.
    Santa receives a star for possible.

Part two:
    Let answer be 0.
    For each game in games:
        Let most be fewest cubes for game.
        Increase answer by most at "red" times most at "green" times most at "blue".
    Santa receives a star for answer.
```

```input
Game 1: 3 blue, 4 red; 1 red, 2 green, 6 blue; 2 green
Game 2: 1 blue, 2 green; 3 green, 4 blue, 1 red; 1 green, 1 blue
Game 3: 8 green, 6 blue, 20 red; 5 blue, 4 red, 13 green; 5 green, 1 red
Game 4: 1 green, 3 red, 6 blue; 3 green, 6 red; 3 green, 15 blue, 14 red
Game 5: 6 red, 1 blue, 3 green; 2 blue, 1 red, 2 green
```

```output
part1: 8
part2: 2286
```

#### 2023 day 4: Scratchcards

Each card has winning numbers and the numbers you have. Part one scores 1, 2, 4, … points by the
number of matches; in part two every match wins a copy of a following card, and copies win too.
`{_}` skips the card label, a stocking makes the matching quick, and `For each card at i` gives the
position, so copies can go into a list.

```gingerbread
This is the tale of day 4, 2023.
The elves unwrapped the gifts as lines called cards.

To winners on card:
    Read card as "{_}: {winning} | {mine}".
    Let wanted be (the numbers in winning) as a stocking.
    Report the count of n in the numbers in mine where n is in wanted.

Part one:
    Let points be 0.
    For each card in cards:
        Let hits be winners on card.
        If hits is more than 0:
            Increase points by 2 to the power of (hits minus 1).
    Santa receives a star for points.

Part two:
    Let copies be the list of 1 for each card in cards.
    For each card at i in cards:
        For every j from i plus 1 to i plus winners on card:
            Increase copies at j by copies at i.
    Santa receives a star for the sum of copies.
```

```input
Card 1: 41 48 83 86 17 | 83 86  6 31 17  9 48 53
Card 2: 13 32 20 16 61 | 61 30 68 82 17 32 24 19
Card 3:  1 21 53 59 44 | 69 82 63 72 16 21 14  1
Card 4: 41 92 73 84 69 | 59 84 76 51 58  5 54 83
Card 5: 87 83 26 28 32 | 88 30 70 12 93 22 82 36
Card 6: 31 18 13 56 72 | 74 77 10 23 35 67 36 11
```

```output
part1: 13
part2: 30
```

#### 2024 day 2: Red-Nosed Reports

A report is safe when its levels only rise or only fall, by 1 to 3 at each step. Part two forgives
one bad level. `the windows of 2 in levels` gives neighbouring pairs, `every … where … is between`
checks all the steps, and `levels without item i` drops one level.

```gingerbread
This is the tale of day 2, 2024.
The elves unwrapped the gifts as number lines called reports.

To safe of levels:
    Let steps be the list of b minus a for each a and b in the windows of 2 in levels.
    Let rising be every s in steps where s is between 1 and 3.
    Let falling be every s in steps where s is between -3 and -1.
    Report rising or falling.

To almost safe of levels:
    For every i below the size of levels:
        If safe of levels without item i:
            Report yes.
    Report no.

Part one:
    Santa receives a star for the count of r in reports where safe of r.

Part two:
    Santa receives a star for the count of r in reports where almost safe of r.
```

```input
7 6 4 2 1
1 2 7 8 9
9 7 6 2 1
1 3 2 4 5
8 6 4 4 1
1 3 6 7 9
```

```output
part1: 2
part2: 4
```

#### 2025 day 2: Gift Shop

The input is one line of ID ranges such as `11-22`. An ID is fake when its digits are one block
written twice (`6464`), and in part two when they are one block written two or more times
(`121212`); add up the fake IDs in all ranges. `the whole numbers in` reads `11-22` as 11 and 22
(`the numbers in` would make the 22 negative), and a text `times` a number repeats it.

```gingerbread
This is the tale of day 2, 2025.
The elves unwrapped the gifts as text called puzzle.
Let ranges be the list of the whole numbers in piece for each piece in puzzle split by ",".

To repeats of id and parts:
    Let label be the text of id.
    If the size of label modulo parts is not 0:
        Report no.
    Let block be the first (the size of label divided by parts) of label.
    Report label is block times parts.

To silly of id:
    For every parts from 2 to the size of the text of id:
        If repeats of id and parts:
            Report yes.
    Report no.

Part one:
    Let found be 0.
    For each lo and hi in ranges:
        For every id from lo to hi:
            If repeats of id and 2:
                Increase found by id.
    Santa receives a star for found.

Part two:
    Let found be 0.
    For each lo and hi in ranges:
        For every id from lo to hi:
            If silly of id:
                Increase found by id.
    Santa receives a star for found.
```

```input
11-22,95-115,998-1012,1188511880-1188511890,222220-222224,1698522-1698528,446443-446449,38593856-38593862,565653-565659,824824821-824824827,2121212118-2121212124```

```output
part1: 1227775554
part2: 4174379265
```

#### 2024 day 7: Bridge Repair

Each line has a test value and some numbers. Can operators between the numbers, worked out from left
to right, make the test value? Part one has `+` and `*`; part two adds `||`, which glues two numbers
together (`12 || 345` is `12345`). Add up the test values that can be made. `For every choice ops of
N from` tries every row of N operators.

```gingerbread
This is the tale of day 7, 2024.
The elves unwrapped the gifts as number lines called equations.

To result of values and ops:
    Let value be the first of values.
    For each op at i in ops:
        Let next-value be values at (i plus 1).
        If op is "+":
            Increase value by next-value.
        Otherwise if op is "*":
            Multiply value by next-value.
        Otherwise:
            Let digits-text be (the text of value) plus (the text of next-value).
            value is now the number of digits-text.
    Report value.

To calibration of equation and symbols:
    Let goal be the first of equation.
    Let values be the rest of equation.
    For every choice ops of the size of values minus 1 from symbols:
        If result of values and ops is goal:
            Report goal.
    Report 0.

Part one:
    Santa receives a star for the sum of calibration of e and ["+", "*"] for each e in equations.

Part two:
    Santa receives a star for the sum of calibration of e and ["+", "*", "||"] for each e in equations.
```

```input
190: 10 19
3267: 81 40 27
83: 17 5
156: 15 6
7290: 6 8 6 15
161011: 16 10 13
192: 17 8 14
21037: 9 7 18 13
292: 11 6 16 20
```

```output
part1: 3749
part2: 11387
```

#### 2015 day 9: All in a Single Night

Santa visits every town exactly once and may start and end anywhere. Find the shortest and the
longest route. A map of roads holds the distances, and `For every order` tries every route:
`the places of towns` lists the towns, and `For every window leg of 2` walks a route town by town.

```gingerbread
This is the tale of day 9, 2015.
The elves unwrapped the gifts as lines called rows.
A map of roads called towns.
For each row in rows:
    Read row as "{here} to {there} = {miles}".
    Add a road from here to there of length miles both ways to towns.
A list called routes.
For every order tour of the places of towns:
    Let trip be 0.
    For every window leg of 2 in tour:
        Increase trip by the length of road from leg at 0 to leg at 1 in towns.
    Put trip into routes.

Part one:
    Santa receives a star for the least of routes.

Part two:
    Santa receives a star for the greatest of routes.
```

```input
London to Dublin = 464
London to Belfast = 518
Dublin to Belfast = 141
```

```output
part1: 605
part2: 982
```

#### 2023 day 9: Mirage Maintenance

Predict the next value of a sequence by taking differences until they are all zero, then adding back
up. A recipe that calls itself says exactly that. Part two predicts the value before the first, which
is the next value of the reversed sequence.

```gingerbread
This is the tale of day 9, 2023.
The elves unwrapped the gifts as number lines called histories.

To next value of history:
    If every x in history where x is 0:
        Report 0.
    Let steps be the list of b minus a for each a and b in the windows of 2 in history.
    Report the last of history plus next value of steps.

Part one:
    Santa receives a star for the sum of next value of h for each h in histories.

Part two:
    Santa receives a star for the sum of next value of h reversed for each h in histories.
```

```input
0 3 6 9 12 15
1 3 6 10 15 21
10 13 16 21 30 45
```

```output
part1: 114
part2: 2
```

#### 2025 day 3: Lobby

Each line is a bank of batteries, one digit each. Turn on exactly 2 (part one) or 12 (part two),
keeping their order, so that their digits make the largest number. The greedy choice picks the
largest digit that still leaves enough batteries to its right. It shows `the digits of`, `items … to
… of`, `the position of … in` on a list, and a `down to` loop.

```gingerbread
This is the tale of day 3, 2025.
The elves unwrapped the gifts as lines called banks.

To joltage of bank and picks:
    Let digits be the digits of bank.
    Let best be 0.
    Let start be 0.
    For every still from picks minus 1 down to 0:
        Note: leave enough batteries to the right for the picks still to come.
        Let window be items start to the size of digits minus 1 minus still of digits.
        Let pick be the greatest of window.
        Increase start by the position of pick in window plus 1.
        best is now best times 10 plus pick.
    Report best.

Part one:
    Santa receives a star for the sum of joltage of bank and 2 for each bank in banks.

Part two:
    Santa receives a star for the sum of joltage of bank and 12 for each bank in banks.
```

```input
987654321111111
811111111111119
234234234234278
818181911112111
```

```output
part1: 357
part2: 3121910778619
```

#### 2025 day 7: Laboratories

A beam starts at `S` and falls down; each splitter `^` sends it on to the left and to the right. Part
one counts the splits, with a stocking of beam columns per row. Part two counts the timelines: a
tally adds up how many ways reach each column, and `the total of` sums them.

```gingerbread
This is the tale of day 7, 2025.
The elves unwrapped the gifts as lines called rows.
Let start be the position of "S" in the first of rows.

Part one:
    A stocking called beams holds start.
    0 is called splits.
    For each row in rows:
        A stocking called next-beams.
        For each beam in beams:
            If row at beam is "^":
                Increase splits.
                Put beam minus 1 into next-beams.
                Put beam plus 1 into next-beams.
            Otherwise:
                Put beam into next-beams.
        beams is now next-beams.
    Santa receives a star for splits.

Part two:
    A tally called timelines holds start.
    For each row in rows:
        A tally called next-timelines.
        For each beam and ways in timelines:
            If row at beam is "^":
                Add ways to beam minus 1 in next-timelines.
                Add ways to beam plus 1 in next-timelines.
            Otherwise:
                Add ways to beam in next-timelines.
        timelines is now next-timelines.
    Santa receives a star for the total of timelines.
```

```input
.......S.......
...............
.......^.......
...............
......^.^......
...............
.....^.^.^.....
...............
....^.^...^....
...............
...^.^...^.^...
...............
..^...^.....^..
...............
.^.^.^.^.^...^.
...............
```

```output
part1: 21
part2: 40
```

#### 2023 day 8: Haunted Wasteland

Follow left/right turns, over and over, through a network of nodes, and count the steps from `AAA`
to `ZZZ`. In part two a ghost starts on every node ending in `A`; the puzzle's inputs are built so
that the answer is the `lcm` of each ghost's count. This example has only one start, so both parts
give the same answer. It shows `blocks`, `Read … as` into a ledger of pairs, and `Until`.

```gingerbread
This is the tale of day 8, 2023.
The elves unwrapped the gifts as blocks called notes.
Let turns be the first of notes at 0.
A ledger called network.
For each row in notes at 1:
    Read row as "{here} = ({lhs}, {rhs})".
    network at here is now (lhs, rhs).

To steps from start and goal:
    Let place be start.
    Let taken be 0.
    Until place ends with goal:
        Let turn be turns at (taken modulo the size of turns).
        place is now network at place at (0 if turn is "L", otherwise 1).
        Increase taken.
    Report taken.

Part one:
    Santa receives a star for steps from "AAA" and "ZZZ".

Part two:
    Let starts be the list of k for each k in the keys of network where k ends with "A".
    Santa receives a star for the lcm of the list of steps from s and "Z" for each s in starts.
```

```input
LLR

AAA = (BBB, BBB)
BBB = (AAA, ZZZ)
ZZZ = (ZZZ, ZZZ)
```

```output
part1: 6
part2: 6
```

#### 2023 day 7: Camel Cards

Rank poker-like hands, first by their kind (five of a kind, four of a kind, …) and then card by card,
and add up each bid times its rank. In part two `J` is a joker that copies the most common card. A
tally of the cards, with its counts sorted, says the kind, and `sorted by` with a recipe orders the
hands: Python compares the `(shape, ranks)` pairs item by item.

```gingerbread
This is the tale of day 7, 2023.
The elves unwrapped the gifts as lines called rows.
Let plays be the list of the words of row for each row in rows.

To strength of hand:
    Let shape be (the values of (hand as a tally)) sorted descending.
    Let ranks be the list of the position of c in "23456789TJQKA"
            for each c in the characters of hand.
    Report (shape, ranks).

To joker strength of hand:
    Note: a joker joins whichever card the hand already has most of.
    Let cards be hand as a tally.
    Let jokers be cards at "J".
    Remove "J" from cards.
    Let shape be (the values of cards) sorted descending.
    If shape is empty:
        shape is now [jokers].
    Otherwise:
        Increase shape at 0 by jokers.
    Let ranks be the list of the position of c in "J23456789TQKA"
            for each c in the characters of hand.
    Report (shape, ranks).

To winnings of ranked:
    Let won be 0.
    For each play at i in ranked:
        Unpack play into hand and bid.
        Increase won by (i plus 1) times the number in bid.
    Report won.

Part one:
    Santa receives a star for winnings of plays sorted by strength of the first of it.

Part two:
    Santa receives a star for winnings of plays sorted by joker strength of the first of it.
```

```input
32T3K 765
T55J5 684
KK677 28
KTJJT 220
QQQJA 483
```

```output
part1: 6440
part2: 5905
```

#### 2025 day 6: Trash Compactor

A worksheet holds math problems side by side, with `+` or `*` at the bottom. Part one reads the
numbers in rows; part two reads each column of characters from top to bottom as one number, going
from the right. Lines differ in length, so the column uses a conditional value: `row at col if col is
less than the size of row, otherwise " "`.

```gingerbread
This is the tale of day 6, 2025.
The elves unwrapped the gifts as lines called sheet.
Let number-rows be the size of sheet minus 1.
Let signs be the words of the last of sheet.

To solve with sign and values:
    If sign is "+":
        Report the sum of values.
    Report the product of values.

Part one:
    Let table be the list of the numbers in row for each row in the first number-rows of sheet.
    Let answer be 0.
    For each sign at i in signs:
        Increase answer by solve with sign and the list of row at i for each row in table.
    Santa receives a star for answer.

Part two:
    Note: read the sheet column by column, from the right.
    Let width be the greatest of the size of row for each row in sheet.
    Let answer be 0.
    A list called waiting.
    For every col from width minus 1 down to 0:
        Let column be the list of (row at col if col is less than the size of row, otherwise " ")
                for each row in sheet.
        Let digits be ((the first number-rows of column) joined by "") trimmed.
        If digits is "":
            Skip.
        Put the number in digits into waiting.
        If the last of column is not " ":
            Increase answer by solve with the last of column and waiting.
            waiting is now [].
    Santa receives a star for answer.
```

```input
123 328  51 64 
 45 64  387 23 
  6 98  215 314
*   +   *   +  
```

```output
part1: 4277556
part2: 3263827
```

#### 2023 day 5: If You Give A Seed A Fertilizer

An almanac of maps moves each seed number through soil, fertilizer and so on, to a location; each map
line shifts one range of numbers. Part one finds the lowest location of the seeds. In part two the
seeds come as ranges, so this solution walks backwards from location 0 up until it lands in a seed
range. That is quick for the example, but slow on a real input. It shows `read as number lines`
for a block, spans with `is within`, and `reversed`.

```gingerbread
This is the tale of day 5, 2023.
The elves unwrapped the gifts as blocks called almanac.
Let seeds be the numbers in the first of the first of almanac.
Let maps be the list of (the rest of block) read as number lines
        for each block in the rest of almanac.

To location of seed:
    Let x be seed.
    For each rules in maps:
        For each rule in rules:
            Unpack rule into target, source and reach.
            If x is within the span from source to (source plus reach minus 1):
                x is now x minus source plus target.
                Stop.
    Report x.

To origin of spot:
    Note: the same walk backwards, from a location to the seed it came from.
    Let x be spot.
    For each rules in maps reversed:
        For each rule in rules:
            Unpack rule into target, source and reach.
            If x is within the span from target to (target plus reach minus 1):
                x is now x minus target plus source.
                Stop.
    Report x.

Part one:
    Santa receives a star for the least of location of s for each s in seeds.

Part two:
    A list called ranges.
    For every i below the size of seeds divided by 2:
        Let lo be seeds at (2 times i).
        Put the span from lo to (lo plus seeds at (2 times i plus 1) minus 1) into ranges.
    Let lowest be 0.
    Repeat forever:
        Let seed be origin of lowest.
        If any r in ranges where seed is within r:
            Stop.
        Increase lowest.
    Santa receives a star for lowest.
```

```input
seeds: 79 14 55 13

seed-to-soil map:
50 98 2
52 50 48

soil-to-fertilizer map:
0 15 37
37 52 2
39 0 15

fertilizer-to-water map:
49 53 8
0 11 42
42 0 7
57 7 4

water-to-light map:
88 18 7
18 25 70

light-to-temperature map:
45 77 23
81 45 19
68 64 13

temperature-to-humidity map:
0 69 1
1 0 69

humidity-to-location map:
60 56 37
56 93 4
```

```output
part1: 35
part2: 46
```

#### 2024 day 11: Plutonian Pebbles

At each blink a stone marked 0 becomes 1, a stone with an even number of digits splits in two, and
any other is multiplied by 2024. Count the stones after 25 and after 75 blinks. Stones never affect
each other, so a remembering recipe counts what one stone becomes, and the 75 blinks finish at once.
`the first half of label` takes the first `half` characters of the number's text.

```gingerbread
This is the tale of day 11, 2024.
The elves unwrapped the gifts as numbers called stones.

To pebbles from stone and blinks, remembering:
    If blinks is 0:
        Report 1.
    If stone is 0:
        Report pebbles from 1 and blinks minus 1.
    Let label be the text of stone.
    Let half be the size of label divided by 2.
    If the size of label modulo 2 is 0:
        Let head be pebbles from the number in the first half of label and blinks minus 1.
        Let tail be pebbles from the number in the last half of label and blinks minus 1.
        Report head plus tail.
    Report pebbles from stone times 2024 and blinks minus 1.

Part one:
    Santa receives a star for the sum of pebbles from s and 25 for each s in stones.

Part two:
    Santa receives a star for the sum of pebbles from s and 75 for each s in stones.
```

```input
125 17
```

```output
part1: 55312
part2: 65601038650482
```

#### 2024 day 5: Print Queue

Rules like `47|53` say that page 47 must be printed before page 53. Part one adds up the middle page
of each update that already follows the rules; part two puts the other updates in order and adds up
their middle pages. For each update, a map of roads holds the rules between its own pages, and
`the order of before by dependencies` gives the right order.

```gingerbread
This is the tale of day 5, 2024.
The elves unwrapped the gifts as blocks called sections.
Let rules be sections at 0 read as number lines.
Let updates be sections at 1 read as number lines.

To ordered pages of update:
    A map of roads called before.
    For each earlier and later in rules:
        If earlier is in update and later is in update:
            Add a road from earlier to later to before.
    Report the order of before by dependencies.

Part one:
    Let found be 0.
    For each update in updates:
        If ordered pages of update is update:
            Increase found by update at (the size of update divided by 2).
    Santa receives a star for found.

Part two:
    Let found be 0.
    For each update in updates:
        Let fixed be ordered pages of update.
        If fixed is not update:
            Increase found by fixed at (the size of fixed divided by 2).
    Santa receives a star for found.
```

```input
47|53
97|13
97|61
97|47
75|29
61|13
75|53
29|13
97|29
53|29
61|53
97|53
61|29
47|13
75|47
97|75
47|61
75|61
47|29
75|13
53|13

75,47,61,53,29
97,61,53,29,13
75,29,13
75,97,47,61,53
61,13,29
97,13,75,29,47
```

```output
part1: 143
part2: 123
```

#### 2017 day 12: Digital Plumber

Each line says which programs a program talks to through pipes, both ways. Part one counts the
programs that program 0 can reach; part two counts the separate groups. The roads go into a map, for
a [search](#roads-as-a-search-space) without a next-states block, and into a family, for counting
groups.

```gingerbread
This is the tale of day 12, 2017.
The elves unwrapped the gifts as number lines called rows.
A map of roads called pipes.
A family called villages.
For each row in rows:
    For each other in the rest of row:
        Add a road from the first of row to other both ways to pipes.
        Join the first of row and other in villages.

Part one:
    Search pipes for every reachable state, called reached:
        Starting from 0.
    Santa receives a star for the size of reached.

Part two:
    Santa receives a star for the number of groups in villages.
```

```input
0 <-> 2
1 <-> 1
2 <-> 0, 3, 4
3 <-> 2, 4
4 <-> 2, 3, 6
5 <-> 6
6 <-> 4, 5
```

```output
part1: 6
part2: 2
```

#### 2025 day 8: Playground

Junction boxes hang in 3D space. Connect the closest pairs of boxes with lights, one pair after
another; connected boxes form circuits. Part one connects the 10 closest pairs and multiplies the
sizes of the three largest circuits. Part two keeps connecting until all boxes form one circuit, and
multiplies the X coordinates of the last pair. `For every pair` makes every link, and a family keeps
the circuits. The boxes become tuples, so the family can hold them, and the squared distance is
enough to sort the links.

```gingerbread
This is the tale of day 8, 2025.
The elves unwrapped the gifts as number lines called rows.
Let boxes be the list of (r at 0, r at 1, r at 2) for each r in rows.
A list called links.
For every pair a and b in boxes:
    Let gap be the sum of (p minus q) times (p minus q) for each p and q in a paired with b.
    Put (gap, a, b) into links.
Let ranked be links sorted.

Part one:
    Note: the example joins the 10 closest pairs, a real input 1000.
    Let circuits be boxes as a family.
    For each link in the first 10 of ranked:
        Unpack link into gap, a and b.
        Join a and b in circuits.
    Let sizes be (the list of the size of g for each g in the groups of circuits) sorted descending.
    Santa receives a star for the product of the first 3 of sizes.

Part two:
    Let circuits be boxes as a family.
    Let apart be the size of boxes.
    For each link in ranked:
        Unpack link into gap, a and b.
        If not a and b are related in circuits:
            Join a and b in circuits.
            Decrease apart.
            If apart is 1:
                Santa receives a star for a at 0 times b at 0.
```

```input
162,817,812
57,618,57
906,360,560
592,479,940
352,342,300
466,668,158
542,29,236
431,825,988
739,650,466
52,470,668
216,146,977
819,987,18
117,168,530
805,96,715
346,949,466
970,615,88
941,993,340
862,61,35
984,92,344
425,690,689```

```output
part1: 40
part2: 25272
```

#### 2018 day 9: Marble Mania

Elves take turns placing numbered marbles in a circle. Normally a marble goes in one place further
on; a marble whose number is a multiple of 23 is kept instead, together with the marble 7 places
back, and both count as points. What is the winner's score? A garland turns to the right spot in one
step. The input is the puzzle's list of example games, each line the number of players and the last
marble. Part two plays with 100 times as many marbles; the puzzle gives no answers for the examples,
so those come from a separate Python solution.

```gingerbread
This is the tale of day 9, 2018.
The elves unwrapped the gifts as number lines called games.

To high score for players and marbles:
    A garland called circle holds 0.
    A ledger called scores with default 0.
    For every marble from 1 to marbles:
        If marble modulo 23 is 0:
            Rotate circle by 7.
            Take prize from the back of circle.
            Increase scores at (marble modulo players) by marble plus prize.
            Rotate circle by -1.
        Otherwise:
            Rotate circle by -1.
            Put marble into circle.
    Report the greatest of the values of scores.

Part one:
    Santa receives a star for the list of high score for g at 0 and g at 1 for each g in games.

Part two:
    Santa receives a star for the list of high score for g at 0 and g at 1 times 100 for each g in games.
```

```input
9 players; last marble is worth 25 points
10 players; last marble is worth 1618 points
13 players; last marble is worth 7999 points
17 players; last marble is worth 1104 points
21 players; last marble is worth 6111 points
30 players; last marble is worth 5807 points
```

```output
part1: [32, 8317, 146373, 2764, 54718, 37305]
part2: [22563, 74765078, 1406506154, 20548882, 507583214, 320997431]
```

#### 2022 day 20: Grove Positioning System

Mix a list of numbers: each number, in its original order, moves forward or back in a circle by its
own value. Then add up the numbers 1000, 2000 and 3000 places after the 0. Part two multiplies every
number by a key and mixes 10 times. A garland makes a move three rotations: bring the number to the
front, take it out, turn the rest by its value, and put it back.

```gingerbread
This is the tale of day 20, 2022.
The elves unwrapped the gifts as numbers called message.

To grove sum of values and rounds:
    Note: tag each number with its place in the message, as the same number can come twice.
    A list called tagged.
    For each v at i in values:
        Put (i, v) into tagged.
    Let ring be tagged as a garland.
    Repeat rounds times:
        For each item in tagged:
            Rotate ring by negative the position of item in ring.
            Take moving from ring.
            Rotate ring by negative (item at 1).
            Put moving at the front of ring.
    Let numbers-now be the list of item at 1 for each item in ring.
    Let origin be the position of 0 in numbers-now.
    Report the sum of numbers-now at ((origin plus k) modulo the size of ring) for each k in [1000, 2000, 3000].

Part one:
    Santa receives a star for grove sum of message and 1.

Part two:
    Let decrypted be the list of v times 811589153 for each v in message.
    Santa receives a star for grove sum of decrypted and 10.
```

```input
1
2
-3
3
-2
0
4
```

```output
part1: 3
part2: 1623178306
```

#### 2020 day 11: Seating System

People sit down and get up in a waiting area until nothing changes. An empty seat fills when no
occupied seat is near; an occupied seat empties when too many are. In part one, near means the eight
neighbours and too many means 4; in part two it means the first seat seen in each of the eight
directions, and 5. `Repeat until grid stops changing:` runs the rounds. Each round looks at a copy of
the grid from before the round, so all seats change at once.

```gingerbread
This is the tale of day 11, 2020.
The elves unwrapped the gifts as a floorplan called hall.

To busy seats from spot, grid as a floorplan and far:
    Note: how many occupied seats someone on spot sees, next to them or (if far) along each line.
    Let busy be 0.
    For each heading in every direction:
        Let look be spot moved heading.
        While far and look is inside grid and grid shows "." at look:
            look is now look moved heading.
        If look is inside grid and grid shows "#" at look:
            Increase busy.
    Report busy.

To settled seats of grid as a floorplan, far and crowd:
    Repeat until grid stops changing:
        Let old be a copy of grid.
        For each spot in the places in old:
            Let busy be busy seats from spot, old and far.
            If old shows "L" at spot and busy is 0:
                grid at spot is now "#".
            Otherwise if old shows "#" at spot and busy is at least crowd:
                grid at spot is now "L".
    Report the size of the places in grid showing "#".

Part one:
    Santa receives a star for settled seats of hall, no and 4.

Part two:
    Santa receives a star for settled seats of hall, yes and 5.
```

```input
L.LL.LL.LL
LLLLLLL.LL
L.L.L..L..
LLLL.LL.LL
L.LL.LL.LL
L.LLLLL.LL
..L.L.....
LLLLLLLLLL
L.LLLLLL.L
L.LLLLL.LL
```

```output
part1: 37
part2: 26
```

#### 2023 day 14: Parabolic Reflector Dish

Round rocks `O` roll on a dish until they hit a cube rock `#` or the edge. Part one tilts the dish
north and adds up the load: each rock counts as many as there are rows from it to the south edge,
itself included. Part two runs a billion spin cycles (north, west, south, east). Rolling the rocks up (north), then
turning the grid right, done four times over, is one spin cycle, and `skipping cycles in dish` jumps over
the repeats.

```gingerbread
This is the tale of day 14, 2023.
The elves unwrapped the gifts as a floorplan called dish.

To roll up on grid as a floorplan:
    For every col below the width of grid:
        Let free be 0.
        For every row below the height of grid:
            If grid shows "#" at (row, col):
                free is now row plus 1.
            Otherwise if grid shows "O" at (row, col):
                grid at (row, col) is now ".".
                grid at (free, col) is now "O".
                Increase free.

To load on grid as a floorplan:
    Report the sum of the height of grid minus spot at 0 for each spot in the places in grid showing "O".

Part one:
    Roll up on dish.
    Santa receives a star for load on dish.

Part two:
    Repeat 1000000000 times, skipping cycles in dish:
        Repeat 4 times:
            Roll up on dish.
            dish is now dish turned right.
    Santa receives a star for load on dish.
```

```input
O....#....
O.OO#....#
.....##...
OO.#O....O
.O.....O#.
O.#..O.#.#
..O..#O..O
.......O..
#....###..
#OO..#....
```

```output
part1: 136
part2: 64
```

#### 2023 day 18: Lavaduct Lagoon

A dig plan steers a digger with directions and step counts, around a closed loop. How many squares
does the lagoon hold, the trench included? In part two, the real distance and direction hide in the
hex colour code. The corners make a polygon: the inner points plus the length of the trench count
every square, even when the numbers are huge.

```gingerbread
This is the tale of day 18, 2023.
The elves unwrapped the gifts as lines called plan.

To lagoon of moves as a list:
    Note: corners of the trench, plus how long the trench is; Pick's theorem adds the inside.
    Let spot be (0, 0).
    A list called corners.
    Let trench be 0.
    For each letter and steps in moves:
        spot is now spot moved the direction called letter by steps.
        Put spot into corners.
        Increase trench by steps.
    Report the inner points of polygon corners plus trench.

Part one:
    A list called moves.
    For each row in plan:
        Read row as "{letter} {steps} ({_})".
        Put (letter, steps) into moves.
    Santa receives a star for lagoon of moves.

Part two:
    A list called moves.
    For each row in plan:
        Note: the colour looks like (#70c710): five hex digits of steps, then the direction.
        Let colour be the last of the words of row.
        Let steps be 0.
        For each c in items 2 to 6 of colour:
            steps is now steps times 16 plus the position of c in "0123456789abcdef".
        Let letter be "RDLU" at the digit of colour at 7.
        Put (letter, steps) into moves.
    Santa receives a star for lagoon of moves.
```

```input
R 6 (#70c710)
D 5 (#0dc571)
L 2 (#5713f0)
D 2 (#d2c081)
R 2 (#59c680)
D 2 (#411b91)
L 5 (#8ceee2)
U 2 (#caa173)
L 1 (#1b58a2)
U 2 (#caa171)
R 2 (#7807d2)
U 3 (#a77fa3)
L 2 (#015232)
U 2 (#7a21e3)
```

```output
part1: 62
part2: 952408144115
```

#### 2024 day 18: RAM Run

Bytes fall onto a small memory grid, one per line, and block their square. Part one finds the fewest
steps from the top-left to the bottom-right corner after the first 12 bytes; part two finds the first
byte that cuts the way off. A search in a recipe answers "how far after N bytes?", and
`the smallest k … where … is nothing` finds the first N that blocks it by binary search. The places
here are `(x, y)` pairs, which `moved` handles just like `(row, col)`.

```gingerbread
This is the tale of day 18, 2024.
The elves unwrapped the gifts as lines called falling.
Note: the example's memory goes from 0 to 6, and its part one drops 12 bytes; a real input uses 70 and 1024.
Let edge be 6.
Let drops be the list of the whole numbers in row for each row in falling.

To escape with amount:
    Let fallen be the set of (d at 0, d at 1) for each d in the first amount of drops.
    Search fallen for the shortest way, called walk:
        A state is a place.
        Starting from (0, 0).
        The next states are:
            For each heading in the four directions:
                Go to place moved heading.
        Only where place at 0 is between 0 and edge and place at 1 is between 0 and edge and place is not in fallen.
        Stop when place is (edge, edge).
    Report walk.

Part one:
    Santa receives a star for escape with 12.

Part two:
    Let blocked be the smallest k from 1 to the size of falling where escape with k is nothing.
    Santa receives a star for falling at (blocked minus 1).
```

```input
5,4
4,2
4,5
3,0
2,1
6,3
2,4
1,5
0,6
3,3
2,6
5,1
1,2
5,5
2,5
6,5
1,4
0,4
6,4
1,1
6,1
1,0
0,5
1,6
2,0
```

```output
part1: 22
part2: 6,1
```

#### 2023 day 17: Clumsy Crucible

The [cheapest way](#the-cheapest-way) search from the Searching chapter, now with part two: an ultra
crucible must go at least 4 blocks straight before it turns or stops, and at most 10. The search sits
in a recipe whose values are the shortest and longest run, so one search serves both parts.

```gingerbread
This is the tale of day 17, 2023.
The elves unwrapped the gifts as a floorplan called city.

To heat loss on grid as a floorplan, shortest and longest:
    Search grid for the cheapest way, called heat:
        A state is a place, a heading and a run.
        Starting from the top-left of grid, east, 0.
        Starting from the top-left of grid, south, 0.
        The next states are:
            If run is at least shortest:
                For each turn in (heading turned left, heading turned right):
                    Go to place moved turn, turn, 1.
            If run is less than longest:
                Go to place moved heading, heading, run plus 1.
        Every step costs the digit of grid at place.
        Only where place is inside grid.
        Stop when place is the bottom-right of grid and run is at least shortest.
    Report heat.

Part one:
    Santa receives a star for heat loss on city, 1 and 3.

Part two:
    Santa receives a star for heat loss on city, 4 and 10.
```

```input
2413432311323
3215453535623
3255245654254
3446585845452
4546657867536
1438598798454
4457876987766
3637877979653
4654967986887
4564679986453
1224686865563
2546548887735
4322674655533
```

```output
part1: 102
part2: 94
```

## How a program is built

A program is a **tale**: an optional header, the unwrapping of the input, shared setup, then
`Part one:` and `Part two:`. `Part 1:` and `Part 2:` work too. A missing part returns `nothing`
(Python's `None`), so you can start with part one only.

```gingerbread
Note: shared setup runs again for each part, so a part may change these values safely.
The elves unwrapped the gifts as number lines called reports.
Let opening be the first of reports.

Part one:
    Santa receives a star for the sum of opening.
```

### Sentences, blocks and lines

* One sentence per line. A sentence ends with `.`. A sentence that ends with `:` opens a block: the
  following lines, indented exactly 4 spaces more. Indent with spaces, never tabs.
* A long sentence may go on over several lines: indent the next line further, and don't end the
  line before with `.` or `:`.
* A line starting with `Note:` is a comment. It is copied into the Python as a `#` comment.
* Blank lines don't matter.

```gingerbread
Let answer be the sum of x times x for each x in [1, 2, 3, 4, 5]
        where x is more than 2.
Note: answer is 50.
The elves whisper answer.
```

### Names

* A name is one word: lowercase letters and digits, starting with a letter. Inner hyphens are
  allowed: `next-beams` becomes `next_beams` in Python.
* Because of that, a symbolic minus needs spaces: `a - b`. `a-b` is a name.
* `Let NAME be …` and `… is called NAME` create a name or give it a new value. `NAME is now …` only
  works on a name that already exists, which catches typos.
* Each part has its own names, like a Python function. The names from shared setup are available
  in both parts. Blocks (`If`, loops) don't start a new scope.
* `a`, `b`, `i` and other short words are fine as names. Reserved words are not (see
  [Reserved words](#reserved-words)), and neither are the number words `zero` … `twelve`.
* If a name would clash with Python (a keyword, a builtin like `sum` or `list`, a module, or
  `lines`), `gb` adds an underscore in the Python: `sum` → `sum_`.

### Values

| Write | Means |
| -- | -- |
| `42`, `-3`, `1_000_000` | integers |
| `zero` … `twelve` | integers too (`Repeat three times:`) |
| `"text"` | a string; `\"` and `\n` work inside |
| `(1, 2)` | a tuple |
| `[1, 2, 3]` | a list |
| `yes` / `no`, also `nice` / `naughty` | `True` / `False` |
| `nothing` | `None` |

### Optional words

Articles (`the`, `a`, `an`) appear where the sentence forms expect them: `the size of xs`,
`A stocking called seen.`, `Santa receives a star for …`. A sentence may also start with a
**narrator**: `The elves`, `Santa`, `The Historian`, `Rudolph`, `They` or `We`, and then the verb may
take an -s or past form. `Then` at the start of a sentence is skipped. All of these mean the same:

```gingerbread
Let n be 1.
Increase n by 2.
Rudolph increases n by 2.
Then the elves increased n by 2.
```

### Unwrapping the input

`The elves unwrapped the gifts as FORMAT called NAME.` appears once, in shared setup. Which file is
read is not part of the program: `gb run` passes `input`, `gb run --example 1` passes
`input_example1`.

```gingerbread
The elves unwrapped the gifts as text called puzzle.
```

```gingerbread
The elves unwrapped the gifts as lines called rows.
```

```gingerbread
The elves unwrapped the gifts as blocks called sections.
```

```gingerbread
The elves unwrapped the gifts as numbers called values.
```

```gingerbread
The elves unwrapped the gifts as number lines called reports.
```

```gingerbread
The elves unwrapped the gifts as a floorplan called grid.
```

| Gingerbread | Python |
| -- | -- |
| `as text called puzzle` | `puzzle = "".join(lines).rstrip("\n")` |
| `as lines called rows` | `rows = [line.rstrip("\n") for line in lines]` |
| `as blocks called sections` | `sections = split_blocks(lines)` |
| `as numbers called values` | `values = [int(x) for x in re.findall(r"-?\d+", "".join(lines))]` |
| `as number lines called reports` | `reports = [ints(line) for line in lines]` |
| `as a floorplan called grid` | `grid = [list(line.rstrip("\n")) for line in lines if line.strip()]` |

* `text` is the whole input as one string. `lines` is a list of strings. `blocks` splits on blank
  lines; each block is a list of lines. `numbers` is every integer in the input, in order.
  `number lines` gives one list of integers per line. `a floorplan` is a grid: a list of rows, each a
  list of characters, and `grid at (row, col)` reads one place. See [Floorplans](#floorplans) for
  places, directions and neighbors.
* `numbers` and `the numbers in` read a `-` right before digits as a minus sign, so `"11-22"` gives
  `11` and `-22`. For ranges like that, use [`the whole numbers in`](#strings), which gives `11` and
  `22`.

**Inputs with sections.** `EXPR read as FORMAT` reads one block (or a string) again, in any format:

```gingerbread
The elves unwrapped the gifts as blocks called sections.
Let rules be sections at 0 read as number lines.
Let updates be sections at 1 read as lines.
Let picture be sections at 2 read as a floorplan.
```

```input
47|53
97|13

75,47,61
97,61,53

#.#
.#.
```

### Reserved words

These words belong to the sentence forms and cannot be names:

`is called now let be not in and or plus minus times divided exactly by modulo to power of at from
with for each every where if otherwise while until repeat stop skip report put into take remove
increase decrease multiply unpack swap search starting go costs only avoiding guessing remembering
part santa receives star whisper show yes no nice naughty nothing it count add rotate join holds
default priority front back top total size first last rest turned left right around items length
match matches read as below down the`

plus the kind names `list sack chimney workshop stocking ledger tally floorplan garland family roads
span`, the directions `north east south west north-east north-west south-east south-west`, and the
narrator words `elves historian santa rudolph they we`. Watch out for `total`, `count`, `size`,
`length`, `first`, `last`, `top` and `each`: they are tempting names. Try `amount`, `hits`, `n`,
`best`.

## Cheat sheet

Every group below shows sentences in context, then a table of each form and the Python it becomes.
In fragments like these, `rows` is the input unwrapped `as lines`.

### Variables

```gingerbread
Let n be 10.
3 is called step.
n is now n plus step.
Increase n.
Increase n by 2.
Decrease n by 1.
Multiply n by 2.
A list called xs holds 1, 2, 3.
xs at 0 is now n.
Increase xs at 1 by 5.
Let m be 1.
Swap n and m.
Unpack (4, 5) into lo and hi.
```

| Gingerbread | Python |
| -- | -- |
| `Let n be 10.` | `n = 10` |
| `3 is called step.` | `step = 3` |
| `n is now n plus step.` | `n = n + step` |
| `Increase n.` | `n += 1` |
| `Increase n by 2.` | `n += 2` |
| `Decrease n by 1.` | `n -= 1` |
| `Multiply n by 2.` | `n *= 2` |
| `xs at 0 is now n.` | `xs[0] = n` |
| `Increase xs at 1 by 5.` | `xs[1] += 5` |
| `Swap n and m.` | `n, m = m, n` |
| `Unpack (4, 5) into lo and hi.` | `lo, hi = (4, 5)` |

`Unpack` takes a list or tuple with exactly as many items as names: `Unpack the words of line into
a, b and c.`

Worked examples: [a shopping list](#a-shopping-list) and [2025 day 3](#2025-day-3-lobby).

### Maths

```gingerbread
Let a be 7.
Let b be -2.
Let c be (a plus b) times 3.
Let d be a minus b.
Let e be -7 divided by 2.
Let f be 7 divided exactly by 2.
Let g be -7 modulo 3.
Let h be 2 to the power of 10.
Let k be negative a.
Let m be a + b * 3 - 1.
Let big be a if a is more than b, otherwise b.
Let s be the absolute of b.
Let sg be the sign of b.
Let gd be the gcd of 12 and 18.
Let lc be the lcm of [4, 6].
Let root be the square root of 17.
Let far be the distance from (1, 2) to (4, -2).
```

| Gingerbread | Python |
| -- | -- |
| `a plus b`, `a + b` | `a + b` |
| `a minus b`, `- 1` | `a - b` |
| `(a plus b) times 3` | `(a + b) * 3` |
| `-7 divided by 2` | `-7 // 2` |
| `7 divided exactly by 2` | `7 / 2` |
| `-7 modulo 3` | `-7 % 3` |
| `2 to the power of 10` | `2 ** 10` |
| `negative a` | `-a` |
| `a if a is more than b, otherwise b` | `a if a > b else b` |
| `the absolute of b` | `abs(b)` |
| `the sign of b` | `(b > 0) - (b < 0)` |
| `the gcd of 12 and 18` | `math.gcd(12, 18)` |
| `the lcm of [4, 6]` | `math.lcm(*[4, 6])` |
| `the square root of 17` | `math.isqrt(17)` |
| `the distance from (1, 2) to (4, -2)` | `abs((1, 2)[0] - (4, -2)[0]) + abs((1, 2)[1] - (4, -2)[1])` |

* `divided by` (and `/`) is **floor division**, like Python's `//`: `-7 divided by 2` is `-4`.
  `divided exactly by` is true division.
* Precedence, lowest first: `A if C, otherwise B`; `or`; `and`; `not`; comparisons; `plus`/`minus`;
  `times`/`divided by`/`modulo`; `to the power of`; `negative`; then `at`, `sorted`, `paired with`
  and the other postfix forms. Use parentheses when in doubt.
* `the distance from P to Q` is the Manhattan distance between two places.

Worked examples: [sum and average](#sum-and-average), [primes below N](#primes-below-n) and [2023
day 6](#2023-day-6-wait-for-it).

### Conditions

```gingerbread
Let a be 3.
Let xs be [1, 2, 3].
If a is 3 and a is not 4:
    The elves whisper "three".
Otherwise if a is less than 3 or a is more than 9:
    The elves whisper "small or big".
Otherwise:
    The elves whisper "other".
Let checks be [a is at least 1, a is at most 5, a is greater than 0, a > 0, a <= 5].
Let more be [a is in xs, a is not in xs, xs is empty, xs is not empty, not a is 3].
Let mid be a is between 1 and 5.
```

| Gingerbread | Python |
| -- | -- |
| `If a is 3 and a is not 4:` | `if a == 3 and a != 4:` |
| `Otherwise if a is less than 3 or a is more than 9:` | `elif a < 3 or a > 9:` |
| `Otherwise:` | `else:` |
| `a is at least 1`, `a is at most 5` | `a >= 1, a <= 5` |
| `a is greater than 0`, `a > 0` | `a > 0` |
| `a is in xs`, `a is not in xs` | `a in xs, a not in xs` |
| `xs is empty`, `xs is not empty` | `len(xs) == 0, len(xs) > 0` |
| `not a is 3` | `a != 3` |
| `a is between 1 and 5` | `1 <= a <= 5` |

* `is` means `==` inside a condition. The symbols `== != < > <= >=` work too.
* `is between A and B` includes both ends.

Worked examples: [FizzBuzz](#fizzbuzz) and [palindromes](#palindromes).

### Loops

```gingerbread
Let n be 0.
For each row in rows:
    If row is "":
        Skip.
    Increase n.
For each row at i in rows:
    Increase n by i.
For each a and b in [(1, 2), (3, 4)]:
    Increase n by a times b.
For every x from 1 to 3:
    Increase n by x.
For every x from 3 down to 1:
    Increase n by x.
For every x below 4:
    Increase n by x.
Repeat 3 times:
    Increase n.
While n is less than 100:
    Multiply n by 2.
Until n is 0:
    Decrease n.
Repeat forever:
    Increase n.
    If n is at least 3:
        Stop.
```

| Gingerbread | Python |
| -- | -- |
| `For each row in rows:` | `for row in rows:` |
| `For each row at i in rows:` | `for i, row in enumerate(rows):` |
| `For each a and b in [(1, 2), (3, 4)]:` | `for a, b in [(1, 2), (3, 4)]:` |
| `For every x from 1 to 3:` | `for x in range(1, 3 + 1):` |
| `For every x from 3 down to 1:` | `for x in range(3, 1 - 1, -1):` |
| `For every x below 4:` | `for x in range(4):` |
| `Repeat 3 times:` | `for _ in range(3):` |
| `While n is less than 100:` | `while n < 100:` |
| `Until n is 0:` | `while n != 0:` |
| `Repeat forever:` | `while True:` |
| `Stop.` | `break` |
| `Skip.` | `continue` |

* `from … to` includes both ends.
* For a ledger or a tally, `For each k in l:` loops over the keys and `For each k and v in l:` over
  keys and values.

**Combinatoric loops.** `For every` also goes over the pairs, groups, orders and choices you can make
from a list, and over its windows:

```gingerbread
Let guests be ["Ada", "Bo", "Cy"].
For every pair a and b in guests:
    The elves whisper a, "greets", b.
For every group trio of 3 in [1, 2, 3, 4]:
    The elves whisper trio.
For every order o of "abc":
    The elves whisper o joined by "".
For every choice ops of 2 from ["+", "*"]:
    The elves whisper ops.
For every choice cut from ["S", "L"] and colour from ["red", "green"]:
    The elves whisper cut, colour.
For every window w of 3 in [1, 2, 3, 4, 5]:
    The elves whisper w, the sum of w.
```

```input
x
```

```output
Ada greets Bo
Ada greets Cy
Bo greets Cy
(1, 2, 3)
(1, 2, 4)
(1, 3, 4)
(2, 3, 4)
abc
acb
bac
bca
cab
cba
('+', '+')
('+', '*')
('*', '+')
('*', '*')
S red
S green
L red
L green
(1, 2, 3) 6
(2, 3, 4) 9
(3, 4, 5) 12
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `For every pair a and b in guests:` | `for a, b in itertools.combinations(guests, 2):` |
| `For every group trio of 3 in [1, 2, 3, 4]:` | `for trio in itertools.combinations([1, 2, 3, 4], 3):` |
| `For every order o of "abc":` | `for o in itertools.permutations("abc"):` |
| `For every choice ops of 2 from ["+", "*"]:` | `for ops in itertools.product(["+", "*"], repeat=2):` |
| `For every choice cut from ["S", "L"] and colour from ["red", "green"]:` | `for cut, colour in itertools.product(["S", "L"], ["red", "green"]):` |
| `For every window w of 3 in [1, 2, 3, 4, 5]:` | `for w in zip(*([1, 2, 3, 4, 5][k:] for k in range(3))):` |

* A **pair** or a **group** takes items from different positions, each set once, in list order: no
  `(Bo, Ada)` after `(Ada, Bo)`, and never `(Ada, Ada)`. A group is a tuple, so `the sum of trio`
  and `trio at 0` work on it.
* An **order** is every way to line up all the items.
* A **choice of N from** a list picks N times, and may pick the same item again, like the digits of
  a combination lock. `For every choice A from XS and B from YS:` picks one from each list.
* A **window of N** is N neighbours in a row. It is the loop form of
  [`the windows of N in xs`](#values-from-collections).
* The counts grow fast: 10 items have 45 pairs, but 3,628,800 orders.

Worked examples: [primes below N](#primes-below-n), [2023 day 4](#2023-day-4-scratchcards), [2025
day 6](#2025-day-6-trash-compactor), and for the combinatoric loops [2021 day
1](#2021-day-1-sonar-sweep), [2020 day 1](#2020-day-1-report-repair), [2024 day
7](#2024-day-7-bridge-repair) and [2015 day 9](#2015-day-9-all-in-a-single-night).

### Loops over states

Some puzzles change a state over and over: until it settles, or a billion times. Two loops do the
bookkeeping for you:

* `Repeat until NAME stops changing:` runs its block again and again, until one whole pass leaves
  `NAME` as it was before the pass.
* `Repeat N times, skipping cycles in NAME:` runs its block N times. As soon as `NAME` comes back to
  a state it had before, the loop knows the rest just repeats, and jumps over all the whole rounds of
  that cycle. So a billion turns take a moment.

The digital root of a number adds up its digits until one digit is left. A sign over the workshop
shows a word that moves one letter to the right every turn; where is it after a billion turns?

```gingerbread
The elves unwrapped the gifts as numbers called values.

To digital root of n:
    Repeat until n stops changing:
        n is now the sum of the digits of n.
    Report n.

Part one:
    For each n in values:
        The elves whisper n, "->", digital root of n.
    Santa receives a star for the sum of digital root of n for each n in values.

Part two:
    Let word be "garland".
    Repeat 1000000000 times, skipping cycles in word:
        word is now (the last of word) plus (the first 6 of word).
    Santa receives a star for word.
```

```input
9875
42
7
```

```output
9875 -> 2
42 -> 6
7 -> 7
part1: 15
part2: arlandg
```

The first loop keeps a copy of `n` from before each pass:

```python
        n_before = None
        while n != n_before:
            n_before = n
```

The second one remembers each state it has seen, and at which turn:

```python
    word_seen = {}
    word_i = 0
    while word_i < 1000000000:
        word_key = freeze(word)
        if word_seen is not None and word_key in word_seen:
            word_cycle = word_i - word_seen[word_key]
            word_i += (1000000000 - word_i) // word_cycle * word_cycle
            word_seen = None
            continue
        if word_seen is not None:
            word_seen[word_key] = word_i
        word_i += 1
```

| Gingerbread | Python |
| -- | -- |
| `Repeat until n stops changing:` | `while n != n_before:` |
| `Repeat 1000000000 times, skipping cycles in word:` | `while word_i < 1000000000:` |

* The word has 7 letters, so it is back to `garland` after 7 turns. There the loop notices the
  cycle, jumps over all the whole rounds of 7 that fit, and runs only the 6 turns that are left (a
  billion is 6 more than a multiple of 7).
* `Skip.` ends the current pass early and starts the next one; `Stop.` leaves the loop.
* The copy from before the pass is made to fit the kind: a floorplan copies its rows, a list, stocking,
  ledger or tally is copied with `.copy()`, a number or text is kept as it is, and a map of roads gets
  a deep copy. A family can't be compared, so `Repeat until` on a family is an error.
* **The block of a cycle-skipping loop must only change `NAME`, and only depend on `NAME`.** If it
  also counts something, or reads a value that changes, jumping ahead gives a wrong answer. Put
  everything that changes into the state, for example as a tuple.
* The loops use names that start with `NAME`: `NAME-before`, `NAME-seen`, `NAME-i`, `NAME-key` and
  `NAME-cycle` (in Python `NAME_before`, …). Don't use those spellings for your own names.
* `freeze` turns the state into something Python can remember, as for a
  [remembering recipe](#frozen-values).

Worked examples: [2020 day 11](#2020-day-11-seating-system) (until the seats settle) and [2023 day
14](#2023-day-14-parabolic-reflector-dish) (a billion spin cycles).

### Lists

```gingerbread
A list called xs holds 3, 1, 2.
A list called empty-list.
Put 4 into xs.
Put 0 at the front of xs.
Remove 1 from xs.
Let ys be rows as a list.
Let zs be [5, 6, 7].
```

| Gingerbread | Python |
| -- | -- |
| `A list called xs holds 3, 1, 2.` | `xs = [3, 1, 2]` |
| `A list called empty-list.` | `empty_list = []` |
| `Put 4 into xs.` | `xs.append(4)` |
| `Put 0 at the front of xs.` | `xs.insert(0, 0)` |
| `Remove 1 from xs.` | `xs.remove(1)` |
| `rows as a list` | `list(rows)` |

Reading from lists is under [Values from collections](#values-from-collections).

Worked examples: [primes below N](#primes-below-n) and [2023 day 4](#2023-day-4-scratchcards).

### Stockings (sets)

```gingerbread
A stocking called seen.
A stocking called odds holds 1, 3, 5.
Put 3 into seen.
Remove 3 from seen.
Let small be [1, 2, 3, 2] as a stocking.
Let both be odds shared with small.
Let either be odds joined with small.
Let extra be odds without small.
Let found be 3 is in odds.
```

| Gingerbread | Python |
| -- | -- |
| `A stocking called seen.` | `seen = set()` |
| `A stocking called odds holds 1, 3, 5.` | `odds = {1, 3, 5}` |
| `Put 3 into seen.` | `seen.add(3)` |
| `Remove 3 from seen.` | `seen.discard(3)` |
| `[1, 2, 3, 2] as a stocking` | `set([1, 2, 3, 2])` |
| `odds shared with small` | `odds & small` |
| `odds joined with small` | `odds \| small` |
| `odds without small` | `odds - small` |
| `3 is in odds` | `3 in odds` |

Worked examples: [2023 day 4](#2023-day-4-scratchcards) and [2025 day 7](#2025-day-7-laboratories).

### Ledgers (dictionaries)

```gingerbread
A ledger called ages.
ages at "elf" is now 300.
Remove "elf" from ages.
A ledger called counts with default 0.
Increase counts at "a" by 2.
A ledger called groups with default [].
Let copied be [(1, "one")] as a ledger.
Let names be the keys of copied.
Let words be the values of copied.
Let known be 1 is in copied.
For each k and v in copied:
    The elves whisper k, v.
```

| Gingerbread | Python |
| -- | -- |
| `A ledger called ages.` | `ages = {}` |
| `ages at "elf" is now 300.` | `ages["elf"] = 300` |
| `Remove "elf" from ages.` | `del ages["elf"]` |
| `A ledger called counts with default 0.` | `counts = defaultdict(int)` |
| `Increase counts at "a" by 2.` | `counts["a"] += 2` |
| `A ledger called groups with default [].` | `groups = defaultdict(list)` |
| `[(1, "one")] as a ledger` | `dict([(1, "one")])` |
| `the keys of copied` | `list(copied)` |
| `the values of copied` | `list(copied.values())` |
| `For each k and v in copied:` | `for k, v in copied.items():` |

Worked examples: [a shopping list](#a-shopping-list), [2023 day 2](#2023-day-2-cube-conundrum) and
[2023 day 8](#2023-day-8-haunted-wasteland).

### Tallies (counters)

```gingerbread
A tally called letters.
For each c in the characters of "hello":
    Count c in letters.
A tally called extra holds "x", "x", "y".
Add 3 to "y" in extra.
Remove "x" from extra.
Let fresh be rows as a tally.
Let common be the 2 most common in letters.
Let ls be letters at "l".
Let ys be how many "y" in extra.
Let all-letters be the total of letters.
For each c and n in letters:
    The elves whisper c, n.
```

| Gingerbread | Python |
| -- | -- |
| `A tally called letters.` | `letters = Counter()` |
| `Count c in letters.` | `letters[c] += 1` |
| `A tally called extra holds "x", "x", "y".` | `extra = Counter(["x", "x", "y"])` |
| `Add 3 to "y" in extra.` | `extra["y"] += 3` |
| `Remove "x" from extra.` | `del extra["x"]` |
| `rows as a tally` | `Counter(rows)` |
| `the 2 most common in letters` | `letters.most_common(2)` |
| `letters at "l"` | `letters["l"]` |
| `the total of letters` | `letters.total()` |
| `For each c and n in letters:` | `for c, n in letters.items():` |

* `Put`, `Remove`, `Count` and `For each k and v in` depend on what a name is. `gb` knows it from
  the sentence that created the name (`A stocking called …`, `… as a tally`, a list literal). If it
  can't tell, it asks you: see [Errors](#errors-and-how-to-fix-them).
* Sacks (stacks), chimneys (queues), garlands (rotating lists), workshops (priority queues), spans,
  families (union-find) and maps of roads (graphs) follow below.

Worked examples: [word frequency](#word-frequency), [2024 day 1](#2024-day-1-historian-hysteria),
[2023 day 7](#2023-day-7-camel-cards) and [2025 day 7](#2025-day-7-laboratories).

### Front and back

Sacks, chimneys and workshops call their two ends `front` and `back`. `Put X into NAME.` always adds
at the back. `Take X from NAME.` takes from the kind's **natural end**: the back of a sack, the
front of a chimney, the most urgent item of a workshop. The other end is spelled out: `Take X from
the front of NAME.`, `Take X from the back of NAME.`, `Put X at the front of NAME.` `Take` creates
the name `X` (or gives it a new value).

### Sacks (stacks)

A sack is a pile: the last thing put in is the first taken out. In Python it is a plain `list`.

```gingerbread
A sack called s holds 1, 2.
A sack called empty-sack.
Put 3 into s.
Let peek be the top of s.
Take x from s.
Take y from the front of s.
Let pile be [4, 5] as a sack.
```

| Gingerbread | Python |
| -- | -- |
| `A sack called s holds 1, 2.` | `s = [1, 2]` |
| `A sack called empty-sack.` | `empty_sack = []` |
| `Put 3 into s.` | `s.append(3)` |
| `the top of s` | `s[-1]` |
| `Take x from s.` | `x = s.pop()` |
| `Take y from the front of s.` | `y = s.pop(0)` |
| `[4, 5] as a sack` | `list([4, 5])` |

* `the top of s` reads the item that `Take` would take, without taking it.
* A sack only grows at the back: `Put X at the front of s.` is an error that suggests a chimney.

Worked examples: [balanced brackets](#balanced-brackets-with-a-sack).

### Chimneys (queues)

A chimney is a queue with two open ends: things go in at the back and come out at the front. In
Python it is a `collections.deque`, so both ends are fast. It is the queue for a breadth-first search.

```gingerbread
A chimney called q holds 1, 2.
A chimney called empty-queue.
Put 3 into q.
Put 0 at the front of q.
Take x from q.
Take y from the back of q.
Let line-up be [4, 5] as a chimney.
```

| Gingerbread | Python |
| -- | -- |
| `A chimney called q holds 1, 2.` | `q = deque([1, 2])` |
| `A chimney called empty-queue.` | `empty_queue = deque()` |
| `Put 3 into q.` | `q.append(3)` |
| `Put 0 at the front of q.` | `q.appendleft(0)` |
| `Take x from q.` | `x = q.popleft()` |
| `Take y from the back of q.` | `y = q.pop()` |
| `[4, 5] as a chimney` | `deque([4, 5])` |

Worked examples: [hot potato](#hot-potato-with-a-chimney).

### Garlands (rotating lists)

A garland is a ring of items that you can turn. In Python it is a `collections.deque`, like a
chimney, so both ends are fast, and `Rotate` turns the whole ring in one step.

```gingerbread
A garland called ring holds 1, 2, 3, 4, 5.
A garland called empty-ring.
Rotate ring by 2.
The elves whisper ring as a list.
Rotate ring by -1.
Put 6 into ring.
Put 0 at the front of ring.
Take bead from ring.
Take tail from the back of ring.
The elves whisper ring as a list, bead, tail.
Let letters be "abc" as a garland.
The elves whisper the first of ring, ring at 2, the position of 3 in ring, the size of letters.
```

```input
x
```

```output
[4, 5, 1, 2, 3]
[5, 1, 2, 3, 4] 0 6
5 2 3 3
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `A garland called ring holds 1, 2, 3, 4, 5.` | `ring = deque([1, 2, 3, 4, 5])` |
| `A garland called empty-ring.` | `empty_ring = deque()` |
| `Rotate ring by 2.` | `ring.rotate(2)` |
| `Rotate ring by -1.` | `ring.rotate(-1)` |
| `Put 6 into ring.` | `ring.append(6)` |
| `Put 0 at the front of ring.` | `ring.appendleft(0)` |
| `Take bead from ring.` | `bead = ring.popleft()` |
| `Take tail from the back of ring.` | `tail = ring.pop()` |
| `"abc" as a garland` | `deque("abc")` |
| `the position of 3 in ring` | `ring.index(3)` |

* `Rotate ring by N.` moves every item N places towards the back; the last N items come round to
  the front. A negative N turns the other way: `Rotate ring by -1.` moves the front item to the back.
* `Take` takes from the front, like a chimney. `Put` adds at the back.
* `ring at I`, `the first of ring` and `the position of X in ring` read a garland like a list.

A counting-out rhyme: the elves stand in a ring and count to 3, and whoever is counted 3 leaves the
ring. Turning the ring by `1 minus beat` brings that elf to the front:

```gingerbread
The elves unwrapped the gifts as lines called names.

To survivor of players and beat:
    Let ring be players as a garland.
    While the size of ring is more than 1:
        Rotate ring by 1 minus beat.
        Take out from ring.
        The elves whisper out, "leaves".
    Report the first of ring.

Part one:
    Santa receives a star for survivor of names and 3.

Part two:
    Let lights be "*..*.." as a garland.
    Rotate lights by 2.
    Santa receives a star for lights joined by "".
```

```input
Alabaster
Bushy
Pepper
Shinny
Sugarplum
```

```output
Pepper leaves
Alabaster leaves
Sugarplum leaves
Bushy leaves
part1: Shinny
part2: ..*..*
```

Worked examples: [2018 day 9](#2018-day-9-marble-mania) and [2022 day
20](#2022-day-20-grove-positioning-system).

### Workshops (priority queues)

A workshop hands out its most urgent item first: the one with the **lowest** priority number. In
Python it is a `list` kept in order by `heapq`. Every item goes in with a priority.

```gingerbread
A workshop called w holds "c" with priority 3.
A workshop called jobs holds "x", "y" with priority 1.
A workshop called empty-shop.
Put "a" into w with priority 1.
Take job from w.
Take task and urgency from w.
```

| Gingerbread | Python |
| -- | -- |
| `A workshop called w holds "c" with priority 3.` | `w = [(3, next(TIE), "c")]` |
| `A workshop called jobs holds "x", "y" with priority 1.` | `jobs = [(1, next(TIE), "x"), (1, next(TIE), "y")]` |
| `A workshop called empty-shop.` | `empty_shop = []` |
| `Put "a" into w with priority 1.` | `heapq.heappush(w, (1, next(TIE), "a"))` |
| `Take job from w.` | `_, _, job = heapq.heappop(w)` |
| `Take task and urgency from w.` | `urgency, _, task = heapq.heappop(w)` |

* `Take X and P from w.` also gives you the priority the item went in with.
* `TIE` is a counter that `gb` puts at the top of the file (`TIE = itertools.count()`). Items with
  the same priority come out in the order they went in, and the items themselves are never
  compared, so they can be anything.
* `Put X into w.` without `with priority` is an error, and so are the front and back forms: a
  workshop has only one end.

A shortest path on a tiny weighted graph (Dijkstra's algorithm). Each input line is a road from one
place to another, with its length:

```gingerbread
The elves unwrapped the gifts as lines called edges.
A ledger called best.
best at "A" is now 0.
A workshop called queue holds "A" with priority 0.
While queue is not empty:
    Take place and cost from queue.
    If cost is more than best at place:
        Skip.
    For each edge in edges:
        Unpack the words of edge into here, there and weight.
        If here is place:
            Let new-cost be cost plus the number in weight.
            If there is not in best or new-cost is less than best at there:
                best at there is now new-cost.
                Put there into queue with priority new-cost.

Part one:
    Santa receives a star for best at "D".

Part two:
    Santa receives a star for best at "C".
```

```input
A B 1
A C 4
B C 2
C D 1
B D 5
```

```output
part1: 4
part2: 3
```

The shortest way from `A` to `D` is `A B C D` (1 + 2 + 1). A place can sit in the queue more than
once; `If cost is more than best at place: Skip.` drops the stale copies. For searches on grids, the
`Search` block writes this loop for you (see [Searching](#searching)).

### Spans (inclusive ranges)

A span is a range of whole numbers that includes both ends, like `3-5` in a puzzle input. In Python
it is a tuple `(lo, hi)`.

```gingerbread
Let a be the span from 1 to 5.
Let b be the span from 4 to 9.
A span called whole holds 2, 8.
Let inside be 3 is within a.
Let n be the length of a.
Let common be the overlap of a and b.
Let apart be the overlap of a and the span from 7 to 9.
Let tidy be [b, a, the span from 10 to 12] merged.
Let s be (6, 7) as a span.
```

| Gingerbread | Python |
| -- | -- |
| `the span from 1 to 5` | `(1, 5)` |
| `A span called whole holds 2, 8.` | `whole = (2, 8)` |
| `3 is within a` | `a[0] <= 3 <= a[1]` |
| `the length of a` | `a[1] - a[0] + 1` |
| `the overlap of a and b` | `overlap(a, b)` |
| `[b, a, the span from 10 to 12] merged` | `merge_spans([b, a, (10, 12)])` |
| `(6, 7) as a span` | `tuple((6, 7))` |

* `the length of a` counts both ends: the span from 1 to 5 has length 5.
* `the overlap of a and b` is the span both share, or `nothing` if they share no number. Here
  `common` is `(4, 5)` and `apart` is `nothing`.
* `spans merged` sorts a list of spans by their start and merges spans that share a number:
  `(4, 9)`, `(1, 5)`, `(10, 12)` give `(1, 9)`, `(10, 12)`. Spans that only touch, like `(1, 3)` and
  `(4, 6)`, stay separate.
* `overlap` and `merge_spans` are small helpers that `gb` copies into the file when you use them.

Fresh ingredient IDs (2025 day 5): the first block lists fresh ranges, the second the IDs to check.
Part one counts the IDs inside some range; part two counts every ID the ranges cover.

```gingerbread
The elves unwrapped the gifts as blocks called sections.
A list called ranges.
For each line in sections at 0:
    Unpack the whole numbers in line into lo and hi.
    Put the span from lo to hi into ranges.
Let ids be sections at 1 read as numbers.

Part one:
    0 is called fresh.
    For each x in ids:
        If any r in ranges where x is within r:
            Increase fresh.
    Santa receives a star for fresh.

Part two:
    Santa receives a star for the sum of the length of r for each r in ranges merged.
```

```input
3-5
10-14
16-20
12-18

1
5
8
11
17
32
```

```output
part1: 3
part2: 14
```

The ranges are read with `the whole numbers in`, because `the numbers in "3-5"` would read `-5` as a
negative number.

Worked examples: [2023 day 5](#2023-day-5-if-you-give-a-seed-a-fertilizer).

### Families (union-find)

A family keeps track of groups: `Join a and b` puts a and b, and everyone already grouped with
either of them, into one group. It answers "are these two connected?" and "how many groups are
there?" quickly, even for thousands of items. In Python it is a small helper class, `Family`.

```gingerbread
A family called circuits.
Join 1 and 2 in circuits.
Join 3 and 2 in circuits.
Join 7 and 8 in circuits.
A family called loners holds 4, 5.
Let pals be [10, 11] as a family.
Let same be 1 and 3 are related in circuits.
Let apart be 1 and 7 are related in circuits.
The elves whisper same, apart.
The elves whisper the groups of circuits, the number of groups in circuits.
If not 1 and 7 are related in circuits:
    The elves whisper "1 and 7 are in different circuits".
The elves whisper the number of groups in loners, the number of groups in pals.
```

```input
x
```

```output
True False
[{1, 2, 3}, {8, 7}] 2
1 and 7 are in different circuits
2 2
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `A family called circuits.` | `circuits = Family()` |
| `Join 1 and 2 in circuits.` | `circuits.join(1, 2)` |
| `A family called loners holds 4, 5.` | `loners = Family([4, 5])` |
| `[10, 11] as a family` | `Family([10, 11])` |
| `1 and 3 are related in circuits` | `circuits.find(1) == circuits.find(3)` |
| `not 1 and 7 are related in circuits` | `circuits.find(1) != circuits.find(7)` |
| `the groups of circuits` | `circuits.groups()` |
| `the number of groups in circuits` | `len(circuits.groups())` |

* `Join` adds items the family doesn't know yet. `holds` and `as a family` add items that start
  in a group of their own, so `loners` has 2 groups.
* `the groups of f` is a list of stockings (sets). A set prints in Python's own order, here
  `{8, 7}`, so sort before you print or compare.
* To say "not related", put `not` in front: `If not a and b are related in f:`.
* Items must be values Python can put in a set: numbers, texts, places and other tuples, not lists.
  Turn a list into a tuple first, as in [2025 day 8](#2025-day-8-playground).

Friends of friends: each line says that two people know each other. Part one counts the circles of
people who are connected, part two finds the largest circle.

```gingerbread
The elves unwrapped the gifts as lines called friendships.
A family called circles.
For each row in friendships:
    Unpack the words of row into a and b.
    Join a and b in circles.

Part one:
    If "Ada" and "Eve" are related in circles:
        The elves whisper "Ada and Eve can share a secret".
    If not "Ada" and "Gus" are related in circles:
        The elves whisper "Ada and Gus have never met".
    Santa receives a star for the number of groups in circles.

Part two:
    Santa receives a star for the greatest of the size of g for each g in the groups of circles.
```

```input
Ada Bo
Cy Dee
Bo Eve
Fay Gus
Dee Fay
Hal Hal
```

```output
Ada and Eve can share a secret
Ada and Gus have never met
part1: 3
part2: 4
```

Worked examples: [2017 day 12](#2017-day-12-digital-plumber) and [2025 day 8](#2025-day-8-playground).

### Maps of roads (graphs)

A map of roads holds places and the roads between them, each with a length. In Python it is a
`defaultdict(dict)`: `r[a][b]` is the length of the road from `a` to `b`.

```gingerbread
A map of roads called steps.
Add a road from "socks" to "shoes" to steps.
Add a road from "pants" to "shoes" to steps.
Add a road from "pants" to "belt" of length 2 to steps.
A map of roads called towns.
Add a road from "Ayr" to "Oban" of length 5 both ways to towns.
The elves whisper the places of steps, the roads from "pants" in steps.
The elves whisper the length of road from "pants" to "belt" in steps.
The elves whisper the order of steps by dependencies.
The elves whisper the roads from "Oban" in towns.
For each place and exits in steps:
    The elves whisper place, exits.
```

```input
x
```

```output
['socks', 'shoes', 'pants', 'belt'] ['shoes', 'belt']
2
['socks', 'pants', 'shoes', 'belt']
['Ayr']
socks {'shoes': 1}
shoes {}
pants {'shoes': 1, 'belt': 2}
belt {}
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `A map of roads called steps.` | `steps = defaultdict(dict)` |
| `Add a road from "socks" to "shoes" to steps.` | `steps["socks"]["shoes"] = 1` |
| `Add a road from "pants" to "belt" of length 2 to steps.` | `steps["pants"]["belt"] = 2` |
| `Add a road from "Ayr" to "Oban" of length 5 both ways to towns.` | `towns["Oban"]["Ayr"] = 5` |
| `the places of steps` | `list(steps)` |
| `the roads from "pants" in steps` | `list(steps["pants"])` |
| `the length of road from "pants" to "belt" in steps` | `steps["pants"]["belt"]` |
| `the order of steps by dependencies` | `topo_order(steps)` |
| `For each place and exits in steps:` | `for place, exits in steps.items():` |

* A road without `of length` has length 1. A road goes one way; add `both ways` for a road back.
* Every place is a key, also a place that roads only lead to: a one-way road also writes
  `steps.setdefault("shoes", {})`. So `the places of r` lists them all, in the order they were added.
* `the roads from A in r` lists the places one road away from A.
* `For each place and exits in r:` goes over every place and its roads, a ledger from place to length.
* **`the order of r by dependencies`** lists the places so that every road leads forward: if there
  is a road from A to B, A comes before B. Places that could go in either order keep the order they
  were added. If the roads go in a circle, there is no such order, and the program stops with a
  `ValueError`. `topo_order` is a helper (Kahn's algorithm) that `gb` copies into the file.
* A map of roads is also a space to [search](#roads-as-a-search-space).

Getting dressed: each line says which piece of clothing must go on before another. Part one finds
an order that works; part two lists the pieces that nothing has to follow:

```gingerbread
The elves unwrapped the gifts as lines called rules.
A map of roads called before.
For each rule in rules:
    Read rule as "{earlier} before {later}".
    Add a road from earlier to later to before.

Part one:
    Santa receives a star for the order of before by dependencies joined by ", ".

Part two:
    For each item and exits in before:
        If exits is empty:
            The elves whisper item, "can go on last".
    Santa receives a star for the size of the places of before.
```

```input
undershirt before shirt
socks before boots
trousers before boots
shirt before coat
trousers before belt
shirt before belt
belt before coat
```

```output
part1: undershirt, socks, trousers, shirt, boots, belt, coat
boots can go on last
coat can go on last
part2: 7
```

Worked examples: [2024 day 5](#2024-day-5-print-queue) (an order by dependencies), [2015 day
9](#2015-day-9-all-in-a-single-night) (every order of the places) and [2017 day
12](#2017-day-12-digital-plumber) (searching the roads).

### Values from collections

```gingerbread
Let xs be [3, 1, 4, 1, 5].
Let word be "hello".
Let a be xs at 0.
Let b be word at 1.
Let c be items 1 to 2 of xs.
Let d be the first of xs.
Let e be the first 2 of xs.
Let f be the last of xs.
Let g be the last 2 of xs.
Let h be the rest of xs.
Let k be the size of xs.
Let m be how many 1 in xs.
Let n be the count of x in xs where x is more than 2.
Let p be xs paired with [9, 2, 6, 5, 3].
Let q be xs without item 0.
Let r be the windows of 2 in xs.
Let s be xs sorted.
Let t be xs sorted descending.
Let u be xs sorted by negative it.
Let v be xs reversed.
Let w be a copy of xs.
Let z be a deep copy of [xs, xs].
```

| Gingerbread | Python |
| -- | -- |
| `xs at 0` | `xs[0]` |
| `word at 1` | `word[1]` |
| `items 1 to 2 of xs` | `xs[1:2 + 1]` |
| `the first of xs` | `xs[0]` |
| `the first 2 of xs` | `xs[:2]` |
| `the last of xs` | `xs[-1]` |
| `the last 2 of xs` | `xs[-2:]` |
| `the rest of xs` | `xs[1:]` |
| `the size of xs` | `len(xs)` |
| `how many 1 in xs` | `xs.count(1)` |
| `the count of x in xs where x is more than 2` | `sum(1 for x in xs if x > 2)` |
| `xs paired with [9, 2, 6, 5, 3]` | `list(zip(xs, [9, 2, 6, 5, 3]))` |
| `xs without item 0` | `xs[:0] + xs[0 + 1:]` |
| `the windows of 2 in xs` | `list(zip(*(xs[k:] for k in range(2))))` |
| `xs sorted` | `sorted(xs)` |
| `xs sorted descending` | `sorted(xs, reverse=True)` |
| `xs sorted by negative it` | `sorted(xs, key=lambda it: -it)` |
| `xs reversed` | `list(reversed(xs))` |
| `a copy of xs` | `xs.copy()` |
| `a deep copy of [xs, xs]` | `copy.deepcopy([xs, xs])` |

* `items I to J of xs` includes both ends.
* In `sorted by`, `it` is the element being sorted.
* `the X of …` takes the smallest value right after it: `the size of xs plus 1` is
  `len(xs) + 1`, but `the first of rows trimmed` trims the list before taking the first. Write
  `(the first of rows) trimmed` for the first line, trimmed.

Worked examples: [2024 day 2](#2024-day-2-red-nosed-reports), [2025 day 3](#2025-day-3-lobby) and
[2023 day 9](#2023-day-9-mirage-maintenance).

### Aggregates and generators

```gingerbread
Let xs be [3, 1, 4, 1, 5].
Let a be the sum of xs.
Let b be the product of xs.
Let c be the least of xs.
Let d be the greatest of xs.
Let e be the least of xs by it modulo 4.
Let f be the greatest of rows by the size of it.
Let g be the sum of x times x for each x in xs where x is more than 2.
Let h be the list of x plus 1 for each x in xs.
Let k be the set of x modulo 2 for each x in xs.
Let m be the product of x for each x in xs.
Let n be any x in xs where x is 5.
Let p be every x in xs where x is more than 0.
Let q be the sum of (x for each x in xs where x is less than 4).
```

| Gingerbread | Python |
| -- | -- |
| `the sum of xs` | `sum(xs)` |
| `the product of xs` | `math.prod(xs)` |
| `the least of xs` | `min(xs)` |
| `the greatest of xs` | `max(xs)` |
| `the least of xs by it modulo 4` | `min(xs, key=lambda it: it % 4)` |
| `the greatest of rows by the size of it` | `max(rows, key=lambda it: len(it))` |
| `the sum of x times x for each x in xs where x is more than 2` | `sum(x * x for x in xs if x > 2)` |
| `the list of x plus 1 for each x in xs` | `list(x + 1 for x in xs)` |
| `the set of x modulo 2 for each x in xs` | `set(x % 2 for x in xs)` |
| `any x in xs where x is 5` | `any(x == 5 for x in xs)` |
| `every x in xs where x is more than 0` | `all(x > 0 for x in xs)` |
| `(x for each x in xs where x is less than 4)` | `(x for x in xs if x < 4)` |

A generator has one shape: `the sum|product|least|greatest|list|set of EXPR for each X in XS
[where COND]`. Anywhere else it needs parentheses.

Worked examples: [sum and average](#sum-and-average), [2024 day 1](#2024-day-1-historian-hysteria)
and [2023 day 6](#2023-day-6-wait-for-it).

### Strings

```gingerbread
Let line be "a,b,c".
Let pieces be the words of "to be or".
Let letters be the characters of line.
Let fields be line split by ",".
Let glued be [1, 2, 3] joined by "-".
Let changed be line with "," replaced by ";".
Let tidy be "  pad  " trimmed.
Let starts be line starts with "a".
Let ends be line ends with "c".
Let has be line contains ",".
Let spot be the position of "b" in line.
Let num be the number in "x=-12, y=7".
Let nums be the numbers in "x=-12, y=7".
Let ds be the digits of 4096.
Let d be the digit of "7".
Let label be the text of 42.
```

| Gingerbread | Python |
| -- | -- |
| `the words of "to be or"` | `"to be or".split()` |
| `the characters of line` | `list(line)` |
| `line split by ","` | `line.split(",")` |
| `[1, 2, 3] joined by "-"` | `"-".join(str(v) for v in [1, 2, 3])` |
| `line with "," replaced by ";"` | `line.replace(",", ";")` |
| `"  pad  " trimmed` | `"  pad  ".strip()` |
| `line starts with "a"` | `line.startswith("a")` |
| `line ends with "c"` | `line.endswith("c")` |
| `line contains ","` | `"," in line` |
| `the position of "b" in line` | `line.index("b")` |
| `the number in "x=-12, y=7"` | `ints("x=-12, y=7")[0]` |
| `the numbers in "x=-12, y=7"` | `ints("x=-12, y=7")` |
| `the digits of 4096` | `[int(c) for c in str(4096)]` |
| `the digit of "7"` | `int("7")` |
| `the text of 42` | `str(42)` |

**Whole numbers and one number.** `the numbers in` reads a `-` right before digits as a minus sign.
For ranges like `11-22`, where the `-` only separates, use `the whole numbers in`: it reads only
digits. `the number of s` reads the whole text as one number, when you know it is one:

```gingerbread
For each row in rows:
    Let signed be the numbers in row.
    Let unsigned be the whole numbers in row.
    The elves whisper signed, unsigned.
Let code be the number of "042".
Let year be the number of the last of rows.
The elves whisper code plus 1, year.
```

```input
11-22
x=-3, y=4
2024
```

```output
[11, -22] [11, 22]
[-3, 4] [3, 4]
[2024] [2024]
43 2024
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `the numbers in row` | `ints(row)` |
| `the whole numbers in row` | `[int(x) for x in re.findall(r"\d+", row)]` |
| `the number of "042"` | `int("042")` |
| `the number of the last of rows` | `int(rows[-1])` |

* `the whole numbers in "11-22"` is `[11, 22]`, `the numbers in "11-22"` is `[11, -22]`.
* `the number in s` finds the first number anywhere in a text (`"x=12"` gives 12). `the number of s`
  needs a text that is just a number (leading zeros and spaces are fine) and stops the program with
  a `ValueError` otherwise.

For lines with structure, such as `Alice: 3-7` or `mul(2,4)`, use a pattern: `If s matches
"{a}-{b}":`, `Read s as "…".` and `every match of "mul({a},{b})" in s`. See
[Reading messy input](#reading-messy-input).

Worked examples: [counting vowels](#counting-vowels), [reversing words](#reversing-words),
[palindromes](#palindromes), [2025 day 2](#2025-day-2-gift-shop) (`the whole numbers in`) and [2023
day 1](#2023-day-1-trebuchet) (`the number of`).

### Output

```gingerbread
Note: notes become Python comments.
The elves whisper "rows:", the size of rows.
Show rows.
Santa receives a star for the size of rows.
```

| Gingerbread | Python |
| -- | -- |
| `Note: notes become Python comments.` | `# notes become Python comments.` |
| `The elves whisper "rows:", the size of rows.` | `print("rows:", len(rows))` |
| `Show rows.` | `show(rows)` |
| `Santa receives a star for the size of rows.` | `return len(rows)` |

* `whisper` is for debugging; it prints to the terminal next to the answers.
* `Show NAME.` prints a grid (a list of lists) as its rows of characters, and anything else as
  Python would print it.
* The answer sentence only works inside a part.

Worked examples: [FizzBuzz](#fizzbuzz) and [hot potato](#hot-potato-with-a-chimney).

## Reading messy input

AoC inputs are often lines like `Alice: 3-7` or a long scramble like `xmul(2,4)%&mul[3,7]`. A
**pattern** reads them in one sentence, without regular expressions.

### Patterns

A pattern is a string with `{name}` placeholders. Each placeholder captures a piece of the text
and gives it that name. Everything else in the pattern must appear exactly as written: dots,
brackets, `+` and `*` are plain characters, not regex. `{_}` matches a piece without keeping it.

A captured piece that is a whole number, optionally negative, becomes a number. Anything else stays
text. With `"abc=-12"` and `"{word}={n}"`, `word` is `"abc"` and `n` is `-12`:

```gingerbread
Let line be "abc=-12".
If line matches "{word}={n}":
    The elves whisper word, n plus 1.
If "1.5+x" matches "{a}.{b}+{_}":
    The elves whisper a, b, a plus b.
```

```input
unused
```

```output
abc -11
1 5 6
part1: None
part2: None
```

Placeholder names follow the rules for [names](#names): one lowercase word, such as `{low}` or
`{to-stack}`. A reserved word (`{count}`, `{total}`, `{first}`, `{rest}`, …) or a number word
(`{three}`) is not allowed, and neither is the same name twice in one pattern: `"{a}-{a}"`.

### Whole lines: `matches`

`If TEXT matches "PATTERN":` checks that the whole text fits the pattern. If it does, the
placeholders become names inside the block. `Otherwise if … matches` tries the next pattern:

```gingerbread
The elves unwrapped the gifts as lines called rows.

Part one:
    Let widest be 0.
    For each row in rows:
        If row matches "{who}: {low}-{high}":
            The elves whisper who, high minus low.
            Let widest be the greatest of [widest, high minus low].
        Otherwise if row matches "#{_}":
            The elves whisper "skipping a comment".
    Santa receives a star for widest.

Part two:
    Santa receives a star for the count of row in rows where row matches "#{_}".
```

```input
Alice: 3-7
# a comment
Bob: 10-12
Carol: 0-9
```

```output
Alice 4
skipping a comment
Bob 2
Carol 9
part1: 9
part2: 1
```

The pattern becomes a regular expression with one `(.*?)` group per placeholder, and the captures
go through the small helper `cap`, which turns whole numbers into `int`:

```python
        match = re.fullmatch(r"(.*?): (.*?)-(.*?)", row)
        if match:
            who, low, high = map(cap, match.groups())
```

Outside an `If`, `TEXT matches "PATTERN"` is a yes/no value, as in part two above:

```python
    return sum(1 for row in rows if bool(re.fullmatch(r"#.*?", row)))
```

| Gingerbread | Python |
| -- | -- |
| `If row matches "{who}: {low}-{high}":` | `match = re.fullmatch(r"(.*?): (.*?)-(.*?)", row)` |
| `Otherwise if row matches "#{_}":` | `elif re.fullmatch(r"#.*?", row):` |
| `row matches "#{_}"` | `bool(re.fullmatch(r"#.*?", row))` |

* The names belong to their branch: use them inside the block below the `If`.
* Each piece takes as little text as it can while the whole line still fits. So `Carol: -4-2`
  gives `low` the empty text and `high` the text `"4-2"`: the first `-` already ends `{low}`. When
  numbers may be negative, pick a separator that cannot be part of them, or use
  [`the numbers in`](#strings).

**Captures are not visible in the rest of their own condition.** In `If row matches "{low}-{high}"
and low is more than 3:`, `low` does not exist yet, and `gb` says
`I don't know low yet`. Nest a second `If` instead:

```gingerbread
For each row in rows:
    If row matches "{who}: {low}-{high}":
        If high minus low is more than 3:
            The elves whisper who, "has a wide range".
```

```input
Alice: 3-7
Bob: 10-12
```

```output
Alice has a wide range
part1: None
part2: None
```

A condition that doesn't use the captures may share the line: `If row matches "#{_}" and the size
of row is more than 5:` works.

### Reading a line you know: `Read … as`

When a line must fit, `Read TEXT as "PATTERN".` binds the names for the rest of the scope, with no
block:

```gingerbread
Read the first of rows as "crates: {low}, {high}".
The elves whisper low plus high.
```

```input
crates: 7, -3
```

```output
4
part1: None
part2: None
```

If the line doesn't fit, the program stops with an error that names the sentence's line:

```python
    match = re.fullmatch(r"crates: (.*?), (.*?)", rows[0])
    if not match:
        raise ValueError(f"line 4: {rows[0]!r} does not match \"crates: {{low}}, {{high}}\"")
    low, high = map(cap, match.groups())
```

(In this fragment the `Read` sentence is line 4 of the program, after the unwrap line, a blank line
and `Part one:`.) On the input `crates: 7; -3`, `gb run` shows:

```text
day01.gb line 4: Read the first of rows as "crates: {low}, {high}".
ValueError: line 4: 'crates: 7; -3' does not match "crates: {low}, {high}"
```

| Gingerbread | Python |
| -- | -- |
| `Read the first of rows as "crates: {low}, {high}".` | `match = re.fullmatch(r"crates: (.*?), (.*?)", rows[0])` |

### Scanning: `For each match of` and `every match of`

To find a pattern anywhere in a text, scan for it. This is 2024 day 3 part one: add up `a * b` for
every well-formed `mul(a,b)` in the corrupted memory. Part two here gives the same answer with
`every match of`:

```gingerbread
This is the tale of day 3, 2024.
The elves unwrapped the gifts as text called memory.

Part one:
    Let answer be 0.
    For each match of "mul({a},{b})" in memory:
        Increase answer by a times b.
    Santa receives a star for answer.

Part two:
    Let pairs be every match of "mul({a},{b})" in memory.
    Santa receives a star for the sum of a times b for each a and b in pairs.
```

```input
xmul(2,4)%&mul[3,7]!@^do_not_mul(5,5)+mul(32,64]then(mul(11,8)mul(8,5))
```

```output
part1: 161
part2: 161
```

```python
    for match in re.finditer(r"mul\(([^(),]*?),([^(),]*?)\)", memory):
        a, b = map(cap, match.groups())
```

The matches are `mul(2,4)`, `mul(5,5)`, `mul(11,8)` and `mul(8,5)`: 8 + 25 + 88 + 40 = 161.
`mul[3,7]` has the wrong brackets.

**The scanning rule.** When scanning, a piece never contains the punctuation or spaces that appear
in the pattern itself. For `mul({a},{b})` those are `(`, `,` and `)`, so each piece is
`[^(),]*?` instead of `.*?`. That is why `mul(32,64]then(mul(11,8)` works: `{b}` would have to
run on through `64]then(mul(11,8`, which contains `(` and `,`, so that attempt fails, and the scan
finds `mul(11,8)` instead. With plain `.*?` it would capture `64](mul(11,8` and lose `mul(11,8)`.
A piece at the very end of a scanning pattern takes everything up to the next such punctuation
mark (or the end of the text).

`every match of` gives a list. Its items depend on how many names the pattern has:

```gingerbread
Let line be the first of rows.
The elves whisper every match of "mul({a},{b})" in line.
The elves whisper every match of "[{d}]" in line.
The elves whisper every match of "mul({_},{_})" in line.
For each match of "<{w}>" in line:
    The elves whisper w.
```

```input
mul(2,3) [4] [-5] mul(x,y) [6] <hi><there>
```

```output
[(2, 3), ('x', 'y')]
[4, -5, 6]
['mul(2,3)', 'mul(x,y)']
hi
there
part1: None
part2: None
```

* Two or more names: a tuple per match, `(2, 3)`. Loop over them with `For each a and b in pairs:`.
* One name: the plain values, `[4, -5, 6]`.
* No names (only `{_}`): the matched texts, `'mul(2,3)'`.

| Gingerbread | Python |
| -- | -- |
| `For each match of "mul({a},{b})" in memory:` | `for match in re.finditer(r"mul\(([^(),]*?),([^(),]*?)\)", memory):` |
| `every match of "mul({a},{b})" in memory` | `[tuple(map(cap, match.groups())) for match in re.finditer(r"mul\(([^(),]*?),([^(),]*?)\)", memory)]` |
| `every match of "[{d}]" in line` | `[cap(match[1]) for match in re.finditer(r"\[([^\[\]]*?)\]", line)]` |
| `every match of "mul({_},{_})" in line` | `[match[0] for match in re.finditer(r"mul\([^(),]*?,[^(),]*?\)", line)]` |

### Unpack and Swap

Not every line needs a pattern. When `split by` already gives the pieces, `Unpack` names them, and
`Swap` exchanges two names. Both are in the [Variables](#variables) cheat sheet:

```gingerbread
Unpack (the first of rows) split by "," into x, y and z.
Swap x and z.
The elves whisper x, y, z.
```

```input
a,b,c
```

```output
c b a
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `Unpack (the first of rows) split by "," into x, y and z.` | `x, y, z = rows[0].split(",")` |
| `Swap x and z.` | `x, z = z, x` |

Unpacked pieces stay text: write `the number in x` for a number, or use a pattern, whose captures
become numbers by themselves.

More worked examples for this chapter: [a shopping list](#a-shopping-list), [2023 day
2](#2023-day-2-cube-conundrum), [2023 day 4](#2023-day-4-scratchcards), [2023 day
8](#2023-day-8-haunted-wasteland) and [2024 day 3](#2024-day-3-mull-it-over).

## Recipes

A **recipe** is a function. Write it at the top level of the file, outside the parts. It may come
anywhere, before or after the parts that use it.

### Defining and calling a recipe

```gingerbread
The elves unwrapped the gifts as number lines called reports.

Part one:
    Santa receives a star for the sum of spread of r for each r in reports.

Part two:
    Santa receives a star for the count of r in reports where spread of r is at most 3.

To spread of levels:
    Report the greatest of levels minus the least of levels.
```

```input
1 2 3
5 9
10 8 9
4 4 6 1
```

```output
part1: 13
part2: 2
```

* The header is `To WORDS PREP PARAM, PARAM and PARAM:`, where `PREP` is one of `from`, `with`,
  `of`, `for` or `on`. The words before it are the recipe's name: `To count paths from place and
  goal:` defines `count_paths(place, goal)`.
* `Report X.` returns `X` from the recipe. `Report.` returns `nothing`. `Report` only works inside a
  recipe; a part ends with `Santa receives a star for …`.
* A call repeats the name and the preposition, then gives exactly as many values as the recipe has
  parameters, separated by commas and a final `and`: `count paths from start and "out"`.
* A call is a value, as above, or a sentence of its own: `Drain from pile.`

`gb` puts the recipe inside every part that calls it, as a nested `def` right after the unpack line:

```python
def part1(lines):
    reports = parse(lines)
    # [L9] To spread of levels:
    def spread(levels):
        # [L10] Report the greatest of levels minus the least of levels.
        return max(levels) - min(levels)

    # [L4] Santa receives a star for the sum of spread of r for each r in reports.
    return sum(spread(r) for r in reports)
```

A parameter may name its kind, so that kind-dependent sentences like `Take` and `Put` work on it:

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let pile be values as a sack.
    Drain from pile.
    Santa receives a star for the size of pile.

To drain from pile as a sack:
    While pile is not empty:
        Take x from pile.
        If x is 0:
            Report.
```

```input
1 0 2 3
```

```output
part1: 1
part2: None
```

`Drain from pile.` takes 3, 2 and 0 from the back, then stops. The recipe changes the sack that was
passed in, like a Python function changes a list. Part two is missing, so it answers `None`.

### What a recipe can see

A recipe sees its parameters, the names it creates itself, and the shared setup (everything before
`Part one:`). It does not see a part's names, because one recipe serves both parts: pass the value
in instead.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let limit be 5.
    Santa receives a star for capped of 9.

To capped of n:
    Report the least of [n, limit].
```

```text
day01.gb line 8: I don't know limit yet; create it first, e.g. 'Let limit be …'
```

Write `To capped of n and limit:` and call `capped of 9 and limit`. A recipe also cannot change a
shared name. Change a copy and report it, and let the part store the result.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.
Let best be 0.

Part one:
    Bump with 5.
    Santa receives a star for best.

To bump with n:
    best is now n.
```

```text
day01.gb line 9: A recipe cannot change best, which belongs outside it; pass it in instead
```

### Remembering

`, remembering` at the end of the header makes the recipe remember every answer it has given. When
it is called again with the same values, it returns the answer without working it out again
(Python's `@functools.cache`). That turns recursions that would take forever, like counting paths
or 2024 day 11's stones, into instant ones.

Counting the paths through a network of devices (2025 day 11). Each line names a device and the
devices its outputs lead to:

```gingerbread
The elves unwrapped the gifts as lines called rows.
A ledger called exits.
For each row in rows:
    Unpack row split by ": " into here and theres.
    exits at here is now the words of theres.

Part one:
    Santa receives a star for count paths from "you" and "out".

Part two:
    Santa receives a star for count paths from "aaa" and "out".

To count paths from place and goal, remembering:
    If place is goal:
        Report 1.
    Report the sum of count paths from next and goal for each next in exits at place.
```

```input
aaa: you hhh
you: bbb ccc
bbb: ddd eee
ccc: ddd eee fff
ddd: ggg
eee: out
fff: out
ggg: out
hhh: ccc fff iii
iii: out
```

```output
part1: 5
part2: 10
```

The recipe reads `exits` from the shared setup, and calls itself. In Python:

```python
    # [L13] To count paths from place and goal, remembering:
    @functools.cache
    def count_paths(place, goal):
        # [L14] If place is goal:
        if place == goal:
            # [L15] Report 1.
            return 1
        # [L16] Report the sum of count paths from next and goal for each next in exits at place.
        return sum(count_paths(freeze(next_), goal) for next_ in exits[place])
```

The cache starts empty each time a part runs, so answers for the example and the real input never
mix.

### Frozen values

Python can only remember answers for values that cannot change. So `gb` **freezes** every value it
passes to a remembering recipe, unless it can see that the value is a number, a text or `yes`/`no`:

| A value that is | arrives as |
| -- | -- |
| a list or a sack | a tuple |
| a floorplan | a tuple of tuples |
| a stocking | a frozenset |
| a ledger or a tally | a frozenset of (key, value) pairs |
| a number, text, `yes`/`no`, a place | itself |

That is what `freeze(next_)` above does (`gb` cannot tell that `next` is always a text, and freezing a
text changes nothing). Inside the recipe you can read a frozen value but not change it. To change
it, copy it first:

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Santa receives a star for padded best of values.

To padded best of xs, remembering:
    Let mine be xs as a list.
    Put 0 into mine.
    Report the greatest of mine.
```

```python
    return padded_best(freeze(values))
```

A ledger arrives as pairs, so `at KEY` no longer works on it inside the recipe. Pass the value you
need instead of the whole ledger.

### Watch out: the last value of a call

The values of a call stop at a comparison, at `and`/`or` between conditions, at `for each` and at
`where`. So `If safe of levels and done:` means `safe(levels) and done`. But the **last** value takes
as much arithmetic as it can, so a `plus` after a call belongs to its last value:

```gingerbread
The elves unwrapped the gifts as lines called rows.

Part one:
    Let wrong be mix of 2 and 3 plus mix of 4 and 5.
    Santa receives a star for wrong.

Part two:
    Let left-mix be mix of 2 and 3.
    Let right-mix be mix of 4 and 5.
    Santa receives a star for left-mix plus right-mix.

To mix of a and b:
    Report a times b.
```

```input
x
```

```output
part1: 46
part2: 26
```

Part one passes `3 plus mix of 4 and 5` as the second value:

```python
    wrong = mix(2, 3 + mix(4, 5))
```

Give each call its own `Let` first, as part two does, or put the call in parentheses:
`(mix of 2 and 3) plus mix of 4 and 5` is `mix(2, 3) + mix(4, 5)`. Only the last call of a line may
go without them.

More worked examples for this chapter: [Fibonacci](#fibonacci-remembering), [2023 day
9](#2023-day-9-mirage-maintenance), [2023 day 7](#2023-day-7-camel-cards) and [2024 day
11](#2024-day-11-plutonian-pebbles).

## Floorplans

`as a floorplan` unwraps the input as a grid: a list of rows, each a list of characters. A **place**
is a `(row, col)` pair, with row 0 at the top and column 0 on the left. A **direction** is a step
`(row, col)`: `north` is `(-1, 0)`, `east` `(0, 1)`, `south` `(1, 0)`, `west` `(0, -1)`, and the
diagonals are `north-east`, `north-west`, `south-east` and `south-west`. In Python they become the
constants `NORTH`, `EAST`, … at the top of the file.

```gingerbread
The elves unwrapped the gifts as a floorplan called grid.

Part one:
    Let start be the top-left of grid.
    Let corner be the bottom-right of grid.
    The elves whisper the height of grid, the width of grid, corner.
    Let heading be east.
    Let ahead be start moved heading.
    The elves whisper ahead, grid at ahead.
    The elves whisper start moved south by 2.
    The elves whisper heading turned left, heading turned right, heading turned around.
    The elves whisper the neighbors of start in grid.
    The elves whisper the size of the eight neighbors of (1, 1) in grid.
    The elves whisper the four directions, the size of every direction.
    If corner moved east is inside grid:
        The elves whisper "still inside".
    Otherwise:
        The elves whisper "off the edge".
    If start moved north is not inside grid:
        The elves whisper "nothing north of the start".
    grid at start is now "S".
    Show grid.
    Santa receives a star for the count of p in the neighbors of (1, 1) in grid where grid shows "#" at p.
```

```input
.#.
###
..#
```

```output
3 3 (2, 2)
(0, 1) #
(2, 0)
(-1, 0) (1, 0) (0, -1)
[(0, 1), (1, 0)]
8
[(-1, 0), (0, 1), (1, 0), (0, -1)] 8
off the edge
nothing north of the start
S#.
###
..#
part1: 3
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `the top-left of grid` | `(0, 0)` |
| `the bottom-right of grid` | `(len(grid) - 1, len(grid[0]) - 1)` |
| `the height of grid`, `the width of grid` | `len(grid)`, `len(grid[0])` |
| `east` | `EAST` |
| `start moved heading` | `move(start, heading)` |
| `start moved south by 2` | `move(start, SOUTH, 2)` |
| `grid at ahead` | `grid[ahead[0]][ahead[1]]` |
| `heading turned left`, `heading turned right` | `turn_left(heading)`, `turn_right(heading)` |
| `heading turned around` | `(-heading[0], -heading[1])` |
| `the neighbors of start in grid` | `neighbors4(grid, start)` |
| `the eight neighbors of (1, 1) in grid` | `neighbors8(grid, (1, 1))` |
| `the four directions` | `[NORTH, EAST, SOUTH, WEST]` |
| `every direction` | `[NORTH, NORTH_EAST, EAST, SOUTH_EAST, SOUTH, SOUTH_WEST, WEST, NORTH_WEST]` |
| `corner moved east is inside grid` | `0 <= move(corner, EAST)[0] < len(grid) and 0 <= move(corner, EAST)[1] < len(grid[0])` |
| `start moved north is not inside grid` | `not (0 <= move(start, NORTH)[0] < len(grid) and 0 <= move(start, NORTH)[1] < len(grid[0]))` |
| `grid at start is now "S".` | `grid[start[0]][start[1]] = "S"` |
| `grid shows "#" at p` | `grid[p[0]][p[1]] == "#"` |

* The corners are `top-left`, `top-right`, `bottom-left` and `bottom-right`.
* `P moved D` takes one step; `P moved D by N` takes N. A move can leave the grid, so check
  `is inside` (or `is not inside`) before you read the new place. Always move places with `moved`: `P plus D` would glue
  the two pairs together in Python, so `gb` stops and suggests `P moved D`.
* `turned left` and `turned right` turn a quarter, as seen from above with north up: `east turned
  left` is `north`.
* `the neighbors of P in grid` are the up to four places next to P, `the eight neighbors` also the
  diagonal ones. Both leave out places outside the grid, so they are safe to read.
* `grid shows "#" at P` is a short way to write `grid at P is "#"`.
* `move`, `turn_left`, `turn_right`, `neighbors4` and `neighbors8` are small helpers that `gb` copies
  into the file when you use them.

2025 day 4: a roll of paper (`@`) can be taken when fewer than four of its eight neighbors are rolls.
Part one counts those rolls; part two keeps taking them until none is free.

```gingerbread
This is the tale of day 4, 2025.
The elves unwrapped the gifts as a floorplan called shelves.

To find free rolls on grid as a floorplan:
    A list called free.
    For every row below the height of grid:
        For every col below the width of grid:
            Let spot be (row, col).
            If grid shows "@" at spot:
                Let near be the count of n in the eight neighbors of spot in grid where grid shows "@" at n.
                If near is less than 4:
                    Put spot into free.
    Report free.

Part one:
    Santa receives a star for the size of find free rolls on shelves.

Part two:
    Let removed be 0.
    Repeat forever:
        Let free be find free rolls on shelves.
        If free is empty:
            Stop.
        Increase removed by the size of free.
        For each spot in free:
            shelves at spot is now ".".
    Santa receives a star for removed.
```

```input
..@@.@@@@.
@@@.@.@.@@
@@@@@.@.@@
@.@@@@..@.
@@.@@@@.@@
.@@@@@@@.@
.@.@.@.@@@
@.@@@.@@@@
.@@@@@@@@.
@.@.@@@.@.
```

```output
part1: 13
part2: 43
```

### Finding places

`the place where grid shows "S"` finds a character, and `the places in grid` lists places:

```gingerbread
The elves unwrapped the gifts as a floorplan called grid.

Part one:
    Let start be the place where grid shows "S".
    Let rocks be the places in grid showing "#".
    The elves whisper start, rocks.
    The elves whisper the size of the places in grid.
    Let goal be the place where grid shows "E".
    If goal is nothing:
        The elves whisper "no E anywhere".
    Santa receives a star for the size of rocks.
```

```input
.#.
#S#
..#
```

```output
(1, 1) [(0, 1), (1, 0), (1, 2), (2, 2)]
9
no E anywhere
part1: 4
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `the place where grid shows "S"` | `find(grid, "S")` |
| `the places in grid showing "#"` | `places(grid, "#")` |
| `the places in grid` | `places(grid)` |

* `the place where grid shows X` is the first place that shows X, reading row by row from the
  top-left. If no place shows X, it is `nothing`, so check with `is nothing` when X may be missing.
* `the places in grid showing X` lists every place that shows X, in the same order. Without
  `showing`, it lists every place in the grid.
* `find` and `places` are helpers that `gb` copies into the file when you use them:

```python
def find(grid, ch):
    for r, row in enumerate(grid):
        for c, x in enumerate(row):
            if x == ch:
                return (r, c)
    return None
```

### Turning and flipping the grid

Some puzzles turn the whole grid, or read it by columns:

```gingerbread
The elves unwrapped the gifts as a floorplan called grid.

Part one:
    Let rotated be grid turned right.
    Show rotated.
    Let mirrored be grid flipped.
    Show mirrored.
    For each col in the columns of grid:
        The elves whisper col joined by "".
    mirrored at (0, 0) is now "X".
    The elves whisper grid at (2, 0), mirrored at (0, 0).
    Let upside-down be (grid turned right) turned right.
    Show upside-down.
    Santa receives a star for the width of rotated.
```

```input
ab
cd
ef
```

```output
eca
fdb
ef
cd
ab
ace
bdf
e X
fe
dc
ba
part1: 3
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `grid turned right` | `[list(r) for r in zip(*grid[::-1])]` |
| `grid flipped` | `[row[:] for row in grid[::-1]]` |
| `the columns of grid` | `[list(c) for c in zip(*grid)]` |

* `grid turned right` turns the whole grid a quarter clockwise, `grid flipped` turns it upside down
  (last row first), and `the columns of grid` gives the columns as rows.
* All three make a new floorplan. Changing it leaves `grid` alone (above, `mirrored at (0, 0)` became
  `"X"` but `grid at (2, 0)` is still `"e"`), and you can turn or flip the result again. Put the
  inner part in parentheses, as in `(grid turned right) turned right`.
* `turned` depends on what it turns: on a floorplan it turns the grid, on anything else a
  direction. A floorplan only turns right. Turn it right twice to turn it around, and three times to
  turn it left:

```gingerbread-error
This is the tale of day 3, 2024.
The elves unwrapped the gifts as a floorplan called grid.

Part one:
    Let rotated be grid turned left.
    Santa receives a star for rotated.
```

```text
day01.gb line 5: A floorplan can only be turned right, not left. Turn it right three times to turn it left, or twice to turn it around
```

### Arrows

`the direction called X` reads an arrow: `"^"`, `">"`, `"v"` and `"<"`, or the letters `"U"`, `"R"`,
`"D"` and `"L"`, give `north`, `east`, `south` and `west`.

```gingerbread
The elves unwrapped the gifts as lines called moves.

Part one:
    Let spot be (0, 0).
    For each arrow in moves:
        spot is now spot moved the direction called arrow.
    The elves whisper the direction called "^" is north.
    Santa receives a star for spot.
```

```input
^
>
>
v
v
L
```

```output
True
part1: (1, 1)
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `the direction called "^"` | `ARROWS["^"]` |
| `spot moved the direction called arrow` | `move(spot, ARROWS[arrow])` |

`ARROWS` is a dictionary that `gb` writes at the top of the file, next to the direction constants:

```python
ARROWS = {"^": NORTH, ">": EAST, "v": SOUTH, "<": WEST, "U": NORTH, "R": EAST, "D": SOUTH, "L": WEST}
```

### Example: a guard on patrol

2024 day 6: a guard starts at `^` facing north. She walks ahead, turns right whenever a `#` is in
front of her, and stops once she leaves the lab. Part one counts the places she visits; the
official example gives 41.

```gingerbread
This is the tale of day 6, 2024.
The elves unwrapped the gifts as a floorplan called lab.

Part one:
    Let guard be the place where lab shows "^".
    Let heading be the direction called "^".
    A stocking called visited.
    Repeat forever:
        Put guard into visited.
        Let ahead be guard moved heading.
        If ahead is not inside lab:
            Stop.
        If lab shows "#" at ahead:
            heading is now heading turned right.
        Otherwise:
            guard is now ahead.
    Santa receives a star for the size of visited.
```

```input
....#.....
.........#
..........
..#.......
.......#..
..........
.#..^.....
........#.
#.........
......#...
```

```output
part1: 41
part2: None
```

* `If ahead is not inside lab:` tests for "outside": the guard's next step would leave the lab.
* `heading turned right` turns a direction, because `heading` is not a floorplan.

More worked examples for this chapter: [a maze](#a-maze-with-the-short-form-of-search) and [2023 day
17](#2023-day-17-clumsy-crucible).

## Searching

Many puzzles ask for the shortest way through a maze, the cheapest route, every place you can reach,
or how many ways lead to a goal. Gingerbread has one block for all of them, `Search`. It always
becomes plain Python: a few small nested functions and one visible loop, which you can read, and
change in `dayNN.py` if you need to.

### The short form

For a maze on a floorplan, one sentence is enough:

```gingerbread
The elves unwrapped the gifts as a floorplan called maze.

Part one:
    The shortest way through maze from the top-left of maze to the bottom-right of maze, avoiding "#", is called steps.
    Santa receives a star for steps.
```

```input
S..#....
.#.#.##.
.#...#..
.####.#.
......#E
```

```output
part1: 15
part2: None
```

It becomes:

```python
    def steps_next_states(place):
        yield from neighbors4(maze, place)

    def steps_allowed(place):
        return maze[place[0]][place[1]] != "#"

    def steps_is_goal(place):
        return place == (len(maze) - 1, len(maze[0]) - 1)

    steps_starts = [(0, 0)]
    steps = None
    steps_seen = set(steps_starts)
    steps_queue = deque((s, 0) for s in steps_starts)
    while steps_queue:
        steps_state, steps_steps = steps_queue.popleft()
        if steps_is_goal(steps_state):
            steps = steps_steps
            break
        for steps_next in steps_next_states(steps_state):
            if steps_next in steps_seen or not steps_allowed(steps_next):
                continue
            steps_seen.add(steps_next)
            steps_queue.append((steps_next, steps_steps + 1))
```

* `steps` is the number of steps from start to goal, or `nothing` if the goal can't be reached.
* You move to the four neighbors of a place, never diagonally. `, avoiding "#"` skips the places
  that show `#`; leave it out to walk everywhere.
* The short form gives exactly the same Python as the full block below with `Starting from` the
  start, `Stop when place is` the goal, and `Avoiding "#"` if you wrote it. While searching, the
  current place is called `place`, so the goal can't use a name called `place`.

### The full block

```text
Search SPACE for GOAL-KIND, called NAME:
    A state is FIELD, FIELD and FIELD.
    Starting from EXPR, EXPR, EXPR.
    The next states are:
        ... Go to EXPR, EXPR, EXPR.
    Every step costs EXPR.
    Only where COND.
    Avoiding "#".
    Stop when COND.
    Guessing by EXPR.
    Remembering the path.
```

GOAL-KIND says what you want to know:

| GOAL-KIND | Algorithm | NAME holds |
| -- | -- | -- |
| `the shortest way` | BFS (Dijkstra with `Every step costs`) | the steps (or cost) to the first goal, or `nothing` |
| `the cheapest way` | Dijkstra (A\* with `Guessing by`) | the cost to the first goal, or `nothing` |
| `every reachable state` | flood fill | a ledger: state → number of steps from the start |
| `every way` | counting paths | the number of different ways to the goal |

Keep the lines in this order. Only `Starting from` is required, and you can repeat it for several
starts.

* **`A state is …`** names the parts of a state, like `a place, a heading and a run`. Without it the
  state is one value called `state`.
* **`Starting from …`** gives one start state, with one value per field.
* **`The next states are:`** holds ordinary sentences. Each `Go to …` gives one next state, with one
  value per field. Inside it the field names are the parts of the current state.
* **Grid default:** if SPACE is a floorplan and there is no `The next states are:` block, the state
  is one `place`, you step to its four neighbors, and every step costs 1.
* **Roads default:** if SPACE is a [map of roads](#maps-of-roads-graphs) and there is no
  `The next states are:` block, the state is one `place`, you follow its roads, and a step costs the
  road's length (see [roads as a search space](#roads-as-a-search-space)).
* **`Every step costs …`** and **`Only where …`** look at the next state's fields. `Only where`
  drops the next states that don't fit. `Avoiding "#"` (floorplans only) drops places that show
  `#`.
* **`Stop when …`** is the goal, tested on each state as it is taken from the queue.
* **`Guessing by …`** turns Dijkstra into A\* (see [the cheapest way](#the-cheapest-way)).
* **`Remembering the path.`** keeps the way to the goal (see
  [Remembering the path](#remembering-the-path)).
* **Inside a search you can read outside names but not change them.** Read the result after the
  search instead.
* **Helper names:** every name the generated code needs starts with NAME (`heat_best`,
  `heat_heap`), so two searches in one part never collide. Don't give your own names those
  spellings: a name like `heat-best` next to a search called `heat` is an error.

Each line becomes a nested function named after the search: `NAME_next_states`, `NAME_step_cost`,
`NAME_allowed`, `NAME_is_goal` and `NAME_guess`, with the fields as parameters. Only the functions
a search uses are written.

### The shortest way

`the shortest way` counts steps: each `Go to` is one step. Here a number starts at 1, and each step
either doubles it or adds one. How many steps does it take to reach the number in the input?

```gingerbread
The elves unwrapped the gifts as numbers called puzzle.

Part one:
    Let target be the first of puzzle.
    Search puzzle for the shortest way, called presses:
        Starting from 1.
        The next states are:
            Go to state times 2.
            Go to state plus 1.
        Only where state is at most target.
        Stop when state is target.
    Santa receives a star for presses.
```

```input
23
```

```output
part1: 7
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `Search puzzle for the shortest way, called presses:` | `presses_queue = deque((s, 0) for s in presses_starts)` |
| `Starting from 1.` | `presses_starts = [1]` |
| `Go to state times 2.` | `yield state * 2` |
| `Only where state is at most target.` | `return state <= target` |
| `Stop when state is target.` | `return state == target` |

* There is no `A state is` line, so the state is one number called `state`, and the functions are
  called with it directly: `presses_is_goal(presses_state)`.
* SPACE (`puzzle` here) is what the search is about. It only matters for the grid default and for
  `Avoiding`; other searches may name anything.
* `Only where state is at most target` keeps the search finite: without it the numbers would grow
  forever when the goal can't be reached.
* With `Every step costs …`, the shortest way adds up the costs instead of counting steps, and
  becomes Dijkstra, like the cheapest way.

### The cheapest way

`the cheapest way` adds up `Every step costs` and finds the lowest total. 2023 day 17: a crucible
moves through a city of digits, from the top-left to the bottom-right. Entering a block costs its
digit. The crucible may go straight for at most three blocks, then it must turn left or right. So a
state is more than a place: it is the place, the heading, and how many blocks it has gone straight.

```gingerbread
This is the tale of day 17, 2023.
The elves unwrapped the gifts as a floorplan called city.

Part one:
    Search city for the cheapest way, called heat:
        A state is a place, a heading and a run.
        Starting from the top-left of city, east, 0.
        Starting from the top-left of city, south, 0.
        The next states are:
            For each turn in (heading turned left, heading turned right):
                Go to place moved turn, turn, 1.
            If run is less than 3:
                Go to place moved heading, heading, run plus 1.
        Every step costs the digit of city at place.
        Only where place is inside city.
        Stop when place is the bottom-right of city.
    Santa receives a star for heat.
```

```input
2413432311323
3215453535623
3255245654254
3446585845452
4546657867536
1438598798454
4457876987766
3637877979653
4654967986887
4564679986453
1224686865563
2546548887735
4322674655533
```

```output
part1: 102
part2: None
```

The search becomes:

```python
    def heat_next_states(place, heading, run):
        # [L10] For each turn in (heading turned left, heading turned right):
        for turn in (turn_left(heading), turn_right(heading)):
            # [L11] Go to place moved turn, turn, 1.
            yield (move(place, turn), turn, 1)
        # [L12] If run is less than 3:
        if run < 3:
            # [L13] Go to place moved heading, heading, run plus 1.
            yield (move(place, heading), heading, run + 1)

    # [L14] Every step costs the digit of city at place.
    def heat_step_cost(place, heading, run):
        return int(city[place[0]][place[1]])

    # [L15] Only where place is inside city.
    def heat_allowed(place, heading, run):
        return 0 <= place[0] < len(city) and 0 <= place[1] < len(city[0])

    # [L16] Stop when place is the bottom-right of city.
    def heat_is_goal(place, heading, run):
        return place == (len(city) - 1, len(city[0]) - 1)

    # [L7] Starting from the top-left of city, east, 0.
    # [L8] Starting from the top-left of city, south, 0.
    heat_starts = [((0, 0), EAST, 0), ((0, 0), SOUTH, 0)]
    heat = None
    heat_best = {s: 0 for s in heat_starts}
    heat_heap = [(0, next(TIE), 0, s) for s in heat_starts]
    heapq.heapify(heat_heap)
    while heat_heap:
        _, _, heat_cost, heat_state = heapq.heappop(heat_heap)
        if heat_cost > heat_best[heat_state]:
            continue
        if heat_is_goal(*heat_state):
            heat = heat_cost
            break
        for heat_next in heat_next_states(*heat_state):
            if not heat_allowed(*heat_next):
                continue
            heat_new = heat_cost + heat_step_cost(*heat_next)
            if heat_next not in heat_best or heat_new < heat_best[heat_next]:
                heat_best[heat_next] = heat_new
                heapq.heappush(heat_heap, (heat_new, next(TIE), heat_new, heat_next))
```

* A state with several fields is a tuple, so the functions are called as `heat_is_goal(*heat_state)`.
* The two `Starting from` lines start the crucible facing east and facing south.
* The next states can leave the city; `Only where place is inside city` drops them before
  `Every step costs` reads the grid.
* Without `Every step costs`, every step costs 1.

**A\* with `Guessing by`.** Add a guess of the remaining cost, and the search tries the most
promising states first. The guess must never be more than the real remaining cost, or the answer can
be wrong. On a grid where every step costs at least 1, the distance to the goal is a safe guess:

```gingerbread
The elves unwrapped the gifts as a floorplan called city.

Part one:
    Let goal be the bottom-right of city.
    Search city for the cheapest way, called heat:
        Starting from the top-left of city.
        Every step costs the digit of city at place.
        Stop when place is goal.
        Guessing by the distance from place to goal.
    Santa receives a star for heat.
```

```input
13119
91911
11119
19111
11191
```

```output
part1: 10
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `Guessing by the distance from place to goal.` | `return abs(place[0] - goal[0]) + abs(place[1] - goal[1])` |
| `Search city for the cheapest way, called heat:` | `heat_heap = [(heat_guess(s), next(TIE), 0, s) for s in heat_starts]` |
| `Search city for the cheapest way, called heat:` | `heapq.heappush(heat_heap, (heat_new + heat_guess(heat_next), next(TIE), heat_new, heat_next))` |

This search has no `A state is` line and no next states, so it uses the grid default: the state is
one `place`, and the next states are its four neighbors. `Guessing by` only works for the cheapest
way, or for the shortest way with `Every step costs`.

### Every reachable state

`every reachable state` is a flood fill: it visits everything it can reach and has no goal. Its
result is a ledger from each state to the number of steps it took to get there. A search can run in
shared setup, so both parts can use its result:

```gingerbread
The elves unwrapped the gifts as a floorplan called garden.
Search garden for every reachable state, called seen:
    Starting from the top-left of garden.
    Avoiding "#".

Part one:
    Santa receives a star for the size of seen.

Part two:
    Santa receives a star for the greatest of the values of seen.
```

```input
...#....
.#.#.##.
.#...#..
.#####..
.#..#...
.#..#.##
```

```output
part1: 26
part2: 18
```

```python
    seen_starts = [(0, 0)]
    seen = {s: 0 for s in seen_starts}
    seen_queue = deque(seen_starts)
    while seen_queue:
        seen_state = seen_queue.popleft()
        for seen_next in seen_next_states(seen_state):
            if seen_next in seen or not seen_allowed(seen_next):
                continue
            seen[seen_next] = seen[seen_state] + 1
            seen_queue.append(seen_next)
```

Part one counts the reachable places (the four in the closed-off pocket at the bottom are not
among them); part two finds the farthest one. `Stop when`, `Every step costs` and
`Remembering the path` don't work with a flood fill.

### Every way

`every way` counts how many different ways lead from the starts to the goal. 2025 day 11: each line
names a device and the devices its outputs lead to. How many ways lead from `you` to `out`?

```gingerbread
This is the tale of day 11, 2025.
The elves unwrapped the gifts as lines called wiring.
A ledger called outputs.
For each line in wiring:
    Let halves be line split by ": ".
    outputs at the first of halves is now the words of the last of halves.

Part one:
    Search outputs for every way, called paths:
        Starting from "you".
        The next states are:
            If state is in outputs:
                For each next in outputs at state:
                    Go to next.
        Stop when state is "out".
    Santa receives a star for paths.
```

```input
aaa: you hhh
you: bbb ccc
bbb: ddd eee
ccc: ddd eee fff
ddd: ggg
eee: out
fff: out
ggg: out
hhh: ccc fff iii
iii: out
```

```output
part1: 5
part2: None
```

```python
    @functools.cache
    def paths_ways(paths_state):
        if paths_is_goal(paths_state):
            return 1
        return sum(paths_ways(n) for n in paths_next_states(paths_state))

    paths = sum(paths_ways(s) for s in paths_starts)
```

* `every way` needs `Stop when`, and doesn't take `Every step costs` or `Remembering the path`.
* **It only works when there are no loops** (a DAG): if a way can come back to a state it has
  already passed, the count never finishes and Python stops with a `RecursionError`. Very long
  chains (thousands of states in a row) can hit Python's recursion limit too.
* `next` is a fine name in Gingerbread; `gb` writes it as `next_` so Python's own `next` still
  works.

### Remembering the path

Add `Remembering the path.` to a shortest or cheapest search that has `Stop when`. Then
`the path of NAME` is the list of states from the start to the goal, or `nothing` if no way was
found. In Python it is `NAME_path`.

```gingerbread
The elves unwrapped the gifts as a floorplan called maze.

Part one:
    Search maze for the shortest way, called walk:
        Starting from the top-left of maze.
        Avoiding "#".
        Stop when place is the bottom-right of maze.
        Remembering the path.
    The elves whisper the path of walk.
    Santa receives a star for the size of the path of walk.
```

```input
S..#....
.#.#.##.
.#...#..
.####.#.
......#E
```

```output
[(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 3), (2, 4), (1, 4), (0, 4), (0, 5), (0, 6), (0, 7), (1, 7), (2, 7), (3, 7), (4, 7)]
part1: 16
part2: None
```

```python
        if walk_is_goal(walk_state):
            walk = walk_steps
            walk_path = []
            while walk_state is not None:
                walk_path.append(walk_state)
                walk_state = walk_parent[walk_state]
            walk_path.reverse()
            break
```

The path holds the start and the goal, so it is one longer than the number of steps (15). Use
`the path of NAME` in the same part (or recipe) as the search.

### Roads as a search space

A [map of roads](#maps-of-roads-graphs) can be the SPACE of a search, just like a floorplan. Leave
out `The next states are:`: the state is the `place` you are at, and the next states are the places
its roads lead to. `the cheapest way` adds up the lengths of the roads, `the shortest way` counts
the roads.

The elves deliver from the workshop to the village. Part one finds the cheapest trip in miles, part
two the trip over the fewest roads:

```gingerbread
The elves unwrapped the gifts as lines called rows.
A map of roads called towns.
For each row in rows:
    Read row as "{here} to {there} = {miles}".
    Add a road from here to there of length miles both ways to towns.

Part one:
    Search towns for the cheapest way, called trip:
        Starting from "Workshop".
        Stop when place is "Village".
        Remembering the path.
    The elves whisper the path of trip.
    Santa receives a star for trip.

Part two:
    Search towns for the shortest way, called hops:
        Starting from "Workshop".
        Stop when place is "Village".
    Santa receives a star for hops.
```

```input
Workshop to Village = 20
Workshop to Mill = 4
Mill to Bridge = 5
Bridge to Village = 6
Mill to Village = 15
```

```output
['Workshop', 'Mill', 'Bridge', 'Village']
part1: 15
part2: 1
```

The cheapest way takes the long way round, over the mill and the bridge (4 + 5 + 6 = 15 miles); the
fewest roads is the direct road, 1. The next states and the cost of a step come from the map:

```python
    def trip_next_states(place):
        yield from towns[place]
```

```python
            trip_new = trip_cost + towns[trip_state][trip_next]
```

| Gingerbread | Python |
| -- | -- |
| `Search towns for the cheapest way, called trip:` | `trip_new = trip_cost + towns[trip_state][trip_next]` |
| `Search towns for the shortest way, called hops:` | `hops_queue.append((hops_next, hops_steps + 1))` |

* `Every step costs …`, `Only where …`, `Stop when …` and `Remembering the path.` work as on a
  floorplan. `Every step costs` replaces the road lengths.
* `every reachable state` on a map of roads finds every place you can get to, and `every way`
  counts the ways (when the roads never lead back).
* With your own `The next states are:` block, SPACE is only a name again, as in the other searches.

Worked example: [2017 day 12](#2017-day-12-digital-plumber).

### Search rules

`gb` stops with an error when a search can't give a sensible answer:

* `Stop when` with `every reachable state` (a flood fill has no goal).
* `every way` without `Stop when`.
* `Every step costs` or `Remembering the path` with `every reachable state` or `every way`.
* `Remembering the path` without `Stop when`.
* Two searches with the same NAME in one part or recipe.
* A name of your own that is spelled like one of the search's helper names (`NAME_seen`,
  `NAME_best`, `NAME_queue`, …).
* `the path of NAME` outside the part or recipe the search ran in.
* A sentence inside the search that changes a name from outside it.

```gingerbread-error
The elves unwrapped the gifts as a floorplan called garden.

Part one:
    Search garden for every reachable state, called seen:
        Starting from the top-left of garden.
        Stop when place is the bottom-right of garden.
    Santa receives a star for the size of seen.
```

```text
day01.gb line 6: 'every reachable state' visits everything and has no goal; drop 'Stop when'
```

```gingerbread-error
The elves unwrapped the gifts as a floorplan called maze.

Part one:
    Let tries be 0.
    Search maze for the shortest way, called walk:
        A state is a place.
        Starting from the top-left of maze.
        The next states are:
            Increase tries.
            Go to place moved east.
        Stop when place is the bottom-right of maze.
    Santa receives a star for walk.
```

```text
day01.gb line 9: A search cannot change tries, which belongs outside it; read the result after the search
```

More worked examples for this chapter: [a maze](#a-maze-with-the-short-form-of-search) and [2023 day
17](#2023-day-17-clumsy-crucible).

## More algorithms

Two more single-sentence algorithms. Each becomes a call to a small helper that `gb` copies into
the file.

### Binary search

`the smallest N from LO to HI where COND` is the first whole number N between LO and HI (both
included) for which COND is true, or `nothing` if there is none. It halves the range at each step,
so a range of a million numbers takes only 20 tests.

How long must the side of a square be to hold N presents? And how many rows does a triangle of
presents (1 in the top row, 2 in the next, …) need to hold at least 100?

```gingerbread
The elves unwrapped the gifts as numbers called targets.

Part one:
    For each goal in targets:
        Let side be the smallest k from 0 to goal where k times k is at least goal.
        The elves whisper goal, "needs a square of side", side.
    Santa receives a star for the smallest n from 1 to 100 where n times n is more than 5000.

Part two:
    Let rows-needed be the smallest r from 1 to 1000 where r times (r plus 1) divided by 2 is at least 100.
    Santa receives a star for rows-needed.
```

```input
10 16 1000000
```

```output
10 needs a square of side 4
16 needs a square of side 4
1000000 needs a square of side 1000
part1: 71
part2: 14
```

```python
        side = smallest_where(0, goal, lambda k: k * k >= goal)
```

| Gingerbread | Python |
| -- | -- |
| `the smallest k from 0 to goal where k times k is at least goal` | `smallest_where(0, goal, lambda k: k * k >= goal)` |
| `the smallest r from 1 to 1000 where r times (r plus 1) divided by 2 is at least 100` | `smallest_where(1, 1000, lambda r: r * (r + 1) // 2 >= 100)` |

* **COND must be false up to some N and true from there on**, like "the square is big enough". The
  search only tests a few numbers, so for a COND that goes back and forth, the answer is wrong.
* N is a new name that only COND sees. COND may call a recipe, so it can be a whole simulation, as
  in [2024 day 18](#2024-day-18-ram-run).

Worked example: [2024 day 18](#2024-day-18-ram-run).

### Polygons

`the area of polygon pts` is the area inside a polygon, given by its corners in order, going round
either way (the shoelace formula). `the inner points of polygon pts` counts the whole-number points
strictly inside it (Pick's theorem). The corners are pairs of whole numbers, such as places.

A 4 by 4 square has area 16 and 9 points inside it. The input is an L-shaped field, one corner per
line:

```gingerbread
The elves unwrapped the gifts as number lines called corners.

Part one:
    Let square be [(0, 0), (0, 4), (4, 4), (4, 0)].
    The elves whisper the area of polygon square, the inner points of polygon square.
    Santa receives a star for the area of polygon corners.

Part two:
    Santa receives a star for the inner points of polygon corners.
```

```input
0 0
0 4
2 4
2 2
4 2
4 0
```

```output
16 9
part1: 12
part2: 5
```

| Gingerbread | Python |
| -- | -- |
| `the area of polygon square` | `polygon_area(square)` |
| `the inner points of polygon square` | `inner_points(square)` |
| `the area of polygon corners` | `polygon_area(corners)` |

* The area of a polygon with whole-number corners can end in a half; `the area of polygon` rounds it
  down. `the inner points` counts exactly.
* The points on the edges are not inner points. For puzzles that count squares of a grid, such as
  a dug-out trench, add the length of the edge: the squares on the edge plus the inner points are
  all the squares, as in [2023 day 18](#2023-day-18-lavaduct-lagoon).

Worked example: [2023 day 18](#2023-day-18-lavaduct-lagoon).

## Phrasebook: Python → Gingerbread

| Python | Gingerbread |
| -- | -- |
| `for x in xs:` | `For each x in xs:` |
| `for i, x in enumerate(xs):` | `For each x at i in xs:` |
| `for a, b in pairs:` | `For each a and b in pairs:` |
| `for k, v in d.items():` | `For each k and v in d:` (d a ledger or tally) |
| `for x in range(a, b + 1):` | `For every x from a to b:` |
| `for x in range(n):` | `For every x below n:` |
| `for _ in range(n):` | `Repeat n times:` |
| `while True:` | `Repeat forever:` |
| `len(xs)` | `the size of xs` |
| `xs[-1]`, `xs[1:]`, `xs[:3]` | `the last of xs`, `the rest of xs`, `the first 3 of xs` |
| `sum(xs)`, `min(xs)`, `max(xs)` | `the sum of xs`, `the least of xs`, `the greatest of xs` |
| `sum(x * x for x in xs if x > 2)` | `the sum of x times x for each x in xs where x is more than 2` |
| `[f(x) for x in xs]` | `the list of … for each x in xs` |
| `any(x > 3 for x in xs)` | `any x in xs where x is more than 3` |
| `sum(1 for x in xs if x > 3)` | `the count of x in xs where x is more than 3` |
| `max(xs, key=len)` | `the greatest of xs by the size of it` |
| `sorted(xs, key=lambda p: p[1])` | `xs sorted by it at 1` |
| `list(zip(xs, ys))` | `xs paired with ys` |
| `re.findall(r"-?\d+", s)` as ints | `the numbers in s` |
| `re.findall(r"\d+", s)` as ints | `the whole numbers in s` (no minus signs) |
| `int(s)` | `the number of s` (or `the digit of c` for one character) |
| `ints(s)[0]` | `the number in s` (the first number anywhere in `s`) |
| `s.split(",")`, `",".join(...)` | `s split by ","`, `xs joined by ","` |
| `s.strip()` | `s trimmed` |
| `a // b`, `a / b`, `a % b` | `a divided by b`, `a divided exactly by b`, `a modulo b` |
| `x if c else y` | `x if c, otherwise y` |
| `set()`, `s.add(x)` | `A stocking called s.`, `Put x into s.` |
| `defaultdict(int)` | `A ledger called d with default 0.` |
| `Counter(xs)` | `xs as a tally` |
| `c[x] += 1` | `Count x in c.` |
| `c.most_common(3)` | `the 3 most common in c` |
| `print(a, b)` | `The elves whisper a, b.` |
| `return answer` (in `part1`) | `Santa receives a star for answer.` |
| `xs.pop()`, `xs[-1]` (a stack) | `Take x from xs.`, `the top of xs` (xs a sack) |
| `q = deque()` | `A chimney called q.` |
| `q.append(x)`, `q.appendleft(x)` | `Put x into q.`, `Put x at the front of q.` |
| `q.popleft()`, `q.pop()` | `Take x from q.`, `Take x from the back of q.` (q a chimney) |
| `heapq.heappush(w, (c, x))` | `Put x into w with priority c.` (w a workshop) |
| `c, x = heapq.heappop(w)` | `Take x and c from w.` |
| `lo <= x <= hi` for a range | `x is within s` (s a span) |
| `def f(a, b): ... return v` | `To f of a and b:` … `Report v.` |
| `@functools.cache def f(a, b)` | `To f of a and b, remembering:` |
| `a, b = pair`, `a, b = b, a` | `Unpack pair into a and b.`, `Swap a and b.` |
| `m = re.fullmatch(r"(.*?)-(.*?)", s)`, `if m: a, b = m.groups()` | `If s matches "{a}-{b}":` (pieces of digits become ints) |
| `bool(re.fullmatch(r"(.*?)-(.*?)", s))` | `s matches "{a}-{b}"` |
| `a, b = re.fullmatch(r"(.*?),(.*?)", s).groups()` | `Read s as "{a},{b}".` (stops with an error if `s` doesn't fit) |
| `for m in re.finditer(r"mul\((\d+),(\d+)\)", s):` | `For each match of "mul({a},{b})" in s:` |
| `re.findall(r"mul\((\d+),(\d+)\)", s)` | `every match of "mul({a},{b})" in s` (see [the scanning rule](#scanning-for-each-match-of-and-every-match-of)) |
| `grid[p[0]][p[1]]`, `(p[0] + d[0], p[1] + d[1])` | `grid at p`, `p moved d` (grid a floorplan) |
| BFS / Dijkstra / flood fill | `Search grid for the shortest way, called steps:` (see [Searching](#searching)) |
| `for a, b in itertools.combinations(xs, 2):` | `For every pair a and b in xs:` |
| `for g in itertools.combinations(xs, 3):` | `For every group g of 3 in xs:` |
| `for o in itertools.permutations(xs):` | `For every order o of xs:` |
| `for c in itertools.product(ops, repeat=3):` | `For every choice c of 3 from ops:` |
| `for a, b in itertools.product(xs, ys):` | `For every choice a from xs and b from ys:` |
| `while x != prev: prev = x; ...` | `Repeat until x stops changing:` |
| a billion rounds with cycle detection | `Repeat 1000000000 times, skipping cycles in x:` |
| `d = deque(xs)`, `d.rotate(n)` | `Let d be xs as a garland.`, `Rotate d by n.` |
| union-find | `A family called f.`, `Join a and b in f.`, `a and b are related in f` |
| `g = defaultdict(dict)`, `g[a][b] = n` | `A map of roads called g.`, `Add a road from a to b of length n to g.` |
| topological sort | `the order of g by dependencies` (g a map of roads) |
| binary search for the first `n` where `f(n)` | `the smallest n from lo to hi where f of n` |
| shoelace formula, Pick's theorem | `the area of polygon pts`, `the inner points of polygon pts` |

## Errors and how to fix them

`gb` reports the first problem it finds, with the file and line: `day01.gb line 4: …`. These are
the ones you will meet most.

**A reserved word as a name.** Many good names are taken by the sentence forms (see
[Reserved words](#reserved-words)). Pick another word.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let total be 0.
```

```text
day01.gb line 4: 'total' is a reserved word and cannot be a name. Did you mean:
    "Let NAME be X."
    "NAME is now X."
    "Increase NAME by X."
```

**A name that doesn't exist yet.** `is now`, `Increase`, `Decrease` and `Multiply` change a name, so
it must exist first. Create it with `Let splits be 0.` or `0 is called splits.`

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Increase splits by 1.
```

```text
day01.gb line 4: splits is not known yet; use 'Let splits be …' first
```

Reading a name that doesn't exist gives `I don't know NAME yet; create it first, e.g. 'Let NAME be
…'`. Often that is a missing space around a minus: `n-1` is a name, `n - 1` or `n minus 1` is a
subtraction.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let n be 5.
    Santa receives a star for n-1.
```

```text
day01.gb line 5: I don't know n-1 yet; create it first, e.g. 'Let n-1 be …'
```

**A missing full stop.** Every sentence ends with `.`, or with `:` when it opens a block.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let n be 0
```

```text
day01.gb line 4: a sentence must end with '.' or ':'
```

**A missing colon.** Without its `:`, a block opener such as `If …`, `For each …` or `While …` does
not open a block: the deeper line below it becomes a continuation line of the same sentence. When
that sentence makes no sense, but its first line would open a block with a `:`, `gb` says so.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    For each row in rows
        Whisper row.
```

```text
day01.gb line 4: this sentence continues on line 5; did you forget ':' at the end of line 4?
```

**A sentence `gb` doesn't know.** Check the [Cheat sheet](#cheat-sheet) for the right form; output
is `The elves whisper …`.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Print the size of rows.
```

```text
day01.gb line 4: I don't understand "Print the size of rows." Did you mean:
    "Whisper X."
    "Put X at the front of NAME."
    "Take NAME from the back of NAME."
```

**Kind unknown.** `Put`, `Remove`, `Count` and `For each k and v in` need to know whether a name is
a list, a stocking, a ledger or a tally. Create it with `A stocking called seen.`, or convert it:
`Let seen be … as a stocking.`

```gingerbread-error
The elves unwrapped the gifts as number lines called reports.

Part one:
    Let seen be the first of reports.
    Put 3 into seen.
```

```text
day01.gb line 5: Tell me what seen is, e.g. "A stocking called seen." or "from seen as a sack"
```

**Indentation.** Blocks are indented by exactly 4 spaces, never tabs.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
  Let n be 0.
```

```text
day01.gb line 4: indentation must be a multiple of 4 spaces, found 2
```

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    For each row in rows:
    Santa receives a star for 1.
```

```text
day01.gb line 4: a sentence ending in ':' must be followed by a block indented 4 more spaces
```

**The answer outside a part.** `Santa receives a star for …` returns from `part1` or `part2`, so it
must be inside one. The same goes for `Stop.` and `Skip.`, which only work inside a loop.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.
Santa receives a star for the size of rows.
```

```text
day01.gb line 2: Santa can only receive a star inside 'Part one:' or 'Part two:'
```

**A generator without its frame.** `… for each x in xs` needs `the sum of`, `the list of` and so
on in front, or parentheses around it.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let sizes be the size of row for each row in rows.
```

```text
day01.gb line 4: a generator needs parentheses, e.g. '(EXPR for each NAME in VALUES)', unless it is 'the sum|product|least|greatest|list|set of EXPR for each NAME in VALUES'. Did you mean:
    "Let NAME be X."
    "For each NAME in VALUES:"
    "For each match of "PATTERN" in X:"
```

**A reserved word as a placeholder.** Placeholders follow the same rules as names: `{count}`,
`{total}`, `{rest}` and the number words are taken. Rename the piece, e.g. `{amount}`.

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    For each row in rows:
        If row matches "{count} x {item}":
            The elves whisper item.
```

```text
day01.gb line 5: {count} in the pattern "{count} x {item}": 'count' is a reserved word and cannot be a name
```

**A line that doesn't fit `Read … as`.** This one is not caught by `gb` but when the program runs:
`Read` stops it with a `ValueError` that names the line, the text and the pattern. `gb run` shows
it like any [crash](#when-your-solution-crashes):

```text
day01.gb line 4: Read the first of rows as "crates: {low}, {high}".
ValueError: line 4: 'crates: 7; -3' does not match "crates: {low}, {high}"
```

Check the text with `The elves whisper …`; often a separator differs (`;` for `,`) or there is an
extra space. If some lines legitimately differ, use `If … matches` instead.

**Arithmetic on a span.** `the span from A to B` takes the shortest end it can, so
`the span from a to a plus n minus 1` would mean `(the span from a to a) plus n minus 1`, which
crashes when it runs. `gb` stops it while checking:

```gingerbread-error
The elves unwrapped the gifts as number lines called rows.

Part one:
    Let a be 3.
    Let n be 4.
    Let s be the span from a to a plus n minus 1.
    Santa receives a star for the length of s.
```

```text
day01.gb line 6: 'plus' does not work on a span. Put the end in parentheses: the span from A to (B plus N)
```

Write `the span from a to (a plus n minus 1)`. Adding to or subtracting from a name that holds a
span, such as `s plus 1`, gives the same error with "Build a new span instead".

## The gb command

Run every command from anywhere inside a workspace (a folder set up with `gb init`). `YEAR DAY` may be
left out inside a day folder like `2025/day01`.

| Command | Does |
| -- | -- |
| `gb init` | make the current folder a workspace: write `gingerbread.toml` and `template.gb` |
| `gb new 2025 1` | create `2025/day01` with `input`, the examples and `day01.gb`, then build |
| `gb build 2025 1` | transpile `day01.gb` to `day01.py` (refuses if `day01.py` was edited by hand) |
| `gb build 2025 1 --force` | transpile and overwrite `day01.py` anyway |
| `gb run 2025 1` | build, then run `day01.py` on `input` |
| `gb run 2025 1 --example 2` | the same on `input_example2` |
| `gb run 2025 1 --trace` | on a crash, also show the full Python traceback |
| `gb check 2025 1` | parse and check only, print errors and warnings |
| `gb show 2025 1` | print the generated Python without writing it |
| `gb run 2025 1 --pypy` | the same on PyPy 3.11 instead of CPython |
| `gb watch 2025 1 --example 1` | rebuild and rerun on every save |
| `gb watch 2025 1 --pypy` | rebuild and rerun on every save, on PyPy 3.11 |

`gb run` runs `day01.py` with the same Python that runs `gb`, in the day folder. Generated files only need
Python 3.11 or newer.

`gb run --pypy` (and `gb watch --pypy`) runs `dayNN.py` on PyPy 3.11 instead of CPython, via
`uv run --no-project --python pypy@3.11 dayNN.py <inputfile>` in the day folder. Use it for
brute-force days. Crashes are still reported as the `.gb` line that caused them.

`gb` never installs PyPy itself: if uv has no PyPy 3.11, `gb run --pypy` stops with an error.
Install it once with `uv python install pypy@3.11`.

## Highlighting in VS Code

`editors/vscode-gingerbread/` is a small VS Code extension that highlights `.gb` files. To install
it, link the folder into your VS Code extensions and restart VS Code:

```sh
ln -s "$PWD/editors/vscode-gingerbread" ~/.vscode/extensions/gingerbread
```

Or package it with `npx @vscode/vsce package --no-dependencies --allow-missing-repository
--skip-license` (inside the folder) and install the result with
`code --install-extension gingerbread-0.1.0.vsix`.

It colours reserved words, kind names, directions and corners, strings with their `{name}`
placeholders, numbers and number words, and the `Santa receives a star for` answer. `Note:` lines
show as comments, and narrators such as `The elves` are dimmed. Toggle Line Comment adds `Note:`, and
a new line after a `:` is indented. The grammar is generated from the parser's reserved words with
`uv run python editors/vscode-gingerbread/generate.py`; after a change to the vocabulary, regenerate
it, or a test fails.

## What's next

The language itself is complete: everything planned for M1 to M4 is built and described here. The
first items of M5, the polish milestone, are done too: [highlighting in VS
Code](#highlighting-in-vs-code) and the [span hint](#errors-and-how-to-fix-them). The rest of M5 is
smaller improvements found while solving real puzzles. When a puzzle needs something Gingerbread can't say,
write that part in Python: edit `dayNN.py` by hand (see
[the generated dayNN.py](#the-generated-daynnpy-and-dropping-down-to-python)).
