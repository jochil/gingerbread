# Learn Gingerbread, step by step

This tutorial takes you from your first two-line program to a full Advent of Code solution. Each
lesson adds one idea, shows it in a small program, and ends with an exercise. You don't need to know
Python, but if you do, each lesson shows what your sentences turn into.

When you want to look something up, use the [manual](MANUAL.md). It has every form, a cheat sheet
and many more examples. This tutorial is the guided path; the manual is the map.

Every program in this file is tested: it transpiles, and it prints exactly the output shown. So if
you copy one into a `dayNN.gb` file, it works.

Lessons:

1. [Your first tale](#lesson-1-your-first-tale)
2. [Names and numbers](#lesson-2-names-and-numbers)
3. [Deciding](#lesson-3-deciding)
4. [Repeating](#lesson-4-repeating)
5. [Shared setup and two parts](#lesson-5-shared-setup-and-two-parts)
6. [Lists](#lesson-6-lists)
7. [Reading input](#lesson-7-reading-input)
8. [Collections](#lesson-8-collections)
9. [Strings and patterns](#lesson-9-strings-and-patterns)
10. [Recipes](#lesson-10-recipes)
11. [Floorplans](#lesson-11-floorplans)
12. [Searching](#lesson-12-searching)
13. [Capstone: 2023 day 3, Gear Ratios](#lesson-13-capstone-2023-day-3-gear-ratios)
14. [Where next](#where-next)

## Lesson 1: Your first tale

**Goal:** write, run and read a complete Gingerbread program.

A Gingerbread program is called a **tale**. You write it in a file like `day01.gb`, as short English
sentences. The `gb` command turns it into a Python file, `day01.py`, and runs it on your puzzle
input.

First install `gb` and set up a folder for your solutions, as the manual's
[quick start](MANUAL.md#quick-start) shows:

```sh
uv tool install "gingerbread[aocd] @ git+https://github.com/jochil/gingerbread"
mkdir advent && cd advent
gb init
```

Then start a day. We'll use last year's first puzzle, which you'll solve in
[lesson 9](#lesson-9-strings-and-patterns):

```sh
gb new 2025 1
cd 2025/day01
```

This makes the folder `2025/day01`, downloads your puzzle input and the examples, and writes a
starting `day01.gb`. Before solving anything, open it and change it to this warm-up:

```gingerbread
This is the tale of day 1, 2025.
The elves unwrapped the gifts as lines called rows.

Part one:
    The elves whisper "Hello from the North Pole!".
    Santa receives a star for the size of rows.

Part two:
    Santa receives a star for the size of rows.
```

For this warm-up, replace the contents of `input_example1` with these three lines

```input
snow
tinsel
cocoa
```

and run `gb run --example 1`. The program prints

```output
Hello from the North Pole!
part1: 3
part2: 3
```

Line by line:

* `This is the tale of day 1, 2025.` is the **header**. It is optional, but it helps you see which
  puzzle a file solves.
* `The elves unwrapped the gifts as lines called rows.` reads the input. `rows` is now the list of
  input lines. You'll meet other ways to read the input in [lesson 7](#lesson-7-reading-input).
* `Part one:` ends with a colon, so it **opens a block**. The lines that belong to it are indented
  by 4 spaces.
* `The elves whisper …` prints something. Use it to look at values while you work.
* `Santa receives a star for …` is the **answer** of the part. `gb` prints it as `part1: …`.
* `the size of rows` is the number of lines.

Every sentence ends with a full stop, or with a colon when it opens a block.

**What the Python looks like.** `gb` writes a plain `day01.py` next to your tale. Each sentence
becomes a comment above the code it turned into:

```python
def part1(lines):
    rows = parse(lines)
    # [L5] The elves whisper "Hello from the North Pole!".
    print("Hello from the North Pole!")
    # [L6] Santa receives a star for the size of rows.
    return len(rows)
```

You can print that Python without writing the file with `gb show`. While you work, let `gb`
rerun your tale every time you save it:

```sh
gb watch --example 1
```

Press Ctrl-C to stop watching. When the example gives the right answer, run `gb run` for your
real input.

**A common mistake.** Forget the full stop, and `gb` tells you which line needs it:

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Santa receives a star for the size of rows
```

```text
day01.gb line 4: a sentence must end with '.' or ':'
```

**Try it.** Write a tale whose part one whispers `Ho ho ho` and gives no answer at all, and whose
part two answers the number of lines. What does part one print? (Hint: `whisper` can print several
values, separated by commas.)

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as lines called rows.

Part one:
    The elves whisper "Ho", "ho", "ho".

Part two:
    Santa receives a star for the size of rows.
```

```input
star
bell
```

```output
Ho ho ho
part1: None
part2: 2
```

Values that you whisper together are printed with a space between them. A part without an answer
prints `None`, Python's word for "nothing". That lets you start with part one only.

</details>

## Lesson 2: Names and numbers

**Goal:** store values under names, change them and do arithmetic.

`Let NAME be VALUE.` gives a value a name. `VALUE is called NAME.` does the same, if that reads
better. To change a name that already exists, write `NAME is now VALUE.` For the most common
changes there are short sentences: `Increase n.`, `Increase n by 5.`, `Decrease n by 2.` and
`Multiply n by 3.`

Arithmetic works with words or with symbols: `plus` or `+`, `minus` or `-`, `times` or `*`,
`divided by` or `/`. `divided by` rounds down to a whole number, and `modulo` gives the remainder.

Each line of this input is one child who wants cookies:

```gingerbread
The elves unwrapped the gifts as lines called orders.

Part one:
    Let children be the size of orders.
    3 is called cookies-each.
    Let cookies be children times cookies-each.
    Increase cookies by 2.
    The elves whisper children, "children want", cookies, "cookies".
    Santa receives a star for cookies.

Part two:
    Let cookies be the size of orders * 3.
    Let tins be cookies divided by 4.
    Let leftover be cookies modulo 4.
    The elves whisper tins, "tins and", leftover, "cookies left over".
    cookies is now tins * 4 + leftover.
    Santa receives a star for cookies.
```

```input
Alabaster
Bushy
Pepper
Shinny
Wunorse
```

```output
5 children want 17 cookies
part1: 17
3 tins and 3 cookies left over
part2: 15
```

* A name is one lowercase word. It may have digits and inner hyphens, like `cookies-each`.
* Because a hyphen can be part of a name, a symbolic minus needs spaces: `a - b`. `a-b` is a name.
* The two parts have their own names. Part two has its own `cookies`, which has nothing to do with
  part one's.
* `divided by` rounds down: 15 cookies fill 3 tins of 4, and `modulo` leaves 3.

| Gingerbread | Python |
| -- | -- |
| `Let children be the size of orders.` | `children = len(orders)` |
| `3 is called cookies-each.` | `cookies_each = 3` |
| `children times cookies-each` | `children * cookies_each` |
| `Increase cookies by 2.` | `cookies += 2` |
| `cookies divided by 4` | `cookies // 4` |
| `cookies modulo 4` | `cookies % 4` |
| `cookies is now tins * 4 + leftover.` | `cookies = tins * 4 + leftover` |

There is more: `2 to the power of 10`, `negative n`, and `7 divided exactly by 2` for a result with
a fraction (`3.5`). Use parentheses to group, as in `(a plus b) times 2`. You can try these in any
part:

```gingerbread
Let n be 7.
The elves whisper n divided by 2, n modulo 2, n divided exactly by 2.
The elves whisper 2 to the power of 10, negative n, (n plus 1) times 2.
```

```input
x
```

```output
3 1 3.5
1024 -7 16
part1: None
part2: None
```

**A common mistake.** Some words belong to the sentence forms and cannot be names. `total` is one
of them:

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

Others that are tempting are `count`, `size`, `first`, `last`, `rest`, `top`, `each` and the number
words `zero` to `twelve`. Pick another word: `amount`, `found`, `best`, `n`.

And `is now` only changes a name that exists. That catches typos:

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    Let presents be 4.
    presnets is now 5.
```

```text
day01.gb line 5: presnets is not known yet; use 'Let presnets be …' first
```

**Try it.** Each line of the input is one present. A sleigh holds 4 presents. Part one: how many
trips does the sleigh make, if a trip with fewer presents still counts? Part two: how many presents
go on the last trip, if the presents don't fill the sleigh evenly? (Hint: add 3 before you divide.)

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as lines called presents.

Part one:
    Let trips be (the size of presents plus 3) divided by 4.
    Santa receives a star for trips.

Part two:
    Santa receives a star for the size of presents modulo 4.
```

```input
kite
sled
drum
book
yo-yo
skates
```

```output
part1: 2
part2: 2
```

Six presents need two trips: four, then two. Adding 3 before dividing rounds up instead of down.

</details>

## Lesson 3: Deciding

**Goal:** do different things depending on a value.

`If CONDITION:` opens a block that runs only when the condition holds. `Otherwise if …:` tries the
next condition, and `Otherwise:` catches everything else. In a condition, `is` means "equals".

This lesson reads the input in a new way: `as numbers called values` gives you every whole number in
the input, and `the first of values` is the first one. You'll learn more about both in lessons 6
and 7.

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let temperature be the first of values.
    If temperature is less than 0:
        The elves whisper "Frost! Perfect for sledding.".
    Otherwise if temperature is at most 5:
        The elves whisper "Cold. Wear a scarf.".
    Otherwise:
        The elves whisper "Too warm for snow.".
    Santa receives a star for temperature.

Part two:
    Let temperature be the first of values.
    Let clothes be "coat" if temperature is less than 10, otherwise "sweater".
    If temperature is between -10 and 0 and clothes is not "sweater":
        The elves whisper "Good weather for a snowman.".
    Santa receives a star for clothes.
```

```input
-3
```

```output
Frost! Perfect for sledding.
part1: -3
Good weather for a snowman.
part2: coat
```

* `X if CONDITION, otherwise Y` is a value that picks one of two. Note the comma.
* `is between A and B` includes both ends.
* Join conditions with `and` and `or`, and turn one around with `not`.

| Gingerbread | Python |
| -- | -- |
| `If temperature is less than 0:` | `if temperature < 0:` |
| `Otherwise if temperature is at most 5:` | `elif temperature <= 5:` |
| `Otherwise:` | `else:` |
| `"coat" if temperature is less than 10, otherwise "sweater"` | `"coat" if temperature < 10 else "sweater"` |
| `temperature is between -10 and 0` | `-10 <= temperature <= 0` |
| `clothes is not "sweater"` | `clothes != "sweater"` |

The other comparisons are `is more than`, `is at least`, `is greater than`, and the symbols
`== != < > <= >=`.

**A common mistake.** Forget the colon after `If`, and the line below looks like the rest of the
same sentence. `gb` notices:

```gingerbread-error
The elves unwrapped the gifts as numbers called values.

Part one:
    If the first of values is 0
        The elves whisper "zero".
```

```text
day01.gb line 4: this sentence continues on line 5; did you forget ':' at the end of line 4?
```

**Try it.** A year is a leap year when it can be divided by 4, except years that can be divided by
100, which are not, except years that can be divided by 400, which are. Part one answers `"leap"`
or `"common"` for the first year of the input, using `If` and `Otherwise if`. Part two answers yes
or no for the last year (`the last of values`), in a single condition.

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let year be the first of values.
    If year modulo 400 is 0:
        Santa receives a star for "leap".
    Otherwise if year modulo 100 is 0:
        Santa receives a star for "common".
    Otherwise if year modulo 4 is 0:
        Santa receives a star for "leap".
    Otherwise:
        Santa receives a star for "common".

Part two:
    Let year be the last of values.
    Santa receives a star for year modulo 4 is 0 and year modulo 100 is not 0 or year modulo 400 is 0.
```

```input
1900 2024
```

```output
part1: common
part2: True
```

The answer may come in the middle of a part: the part ends right there. A condition is a value too,
`True` or `False`. `and` binds tighter than `or`, just like in Python.

</details>

## Lesson 4: Repeating

**Goal:** run sentences again and again.

`For each n in values:` runs its block once for every item of a list, with `n` standing for the
item. `Skip.` jumps to the next item, and `Stop.` leaves the loop. `For each n at i in values:` also
gives you the position `i`, counting from 0.

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let evens be 0.
    For each n in values:
        If n modulo 2 is 1:
            Skip.
        Increase evens by n.
    Santa receives a star for evens.

Part two:
    Note: how many numbers does it take until their sum passes 20?
    Let running be 0.
    Let needed be 0.
    For each n at i in values:
        Increase running by n.
        If running is more than 20:
            needed is now i plus 1.
            Stop.
    Santa receives a star for needed.
```

```input
4 7 2 9 6 1
```

```output
part1: 12
part2: 4
```

Part one adds up 4, 2 and 6. In part two, 4 + 7 + 2 + 9 is 22, more than 20 after the fourth number.
A line that starts with `Note:` is a comment for the reader; `gb` copies it into the Python as a
`#` comment.

There are more loops. `For every` counts through numbers, `Repeat` runs a block a number of times,
and `While` and `Until` run while a condition holds, or until it does:

```gingerbread
For every x from 1 to 3:
    The elves whisper "from-to", x.
For every x from 3 down to 1:
    The elves whisper "down", x.
For every x below 3:
    The elves whisper "below", x.
Let n be 1.
Repeat 3 times:
    Multiply n by 2.
While n is less than 100:
    Multiply n by 3.
Until n is 6:
    Decrease n by 30.
The elves whisper n.
```

```input
x
```

```output
from-to 1
from-to 2
from-to 3
down 3
down 2
down 1
below 0
below 1
below 2
6
part1: None
part2: None
```

| Gingerbread | Python |
| -- | -- |
| `For each n in values:` | `for n in values:` |
| `For each n at i in values:` | `for i, n in enumerate(values):` |
| `Skip.` | `continue` |
| `Stop.` | `break` |
| `For every x from 1 to 3:` | `for x in range(1, 3 + 1):` |
| `For every x from 3 down to 1:` | `for x in range(3, 1 - 1, -1):` |
| `For every x below 3:` | `for x in range(3):` |
| `Repeat 3 times:` | `for _ in range(3):` |
| `While n is less than 100:` | `while n < 100:` |
| `Until n is 6:` | `while n != 6:` |

`from … to` includes both ends; `below` stops one short, like Python's `range`. `Repeat forever:`
runs until a `Stop.` (or an answer) ends it.

**Try it.** FizzBuzz: for every number from 1 up to the number in the input, whisper `Fizz` if it
can be divided by 3, `Buzz` if by 5, `FizzBuzz` if by both, and the number itself otherwise. Part
one answers how many times you said `FizzBuzz`.

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let limit be the first of values.
    Let both be 0.
    For every n from 1 to limit:
        If n modulo 15 is 0:
            The elves whisper "FizzBuzz".
            Increase both.
        Otherwise if n modulo 3 is 0:
            The elves whisper "Fizz".
        Otherwise if n modulo 5 is 0:
            The elves whisper "Buzz".
        Otherwise:
            The elves whisper n.
    Santa receives a star for both.
```

```input
16
```

```output
1
2
Fizz
4
Buzz
Fizz
7
8
Fizz
Buzz
11
Fizz
13
14
FizzBuzz
16
part1: 1
part2: None
```

Check 15 first: a number that can be divided by 15 can also be divided by 3, and the first branch
that fits wins.

</details>

## Lesson 5: Shared setup and two parts

**Goal:** prepare things once, for both parts.

Everything between the unwrap line and `Part one:` is **shared setup**. Both parts can use the names
it makes. That's the place for work both parts need, such as reading the input into a handy shape.

```gingerbread
The elves unwrapped the gifts as numbers called values.
Note: find the biggest number once, for both parts.
Let biggest be the first of values.
For each n in values:
    If n is more than biggest:
        biggest is now n.

Part one:
    Santa receives a star for biggest.

Part two:
    Note: how many numbers are at least half as big as the biggest?
    Let half be biggest divided by 2.
    Let near be 0.
    For each n in values:
        If n is at least half:
            Increase near.
    Santa receives a star for near.
```

```input
12 40 7 25 19 33
```

```output
part1: 40
part2: 3
```

`gb` puts the shared setup into a function `parse`, and each part starts by calling it:

```python
def parse(lines):
    # [L1] The elves unwrapped the gifts as numbers called values.
    values = [int(x) for x in re.findall(r"-?\d+", "".join(lines))]
```

```python
def part2(lines):
    values, biggest = parse(lines)
```

So the shared setup runs again for each part. A part may change a shared name, and the other part
never sees that change.

**A common mistake.** Each part has its own names, like two separate Python functions. Part two
cannot see a name that part one made:

```gingerbread-error
The elves unwrapped the gifts as numbers called values.

Part one:
    Let smallest be the first of values.
    Santa receives a star for smallest.

Part two:
    Santa receives a star for smallest plus 1.
```

```text
day01.gb line 8: I don't know smallest yet; create it first, e.g. 'Let smallest be …'
```

If both parts need it, move `Let smallest be …` into the shared setup.

**Try it.** In shared setup, count the even and the odd numbers of the input. Part one answers the
number of evens, part two the number of odds.

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as numbers called values.
Let evens be 0.
Let odds be 0.
For each n in values:
    If n modulo 2 is 0:
        Increase evens.
    Otherwise:
        Increase odds.

Part one:
    Santa receives a star for evens.

Part two:
    Santa receives a star for odds.
```

```input
3 8 10 5 6 1 4
```

```output
part1: 4
part2: 3
```

Make the names with `Let` before the loop: a name that the setup makes only inside a loop or an `If`
might not exist after it, so the parts can't use it.

</details>

## Lesson 6: Lists

**Goal:** take lists apart, add them up, sort them, and build new ones.

`values` is a list. Gingerbread has short forms for what you usually want from one. Most of them
read `the … of LIST`:

```gingerbread
The elves unwrapped the gifts as numbers called scores.

Part one:
    The elves whisper scores at 0, scores at 2, the first of scores, the last of scores.
    The elves whisper the rest of scores, the first 2 of scores, the size of scores.
    The elves whisper the sum of scores, the least of scores, the greatest of scores.
    The elves whisper scores sorted, scores sorted descending, scores reversed.
    Santa receives a star for the sum of n times 2 for each n in scores where n is more than 4.

Part two:
    A list called small.
    Put 0 into small.
    For each n in scores:
        If n is less than 5:
            Put n into small.
    The elves whisper small, the list of n plus 1 for each n in small.
    The elves whisper any n in scores where n is 9, every n in scores where n is more than 0.
    Santa receives a star for the count of n in scores where n is at least 5.
```

```input
7 3 9 1 5
```

```output
7 9 7 5
[3, 9, 1, 5] [7, 3] 5
25 1 9
[1, 3, 5, 7, 9] [9, 7, 5, 3, 1] [5, 1, 9, 3, 7]
part1: 42
[0, 3, 1] [1, 4, 2]
True True
part2: 3
```

* `scores at 0` is the first item: positions count from 0.
* `the rest of scores` is everything but the first, and `the first 2 of scores` the first two.
* `A list called small.` makes an empty list, and `Put n into small.` adds to its end.
* `the sum of n times 2 for each n in scores where n is more than 4` works through the list in one
  go: it doubles 7, 9 and 5 and adds them up. The `where` part is optional. The same shape works
  with `the product of`, `the least of`, `the greatest of`, `the list of` and `the set of`.
* `the count of n in scores where …`, `any n in scores where …` and `every n in scores where …`
  count or check the items that fit.
* Write a list yourself with brackets: `[1, 2, 3]`.

| Gingerbread | Python |
| -- | -- |
| `scores at 0` | `scores[0]` |
| `the last of scores` | `scores[-1]` |
| `the rest of scores` | `scores[1:]` |
| `the first 2 of scores` | `scores[:2]` |
| `the size of scores` | `len(scores)` |
| `scores sorted descending` | `sorted(scores, reverse=True)` |
| `the sum of n times 2 for each n in scores where n is more than 4` | `sum(n * 2 for n in scores if n > 4)` |
| `A list called small.` | `small = []` |
| `Put n into small.` | `small.append(n)` |
| `the count of n in scores where n is at least 5` | `sum(1 for n in scores if n >= 5)` |

**Parentheses.** `the … of` takes the value right after it, together with any words written after
that value, like `sorted`, `reversed` or `at 0`. Arithmetic comes afterwards. So `the first of
scores sorted` sorts the list and then takes the first item, but `the size of scores plus 1` is the
size, plus 1. When in doubt, add parentheses: they always work.

```gingerbread
The elves unwrapped the gifts as numbers called scores.

Part one:
    The elves whisper the first of scores sorted, the size of scores plus 1.
    Santa receives a star for (the last of scores) times 2.
```

```input
7 3 9
```

```output
3 4
part1: 18
part2: None
```

**The little word "the".** Some value forms start with an ordinary word that could also be a name,
like `the values of`, `the height of` or `the digits of`. For those, `the` is required. Forms whose
first word is reserved, like `size`, `first` or `last`, work with or without it, but writing `the`
everywhere is a good habit.

**Try it.** Part one answers the sum of the three largest numbers. Part two answers how many numbers
are bigger than the average (the sum divided by the size).

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as numbers called values.

Part one:
    Let largest be the first 3 of (values sorted descending).
    Santa receives a star for the sum of largest.

Part two:
    Let average be the sum of values divided by the size of values.
    Santa receives a star for the count of n in values where n is more than average.
```

```input
4 11 6 2 9 10
```

```output
part1: 30
part2: 3
```

The three largest are 11, 10 and 9. The average is 42 divided by 6, which is 7, and 11, 9 and 10
are bigger.

</details>

## Lesson 7: Reading input

**Goal:** read any puzzle input into a useful shape.

The unwrap sentence decides what your input becomes. There are six formats:

| Unwrap | You get |
| -- | -- |
| `as text called puzzle` | the whole input as one string |
| `as lines called rows` | a list of lines |
| `as numbers called values` | every whole number in the input, in one list |
| `as number lines called reports` | one list of numbers per line |
| `as blocks called sections` | the groups of lines between blank lines; each block is a list of lines |
| `as a floorplan called grid` | a grid of characters (see [lesson 11](#lesson-11-floorplans)) |

Some inputs have several blocks: say each elf lists the snacks in their pack, one calorie count per
line, and a blank line separates one elf from the next. `as blocks` gives you one list of lines per
elf, and `read as numbers` turns one block into numbers:

```gingerbread
The elves unwrapped the gifts as blocks called packs.
A list called loads.
For each pack in packs:
    Put the sum of (pack read as numbers) into loads.

Part one:
    The elves whisper loads.
    Santa receives a star for the greatest of loads.

Part two:
    Santa receives a star for the sum of the first 3 of (loads sorted descending).
```

```input
1000
2000
3000

4000

5000
6000

7000
8000
9000

10000
```

```output
[6000, 4000, 11000, 24000, 10000]
part1: 24000
part2: 45000
```

`read as` takes any of the formats above, so `sections at 0 read as number lines` reads the first
block as number lines.

**Numbers inside text.** Often the numbers stand among other text. Three forms find them:

```gingerbread
For each row in rows:
    The elves whisper the number in row, the numbers in row, the whole numbers in row.
Let code be the number of "042".
The elves whisper code.
```

```input
Card 7: 2-5
x=-3, y=4
```

```output
7 [7, 2, -5] [7, 2, 5]
-3 [-3, 4] [3, 4]
42
part1: None
part2: None
```

* `the number in row` is the first number anywhere in the text.
* `the numbers in row` is every number, and a `-` right before digits is a minus sign.
* `the whole numbers in row` reads only digits. Use it for ranges like `2-5`: `the numbers in`
  would read the `5` as `-5`, as above.
* `the number of "042"` reads a text that is just one number.

**Try it.** Each line holds two ranges of section numbers, like `2-4,6-8`: one elf cleans sections
2 to 4, another 6 to 8. Part one counts the lines where one range holds the other completely. Part
two counts the lines where the ranges share at least one section. (This is 2022 day 4.)
`Unpack LIST into a, b, c and d.` gives the four numbers names.

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 4, 2022.
The elves unwrapped the gifts as lines called assignments.

Part one:
    Let covered be 0.
    For each row in assignments:
        Unpack the whole numbers in row into a, b, c and d.
        If a is at most c and d is at most b or c is at most a and b is at most d:
            Increase covered.
    Santa receives a star for covered.

Part two:
    Let shared be 0.
    For each row in assignments:
        Unpack the whole numbers in row into a, b, c and d.
        If a is at most d and c is at most b:
            Increase shared.
    Santa receives a star for shared.
```

```input
2-4,6-8
2-3,4-5
5-7,7-9
2-8,3-7
6-6,4-6
2-6,4-8
```

```output
part1: 2
part2: 4
```

Two ranges share a section when each one starts before the other one ends.

</details>

## Lesson 8: Collections

**Goal:** pick the right container: a stocking, a ledger or a tally.

Lists keep things in order. Three more containers answer other questions quickly:

* A **stocking** is a set: it holds each thing at most once, and answers "is this in here?" fast.
* A **ledger** is a dictionary: it looks up a value by a key, like a name or a place.
* A **tally** counts things: how often did each one come up?

Each line of this input is a wish from the children's letters. Some wishes come up more than once:

```gingerbread
The elves unwrapped the gifts as lines called wishes.
A stocking called different.
A tally called votes.
A ledger called first-letter.
For each wish at i in wishes:
    Put wish into different.
    Count wish in votes.
    If wish is not in first-letter:
        first-letter at wish is now i plus 1.

Part one:
    The elves whisper "sled" is in different, "pony" is in different.
    Santa receives a star for the size of different.

Part two:
    For each wish and n in votes:
        The elves whisper wish, n, "times, first in letter", first-letter at wish.
    The elves whisper the 1 most common in votes.
    Santa receives a star for votes at "kite".
```

```input
sled
kite
doll
kite
sled
kite
```

```output
True False
part1: 3
sled 2 times, first in letter 1
kite 3 times, first in letter 2
doll 1 times, first in letter 3
[('kite', 3)]
part2: 3
```

* `Put` adds to a stocking, and `Count` adds one to a tally.
* `first-letter at wish is now …` writes into a ledger, `first-letter at wish` reads from it.
* `For each wish and n in votes:` goes over the keys and their counts.
* A tally answers 0 for a thing it never counted. A ledger made with `with default 0` does the same:
  `A ledger called amounts with default 0.`

| Gingerbread | Python |
| -- | -- |
| `A stocking called different.` | `different = set()` |
| `A tally called votes.` | `votes = Counter()` |
| `A ledger called first-letter.` | `first_letter = {}` |
| `Put wish into different.` | `different.add(wish)` |
| `Count wish in votes.` | `votes[wish] += 1` |
| `first-letter at wish is now i plus 1.` | `first_letter[wish] = i + 1` |
| `the 1 most common in votes` | `votes.most_common(1)` |
| `For each wish and n in votes:` | `for wish, n in votes.items():` |

You can also turn a list into one of these: `values as a stocking`, `values as a tally`.

**Three containers with two ends.** A **sack** is a stack: `Take` gets the last thing you put in. A
**chimney** is a queue: `Take` gets the first. A **workshop** hands out the thing with the lowest
priority number first:

```gingerbread
A sack called pile holds 1, 2, 3.
Take top-gift from pile.
A chimney called line holds "Ada", "Bo", "Cy".
Take next-child from line.
A workshop called jobs.
Put "wrap" into jobs with priority 2.
Put "bake" into jobs with priority 1.
Take job from jobs.
The elves whisper top-gift, next-child, job.
```

```input
x
```

```output
3 Ada bake
part1: None
part2: None
```

A chimney is the queue a search through a maze uses, and a workshop the queue for the cheapest
route. You won't need to build those by hand, though: [lesson 12](#lesson-12-searching) has a
sentence for that.

**Try it.** A device starts at 0 and adds each number of the input in turn, going back to the start
of the list when it reaches the end. Part one answers where it is after one pass. Part two answers
the first value it reaches twice. (This is 2018 day 1. Hint: a stocking remembers the values you
saw, and `Repeat forever:` keeps going round.)

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 1, 2018.
The elves unwrapped the gifts as numbers called changes.

Part one:
    Santa receives a star for the sum of changes.

Part two:
    Let frequency be 0.
    A stocking called seen holds 0.
    Repeat forever:
        For each change in changes:
            Increase frequency by change.
            If frequency is in seen:
                Santa receives a star for frequency.
            Put frequency into seen.
```

```input
+3, +3, +4, -2, -4
```

```output
part1: 4
part2: 10
```

The answer ends the part, so it leaves both loops at once.

</details>

## Lesson 9: Strings and patterns

**Goal:** take lines of text apart.

Strings have their own forms:

```gingerbread
Let line be "jingle bells, jingle all the way".
The elves whisper the words of line.
The elves whisper line split by ", ".
The elves whisper the characters of "elf", ["a", "b"] joined by "-".
The elves whisper line with "jingle" replaced by "ring", "  pad  " trimmed.
The elves whisper line starts with "jingle", line contains "all", the position of "b" in line.
The elves whisper the size of line, the text of 42 plus "!".
```

```input
x
```

```output
['jingle', 'bells,', 'jingle', 'all', 'the', 'way']
['jingle bells', 'jingle all the way']
['e', 'l', 'f'] a-b
ring bells, ring all the way pad
True True 7
32 42!
part1: None
part2: None
```

`the words of` splits on spaces, `split by` on any text you give it, and `joined by` glues a list
back together. `plus` on two texts glues them too.

**Patterns.** Many puzzle lines follow a fixed shape, like `Pepper wants 3 sleds`. A **pattern** is
a string with `{name}` placeholders. `If row matches "PATTERN":` checks that the whole line fits,
and gives each placeholder's piece its name inside the block. A piece that is a whole number becomes
a number:

```gingerbread
The elves unwrapped the gifts as lines called letters.

Part one:
    Let wanted be 0.
    For each row in letters:
        If row matches "{who} wants {amount} {thing}":
            The elves whisper who, "gets", amount, thing.
            Increase wanted by amount.
        Otherwise if row starts with "#":
            The elves whisper "a note, skipped".
    Santa receives a star for wanted.

Part two:
    Read the first of letters as "{who} wants {amount} {thing}".
    Santa receives a star for who.
```

```input
Pepper wants 3 sleds
# Sugarplum is still thinking
Bushy wants 12 books
Shinny wants 1 kite
```

```output
Pepper gets 3 sleds
a note, skipped
Bushy gets 12 books
Shinny gets 1 kite
part1: 16
part2: Pepper
```

* Everything in a pattern outside the braces must appear exactly as written. Dots and brackets are
  plain characters, not regex.
* `{_}` matches a piece without keeping it.
* `Read TEXT as "PATTERN".` is for a line that must fit. It has no block: the names stay for the rest
  of the part. If the line doesn't fit, the program stops with an error that names the line.

The pattern becomes a regular expression, and the helper `cap` turns whole numbers into numbers:

```python
        match = re.fullmatch(r"(.*?) wants (.*?) (.*?)", row)
        if match:
            who, amount, thing = map(cap, match.groups())
```

**Scanning.** To find a pattern anywhere in a text, use `every match of`. It gives a list with one
entry per match:

```gingerbread
Let memory be "mul(2,4)xx;mul(3,7]mul(5,5)".
Let pairs be every match of "mul({a},{b})" in memory.
The elves whisper pairs.
The elves whisper the sum of a times b for each a and b in pairs.
```

```input
x
```

```output
[(2, 4), (5, 5)]
33
part1: None
part2: None
```

`mul(3,7]` has the wrong closing bracket, so it doesn't count. `For each match of "mul({a},{b})" in
memory:` loops over the matches, with `a` and `b` set for each one.

**A common mistake.** The names from a pattern only exist inside the `If` block that matched:

```gingerbread-error
The elves unwrapped the gifts as lines called rows.

Part one:
    For each row in rows:
        If row matches "{low}-{high}":
            The elves whisper low.
        The elves whisper high.
```

```text
day01.gb line 7: I don't know high yet; create it first, e.g. 'Let high be …'
```

Placeholders follow the rules for names, so `{count}` or `{first}` is an error too. Use `{amount}`
or `{start}`.

**Last year's day 1.** Now you can solve the puzzle from [lesson 1](#lesson-1-your-first-tale)
(2025 day 1). A safe's dial shows 0 to 99 and starts at 50. Each line turns it left (`L`) or right
(`R`) by some clicks, and the dial wraps around. Part one counts the rotations that end at 0. Part two
counts every single click that lands on 0, also in the middle of a rotation. `the number in TEXT`
picks the number out of a line like `L68`:

```gingerbread
This is the tale of day 1, 2025.
Note: the safe's dial starts at 50; each rotation is "L" or "R" and a number of clicks.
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
    Note: count every click that lands on 0, not just the end of a rotation.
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

On the puzzle's example input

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

**Try it.** Each line of a password file says how often a letter must appear in the password, like
`1-3 a: abcde`: `a` must appear 1 to 3 times. Part one counts the passwords that follow their rule.
In part two, the two numbers are positions instead, counted from 1, and exactly one of the two
positions must hold the letter. (This is 2020 day 2. `how many X in TEXT` counts how often `X`
appears.)

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 2, 2020.
The elves unwrapped the gifts as lines called database.

Part one:
    Let valid be 0.
    For each row in database:
        Read row as "{low}-{high} {letter}: {password}".
        If how many letter in password is between low and high:
            Increase valid.
    Santa receives a star for valid.

Part two:
    Let valid be 0.
    For each row in database:
        Read row as "{low}-{high} {letter}: {password}".
        Let at-low be password at (low minus 1) is letter.
        Let at-high be password at (high minus 1) is letter.
        If at-low is not at-high:
            Increase valid.
    Santa receives a star for valid.
```

```input
1-3 a: abcde
1-3 b: cdefg
2-9 c: ccccccccc
```

```output
part1: 2
part2: 1
```

"Exactly one of two" means the two checks differ: one is yes and the other is no.

</details>

**Try it, too.** A simple one: part one answers the number of words in the input text, part two the
longest word. (Unwrap `as text`, and use `the greatest of … by …`, which picks the item with the
greatest value of the expression after `by`. In it, `it` stands for each item.)

<details><summary>Solution</summary>

```gingerbread
The elves unwrapped the gifts as text called story.
Let words be the words of story.

Part one:
    Santa receives a star for the size of words.

Part two:
    Santa receives a star for the greatest of words by the size of it.
```

```input
the reindeer pranced
over the snowy rooftops
```

```output
part1: 7
part2: reindeer
```

When two words are equally long, `the greatest of … by` picks the first one: `reindeer` comes
before `rooftops`.

</details>

## Lesson 10: Recipes

**Goal:** give a calculation a name, and use it again.

A **recipe** is a function. You write it at the top level, outside the parts, and both parts can
call it:

```gingerbread
The elves unwrapped the gifts as numbers called values.

To digit sum of n:
    Let found be 0.
    For each d in the digits of n:
        Increase found by d.
    Report found.

To ways up from step, remembering:
    Note: climb one or two stairs at a time.
    If step is less than 2:
        Report 1.
    Report (ways up from step minus 1) plus ways up from step minus 2.

Part one:
    Santa receives a star for the sum of digit sum of n for each n in values.

Part two:
    For each n in values:
        The elves whisper n, "stairs:", ways up from n, "ways".
    Santa receives a star for ways up from 90.
```

```input
4 123 10
```

```output
part1: 11
4 stairs: 5 ways
123 stairs: 36726740705505779255899443 ways
10 stairs: 89 ways
part2: 4660046610375530309
```

* The header is `To NAME PREPOSITION PARAMETERS:`, and the preposition is `of`, `from`, `with`,
  `for` or `on`. Several parameters are joined like a list: `To fuel for mass and rate:`.
* A call repeats the name and the preposition: `digit sum of n`, `ways up from 10`.
* `Report X.` hands back the answer.
* A recipe may call itself. `ways up from step` counts the ways as the ways from one stair lower
  plus the ways from two stairs lower.
* `, remembering` makes the recipe remember every answer. Without it, `ways up from 90` would call
  itself billions of times. With it, each stair is worked out once.

In Python, the recipe becomes a nested function, and `remembering` a cache:

```python
    @functools.cache
    def ways_up(step):
```

**Parentheses in calls.** The last value of a call takes as much arithmetic as it can. So
`ways up from step minus 1 plus ways up from step minus 2` would pass `step minus 1 plus …` as one
value. Put a call in parentheses when more arithmetic follows it, as in
`(ways up from step minus 1) plus …`.

**What a recipe can see.** A recipe sees its parameters, the names it makes, and the shared setup. It
doesn't see the names of a part: pass them in instead.

**A common mistake.** A recipe name can't use reserved words:

```gingerbread-error
The elves unwrapped the gifts as numbers called values.

To total of xs:
    Report the sum of xs.

Part one:
    Santa receives a star for total of values.
```

```text
day01.gb line 3: the recipe name 'total' uses 'total', which is a reserved word; a recipe name needs other words. Did you mean: "To my-total of xs:"?
```

Nor can it look like a value form, such as `height of` (there is already `the height of`). The error
suggests a name that works.

**Try it.** A rocket module needs fuel: its mass divided by 3, minus 2. Part one answers the fuel
for all modules together. In part two, the fuel needs fuel too, by the same rule, and that fuel
needs fuel, until the rule gives 0 or less. (This is 2019 day 1. A recipe that calls itself fits
part two well.)

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 1, 2019.
The elves unwrapped the gifts as numbers called masses.

To fuel for mass:
    Report mass divided by 3 minus 2.

To all fuel for mass:
    Let needed be fuel for mass.
    If needed is at most 0:
        Report 0.
    Report needed plus all fuel for needed.

Part one:
    Santa receives a star for the sum of fuel for m for each m in masses.

Part two:
    Santa receives a star for the sum of all fuel for m for each m in masses.
```

```input
12
14
1969
100756
```

```output
part1: 34241
part2: 51316
```

`needed plus all fuel for needed` puts the call last, so it needs no parentheses.

</details>

## Lesson 11: Floorplans

**Goal:** walk around a grid.

Many puzzles are maps. `as a floorplan` reads the input as a grid of characters. A **place** is a
pair `(row, col)`: row 0 is the top, column 0 is on the left. A **direction** is one of `north`,
`east`, `south`, `west`, or a diagonal like `north-east`.

```gingerbread
The elves unwrapped the gifts as a floorplan called yard.
Let start be the place where yard shows "S".

Part one:
    The elves whisper start, the height of yard, the width of yard.
    Note: walk east until a tree or the fence stops you.
    Let spot be start.
    Let steps be 0.
    Repeat forever:
        Let ahead be spot moved east.
        If ahead is not inside yard or yard shows "T" at ahead:
            Stop.
        spot is now ahead.
        Increase steps.
    Santa receives a star for steps.

Part two:
    The elves whisper east turned left, east turned right, the neighbors of start in yard.
    Note: count the open places next to a tree.
    A stocking called shady.
    For each tree in the places in yard showing "T":
        For each spot in the neighbors of tree in yard:
            If yard shows "." at spot:
                Put spot into shady.
    Santa receives a star for the size of shady.
```

```input
......
.S..T.
....T.
T.....
```

```output
(1, 1) 4 6
part1: 2
(-1, 0) (1, 0) [(0, 1), (1, 2), (2, 1), (1, 0)]
part2: 8
```

* `the place where yard shows "S"` finds the first `S`, and `the places in yard showing "T"` lists
  every `T`.
* `spot moved east` is the place one step east. `moved east by 3` takes three steps.
* A move can leave the grid, so check `is inside` (or `is not inside`) before you read the place.
* `yard shows "T" at ahead` checks what is at a place; `yard at ahead` reads it.
* `the neighbors of spot in yard` are the up to four places next to it, inside the grid. `the eight
  neighbors of` adds the diagonals.
* `east turned left` is `north`, `east turned right` is `south`. A direction is a step too:
  `north` is `(-1, 0)`.

| Gingerbread | Python |
| -- | -- |
| `the place where yard shows "S"` | `find(yard, "S")` |
| `spot moved east` | `move(spot, EAST)` |
| `yard shows "T" at ahead` | `yard[ahead[0]][ahead[1]] == "T"` |
| `the neighbors of tree in yard` | `neighbors4(yard, tree)` |
| `the places in yard showing "T"` | `places(yard, "T")` |
| `east turned left` | `turn_left(EAST)` |

`find`, `move` and the others are small helpers that `gb` copies into `dayNN.py` when you use them.

You can also change the grid: `yard at spot is now "#".` And `Show yard.` prints it, row by row.

**Try it.** A toboggan starts at the top-left of a hill and goes 3 right and 1 down at each step,
until it passes the bottom. The hill repeats to the right forever, so take the column modulo the
width. Part one counts the trees (`#`) it hits. Part two multiplies the trees for the slopes right
1 down 1, right 3 down 1, right 5 down 1, right 7 down 1 and right 1 down 2. (This is 2020 day 3.
A recipe with two parameters serves both parts; a place is a pair, so build the next one with
`(row, col)`.)

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 3, 2020.
The elves unwrapped the gifts as a floorplan called hill.

To trees for across and fall:
    Let spot be (0, 0).
    Let hits be 0.
    While spot at 0 is less than the height of hill:
        If hill shows "#" at spot:
            Increase hits.
        spot is now (spot at 0 plus fall, (spot at 1 plus across) modulo the width of hill).
    Report hits.

Part one:
    Santa receives a star for trees for 3 and 1.

Part two:
    Let slopes be [(1, 1), (3, 1), (5, 1), (7, 1), (1, 2)].
    Santa receives a star for the product of trees for r and d for each r and d in slopes.
```

```input
..##.......
#...#...#..
.#....#..#.
..#.#...#.#
.#...##..#.
..#.##.....
.#.#.#....#
.#........#
#.##...#...
#...##....#
.#..#...#.#
```

```output
part1: 7
part2: 336
```

The values of a call stop at `for each`, so `trees for r and d for each r and d in slopes` calls the
recipe once per slope.

</details>

## Lesson 12: Searching

**Goal:** find the shortest way, or everything you can reach.

Mazes are everywhere in Advent of Code. For a maze on a floorplan, one sentence finds the length of
the shortest way, stepping up, down, left and right. For more, the `Search` block lets you say what
a state is and where you can go from it.

```gingerbread
The elves unwrapped the gifts as a floorplan called maze.
Let start be the place where maze shows "S".
Let goal be the place where maze shows "E".

Part one:
    The shortest way through maze from start to goal, avoiding "#", is called steps.
    Santa receives a star for steps.

Part two:
    Note: how many places are at most 4 steps from the start?
    Search maze for every reachable state, called reached:
        Starting from start.
        Avoiding "#".
    Santa receives a star for the count of p in reached where reached at p is at most 4.
```

```input
#######
#S..#E#
#.#.#.#
#.#...#
#######
```

```output
part1: 8
part2: 7
```

* The short form gives the number of steps, or `nothing` if the goal can't be reached.
* `every reachable state` visits every place it can reach. Its result is a ledger from each place to
  the number of steps it took to get there.
* `Avoiding "#"` skips the walls.

Both become plain Python: a queue and a loop that you can read in `dayNN.py`.

**States of your own.** A state doesn't have to be a place. Here a lift starts on floor 0, and each
press of a button goes up 3 floors or down 2. How many presses does it take to reach a floor, if the
lift can't go below 0 or above floor 20?

```gingerbread
The elves unwrapped the gifts as numbers called floors.

Part one:
    Let target be the first of floors.
    Search floors for the shortest way, called presses:
        Starting from 0.
        The next states are:
            Go to state plus 3.
            Go to state minus 2.
        Only where state is between 0 and 20.
        Stop when state is target.
    Santa receives a star for presses.
```

```input
7
```

```output
part1: 4
part2: None
```

* `Starting from` gives the start state. Without an `A state is …` line, the state is one value
  called `state`.
* `The next states are:` holds ordinary sentences, and each `Go to …` is one next state.
* `Only where …` drops the next states that don't fit.
* `Stop when …` is the goal.

Floor 7 takes 4 presses: up to 3, 6 and 9, then down to 7. The next states become a small
function:

```python
    def presses_next_states(state):
        # [L8] Go to state plus 3.
        yield state + 3
        # [L9] Go to state minus 2.
        yield state - 2
```

`A state is a place and a heading.` gives a state several parts, and `the cheapest way` adds up a
cost for each step. The manual's [Searching](MANUAL.md#searching) chapter has them all.

**Try it.** A hill is a grid of letters: `a` is the lowest and `z` the highest. You start at `S`
(height `a`) and want to reach `E` (height `z`). Each step goes up, down, left or right, and may
climb at most one letter higher (going down any amount is fine). Part one answers the fewest steps
from `S` to `E`. Part two answers the fewest steps from any square of height `a` to `E`. (This is
2022 day 12. Hint for part two: search backwards, from `E`, until you reach height `a`.)

<details><summary>Solution</summary>

```gingerbread
This is the tale of day 12, 2022.
The elves unwrapped the gifts as a floorplan called hill.
Let start be the place where hill shows "S".
Let goal be the place where hill shows "E".

To level of spot:
    Let mark be hill at spot.
    If mark is "S":
        mark is now "a".
    Otherwise if mark is "E":
        mark is now "z".
    Report the position of mark in "abcdefghijklmnopqrstuvwxyz".

Part one:
    Search hill for the shortest way, called climb:
        A state is a place.
        Starting from start.
        The next states are:
            For each spot in the neighbors of place in hill:
                If level of spot is at most (level of place) plus 1:
                    Go to spot.
        Stop when place is goal.
    Santa receives a star for climb.

Part two:
    Search hill for the shortest way, called descent:
        A state is a place.
        Starting from goal.
        The next states are:
            For each spot in the neighbors of place in hill:
                If level of place is at most (level of spot) plus 1:
                    Go to spot.
        Stop when level of place is 0.
    Santa receives a star for descent.
```

```input
Sabqponm
abcryxxl
accszExk
acctuvwj
abdefghi
```

```output
part1: 31
part2: 29
```

The rule depends on where you come from, so it goes into the next states, not into `Only where`
(which only sees the next state). And mind the parentheses from lesson 10: without them,
`level of place plus 1` would be the level of the place `place plus 1`.

</details>

## Lesson 13: Capstone: 2023 day 3, Gear Ratios

**Goal:** solve a whole puzzle, step by step, with what you've learned.

The puzzle in short: the input is an engine schematic, a grid of digits, dots and symbols. A run of
digits next to each other in a row is a number. Part one adds up every number that touches a symbol
(anything but a digit or a dot), also diagonally. In part two, a `*` that touches exactly two
numbers is a gear; multiply its two numbers and add up those products for all gears.

The official example:

```text
467..114..
...*......
..35..633.
......#...
617*......
.....+.58.
..592.....
......755.
...$.*....
.664.598..
```

Its answers are 4361 and 467835.

**Step 1: find the numbers.** The tricky part is the numbers: each one covers several places. Read
the grid as a floorplan, walk each row from left to right, collect digits, and when the digits end,
store the number together with the places it covers. One extra column past the right edge, read as
a dot, ends a number that touches the edge:

```gingerbread
This is the tale of day 3, 2023.
The elves unwrapped the gifts as a floorplan called schematic.
Note: each entry of numbers is (the number, the places its digits cover).
A list called numbers.
For every row below the height of schematic:
    Let digits be "".
    A list called cells.
    For every col from 0 to the width of schematic:
        Let mark be ".".
        If col is less than the width of schematic:
            mark is now schematic at (row, col).
        If mark is in "0123456789":
            digits is now digits plus mark.
            Put (row, col) into cells.
        Otherwise if digits is not "":
            Put (the number of digits, cells) into numbers.
            digits is now "".
            cells is now [].

Part one:
    For each number and places in the first 3 of numbers:
        The elves whisper number, places.
    Santa receives a star for the size of numbers.
```

```input
467..114..
...*......
..35..633.
......#...
617*......
.....+.58.
..592.....
......755.
...$.*....
.664.598..
```

```output
467 [(0, 0), (0, 1), (0, 2)]
114 [(0, 5), (0, 6), (0, 7)]
35 [(2, 2), (2, 3)]
part1: 10
part2: None
```

Ten numbers, and the first three cover the right places. Always check your setup like this, with
`whisper`, before you build on it.

**Step 2: part one.** A recipe `border of cells` collects the places around a number: the eight
neighbors of each of its places, without the number's own places. A second recipe says whether a
place holds a symbol. Then part one adds up the numbers with a symbol on their border:

```gingerbread
This is the tale of day 3, 2023.
The elves unwrapped the gifts as a floorplan called schematic.
A list called numbers.
For every row below the height of schematic:
    Let digits be "".
    A list called cells.
    For every col from 0 to the width of schematic:
        Let mark be ".".
        If col is less than the width of schematic:
            mark is now schematic at (row, col).
        If mark is in "0123456789":
            digits is now digits plus mark.
            Put (row, col) into cells.
        Otherwise if digits is not "":
            Put (the number of digits, cells) into numbers.
            digits is now "".
            cells is now [].

To border of cells:
    A stocking called nearby.
    For each cell in cells:
        For each spot in the eight neighbors of cell in schematic:
            Put spot into nearby.
    Report nearby without (cells as a stocking).

To symbol on spot:
    Let shown be schematic at spot.
    Report shown is not "." and shown is not in "0123456789".

Part one:
    Let parts be 0.
    For each number and cells in numbers:
        If any spot in border of cells where symbol on spot:
            Increase parts by number.
    Santa receives a star for parts.
```

```input
467..114..
...*......
..35..633.
......#...
617*......
.....+.58.
..592.....
......755.
...$.*....
.664.598..
```

```output
part1: 4361
part2: None
```

Only 114 and 58 touch no symbol: 4533 for all ten numbers, minus 114 and 58, is 4361.

**Step 3: part two.** Turn it around: for each number, put it into a ledger under every `*` on its
border. A ledger `with default []` starts each `*` with an empty list. Then the gears are the `*`
places with exactly two numbers. Here is the whole solution:

```gingerbread
This is the tale of day 3, 2023.
The elves unwrapped the gifts as a floorplan called schematic.
Note: each entry of numbers is (the number, the places its digits cover).
A list called numbers.
For every row below the height of schematic:
    Let digits be "".
    A list called cells.
    For every col from 0 to the width of schematic:
        Let mark be ".".
        If col is less than the width of schematic:
            mark is now schematic at (row, col).
        If mark is in "0123456789":
            digits is now digits plus mark.
            Put (row, col) into cells.
        Otherwise if digits is not "":
            Put (the number of digits, cells) into numbers.
            digits is now "".
            cells is now [].

To border of cells:
    A stocking called nearby.
    For each cell in cells:
        For each spot in the eight neighbors of cell in schematic:
            Put spot into nearby.
    Report nearby without (cells as a stocking).

To symbol on spot:
    Let shown be schematic at spot.
    Report shown is not "." and shown is not in "0123456789".

Part one:
    Let parts be 0.
    For each number and cells in numbers:
        If any spot in border of cells where symbol on spot:
            Increase parts by number.
    Santa receives a star for parts.

Part two:
    A ledger called stars with default [].
    For each number and cells in numbers:
        For each spot in border of cells:
            If schematic shows "*" at spot:
                stars at spot is now (stars at spot) plus [number].
    Let ratios be 0.
    For each spot and touching in stars:
        If the size of touching is 2:
            Increase ratios by the product of touching.
    Santa receives a star for ratios.
```

```input
467..114..
...*......
..35..633.
......#...
617*......
.....+.58.
..592.....
......755.
...$.*....
.664.598..
```

```output
part1: 4361
part2: 467835
```

Both answers match the puzzle. Run it on your real input with `gb run 2023 3`, and you have
two stars.

What you used: a floorplan and its neighbors (lesson 11), loops and conditions (lessons 3 and 4),
shared setup (lesson 5), lists, a stocking and a ledger (lessons 6 and 8), and recipes (lesson 10).

## Where next

You know enough Gingerbread now to solve most puzzles. When you need more, the
[manual](MANUAL.md) is the place to look:

* The [cheat sheet](MANUAL.md#cheat-sheet) lists every sentence form with the Python it becomes.
* The [phrasebook](MANUAL.md#phrasebook-python--gingerbread) goes the other way: if you know what
  you'd write in Python, it tells you how to say it.
* The [examples](MANUAL.md#examples) are complete, tested solutions, from small classics to more
  than 25 past Advent of Code puzzles.

Some features this tutorial skipped, for harder puzzles:

* [Combinatoric loops](MANUAL.md#loops): every pair, group, order or choice from a list, and windows.
* [Loops over states](MANUAL.md#loops-over-states): `Repeat until grid stops changing:`, and
  `Repeat 1000000000 times, skipping cycles in grid:`, which jumps over repeats.
* [Garlands](MANUAL.md#garlands-rotating-lists), lists you can rotate, and
  [spans](MANUAL.md#spans-inclusive-ranges), ranges like `3-7` that you can overlap and merge.
* [Families](MANUAL.md#families-union-find), for "which things are connected?", and
  [maps of roads](MANUAL.md#maps-of-roads-graphs), graphs with an order by dependencies.
* [The cheapest way](MANUAL.md#the-cheapest-way) with costs and A\*,
  [every way](MANUAL.md#every-way) to count paths, and
  [remembering the path](MANUAL.md#remembering-the-path).
* [Binary search](MANUAL.md#binary-search) and [polygons](MANUAL.md#polygons) in one sentence each.

**When something goes wrong.** `gb` reports the first problem with its line, like
`day01.gb line 4: …`, often with a suggestion. [Errors and how to fix
them](MANUAL.md#errors-and-how-to-fix-them) lists the common ones. If your solution crashes while it
runs, `gb run` shows the sentence that caused it, followed by the Python error:

```text
day07.gb line 12: Santa receives a star for n divided by nobody.
ZeroDivisionError: integer division or modulo by zero
```

Add `--trace` (`gb run --example 1 --trace`) to see the full Python traceback too.

**Dropping down to Python.** `gb show` prints the Python for your tale, and `dayNN.py` is
always there to read. If a puzzle needs something Gingerbread can't say, edit `dayNN.py` by hand:
`gb run` notices the edit and runs your version. See [the generated
dayNN.py](MANUAL.md#the-generated-daynnpy-and-dropping-down-to-python) for the details.

Happy puzzling, and may Santa bring you fifty stars.
