# Gingerbread — Language Spec, Usage Manual & Implementation Plan

> These are the original design notes, written before and while Gingerbread was built (2026-11-30 to 2026-12-01). They are kept up to date as the reference for how the transpiler behaves. To learn the language, read the [tutorial](TUTORIAL.md) and the [manual](MANUAL.md) instead.

Version of 2026-11-30 (after two independent reviews). Repo: `jochil/gingerbread` (Python 3.11+, uv; an installed `gb` tool that works in any workspace made by `gb init`, with days in `YEAR/dayNN/`). Built first inside `jochil/AoC`, moved out on 2026-12-01 (see Decisions).

## Overview

Gingerbread is an imperative language for Advent of Code. You write programs as short prose sentences, and it transpiles them to plain, readable Python. Every day folder in `jochil/AoC` gets a `dayNN.gb` next to a generated `dayNN.py` that looks hand-written, so you can drop down to Python at any moment.

**Goals**

* Read like a story: "The elves unwrapped the gifts as a floorplan called grid."
* Built-in keywords for the data structures and algorithms AoC needs most: stacks, queues, priority queues, sets, counters, grids, graphs, ranges, BFS/Dijkstra/A\*, memoization, cycle skipping.
* Generated Python matches the style of the existing repo: `part1(lines)` / `part2(lines)`, standard library only, no runtime framework.
* Fast enough: runs on CPython, and on PyPy for the brute-force days.
* Usable from Day 1 (2026-12-01) as a small core, then grown during the event.

**Non-goals for now**

* Its own VM or native backend. The AST is kept separate so one can be added later.
* Static type checking beyond what codegen needs.
* Round-tripping Python back into Gingerbread.

**Who this doc is for:** people working on the transpiler. The *Usage manual*, *Built-in data structures* and *Built-in algorithms* sections are also the user-facing language manual. Where a rule is marked **MUST**, tests should enforce it.

## Design principles

Every sentence has exactly one parse. Prose is the surface, but underneath is a fixed set of sentence forms with slots.

1. **Sentences and blocks.** A statement is one sentence ending in `.`. A sentence ending in `:` opens a block: the following lines, indented 4 spaces more (tabs are an error). One sentence per line. A long sentence may continue on the next line if that line is indented further and the previous line does not end in `.` or `:`.
2. **Articles are optional, but only where a form expects them.** Each production marks the spots where `the`, `a` or `an` may appear (before a kind name, inside fixed phrases like `the size of`, `the top-left of`, `a copy of`, in narrator phrases and in `A state is …`). The parser skips them only there. In a NAME slot they are ordinary words, so `a` and `b` are valid names: `Unpack pair into a and b.` works. `Then` at the start of a sentence is always skipped. The lexer drops no words.
3. **Decorative narrators.** A sentence may start with `The elves`, `Santa`, `The Historian`, `Rudolph`, `They` or `We`. The parser strips the narrator only when a statement verb follows. After a narrator, the verb may be in the -s or past form (`Rudolph increases splits by 1.`, `The elves took a place from the queue.`). A lemma table maps them: regular -s/-ed/-d plus irregular forms (`took`, `found`, `wrote`, `put`, `read`). If the stripped sentence fails but the unstripped one parses, the unstripped parse wins.
4. **Verbs are commands.** Each statement is identified by its verb phrase (`put … into …`, `increase …`, `let … be …`, `is called`, `is now`). Expressions use word operators (`plus`, `is at least`) and symbol operators (`+`, `>=`) with identical meaning.
5. **Names and scope.** Names are one word: lowercase, start with a letter, may contain digits and inner hyphens (`next-beams` → `next_beams`). Symbolic minus MUST therefore be surrounded by spaces (`a - b`); `a-b` is a name. Reserved words cannot be names. `called` and `Let` create a name or rebind it; `is now` requires an existing name. Scope works like Python functions: shared setup, each part and each recipe are a scope; blocks inside them are not.
6. **Literals.** Integers (`42`, `-3`, `1_000_000`), number words `zero` to `twelve`, strings in double quotes with `\"` and `\n` escapes, tuples `(a, b, c)`, lists `[a, b, c]`, `yes`/`no` (also `nice`/`naughty`) for booleans, `nothing` for None.
7. **Comments.** A line starting with `Note:` is a comment and is copied into the Python as `# …`.
8. **Transpile to readable Python.** Each sentence becomes a `# [Ln] sentence` comment followed by its Python lines. Built-in algorithms are written out inline, not hidden in a library. The few helpers needed (grid moves, union-find, freeze) are copied into the generated file, above the main block. A day file never imports a Gingerbread package.
9. **Friendly errors.** A sentence that matches no form gets an error with the line number and, from M2 on, the 3 closest sentence forms: "Did you mean: Put X into NAME."

## Usage manual

A program is a tale: a header, the unwrapping of the input, shared setup, then `Part one:` and `Part two:`. Uppercase words below are slots: NAME is a name, EXPR an expression, COND a condition.

### Program structure

```
This is the tale of day 7, 2025.
The elves unwrapped the gifts as lines called rows.
Let start be the position of "S" in the first of rows.

Part one:
    ...
    Santa receives a star for splits.

Part two:
    ...
```

* `This is the tale of day N, YEAR.` is optional. If it is missing, day and year come from the folder path. If it disagrees with the path, that is a warning.
* Everything before `Part one:` is **shared setup**. It is emitted once as `parse(lines)`. Both parts call it again and unpack its names, so a part may mutate shared data safely.
* `Part one:` / `Part two:` (also `Part 1:` / `Part 2:`) become `part1(lines)` / `part2(lines)`. A missing part returns `None`.
* `Santa receives a star for EXPR.` returns the answer of the part (`return EXPR`). Outside a part it is an error.
* Recipes (functions) are written at top level, anywhere. They are emitted **nested inside each part (and** `parse`**) that calls them**, right after the unpack line, so they see the shared names. See *Recipes*.

### Unwrapping the input

`The elves unwrapped the gifts as FORMAT called NAME.` It appears once, in shared setup.

| FORMAT | Value | Python |
| -- | -- | -- |
| `text` | whole input, trailing newline removed | `"".join(lines).rstrip("\n")` |
| `lines` | list of strings, newlines stripped | `[line.rstrip("\n") for line in lines]` |
| `blocks` | list of blocks; a block is a list of lines; split on blank lines | helper `split_blocks(lines)` |
| `numbers` | every integer in the input, in order | `[int(x) for x in re.findall(r"-?\d+", "".join(lines))]` |
| `number lines` | per line, the list of its integers | `[ints(line) for line in lines]` |
| `a floorplan` | grid: list of lists of characters | `[list(line.rstrip("\n")) for line in lines if line.strip()]` |

**Inputs with sections:** `EXPR read as FORMAT` re-reads one block (a list of lines) or a string in any format above:

```
The elves unwrapped the gifts as blocks called sections.
Let rules be sections at 0 read as number lines.
Let updates be sections at 1 read as number lines.
```

Which file is read is not part of the program. The CLI passes `input` or `input_exampleN`, see *Repo integration*.

### Variables and arithmetic

| Sentence | Python |
| -- | -- |
| `Let NAME be EXPR.` | `name = expr` (create or rebind) |
| `EXPR is called NAME.` | `name = expr` (create or rebind) |
| `NAME is now EXPR.` | `name = expr` (MUST already exist) |
| `TARGET at KEY is now EXPR.` | `target[key] = expr` (list index, ledger key, tally key, floorplan place) |
| `Increase NAME [by EXPR].` / `Decrease …` / `Multiply NAME by EXPR.` | `name += expr` (default 1) / `-=` / `*=` |
| `Unpack EXPR into NAME, NAME and NAME.` | `a, b, c = expr` |
| `Swap NAME and NAME.` | `a, b = b, a` |

Precedence, from lowest to highest. Word and symbol forms are interchangeable:

 1. `A if COND, otherwise B` (`a if cond else b`)
 2. `or`
 3. `and`
 4. `not`
 5. Comparisons: `is` (`==`), `is not` (`!=`), `is less than` (`<`), `is more than` / `is greater than` (`>`), `is at least` (`>=`), `is at most` (`<=`), `is in`, `is not in`, `is empty`, `is not empty`, `is between A and B` (inclusive; consumes exactly one `and`)
 6. `plus` `+`, `minus` `-`
 7. `times` `*`, `divided by` `/` (floor division `//`, so `-7 divided by 2` is `-4`), `divided exactly by` (true division), `modulo` `%` (never negative for a positive divisor)
 8. `to the power of` `**`
 9. Unary `negative X`, `-X`
10. Postfix forms: `at`, `moved`, `turned`, `sorted`, `reversed`, `paired with`, `without item`, `read as`. Parentheses group.

### Value forms

The operand of every `the X of EXPR` form is parsed at the postfix level (10): `the sum of xs plus 1` is `sum(xs) + 1`, and `the size of xs at 0` is `len(xs[0])`. Use parentheses for more.

* **Generators** have one fixed shape: `the AGG of EXPR for each X in xs [where COND]`, AGG = `sum`, `product`, `least`, `greatest`, `list` or `set`. Here EXPR runs up to `for each`. Elsewhere a generator needs parentheses.
* **Indexing:** `xs at I` works for lists, strings, ledgers (key), tallies (key) and floorplans (place). `items I to J of xs` (inclusive), `the first of xs`, `the first N of xs`, `the last of xs`, `the last N of xs`, `the rest of xs`.
* **Counting:** `the size of xs` (`len`), `how many X in xs` (occurrences in any collection), `the count of X in xs where COND`.
* **Aggregates:** `the sum of xs`, `the product of xs` (`math.prod`), `the least of xs`, `the greatest of xs`, `the least of xs by EXPR` / `the greatest of xs by EXPR` (`min`/`max` with a key; `it` is the element), `any X in xs where COND`, `every X in xs where COND` (`all`).
* **Sequences:** `xs paired with ys` (`list(zip(xs, ys))`), `xs without item I` (copy without index I), `the windows of N in xs` (list of N-tuples), `xs sorted`, `xs sorted by EXPR` (`it` in scope), `… descending`, `xs reversed`, `a copy of x`, `a deep copy of x`.
* **Math:** `the absolute of x`, `the sign of x`, `the gcd of a and b`, `the lcm of xs`, `the square root of x` (`math.isqrt` for ints), `the distance from P to Q` (Manhattan).
* **Conversion:** `the number in s` (first int), `the numbers in s` (all ints, `-` read as a sign), `the whole numbers in s` (all unsigned ints: `[int(x) for x in re.findall(r"\d+", s)]`, so `11-22` gives `[11, 22]`), `the number of s` (`int(s)` for the whole string), `the digits of n`, `the digit of s` (`int(s)` for one char), `the text of x` (`str`).

### Strings

* `the words of s` (`split()`), `the characters of s` (`list(s)`), `s split by ","`, `xs joined by ","` (`join` with `str` per item), `s with "a" replaced by "b"`, `s trimmed` (`strip`), `s starts with "x"`, `s ends with "x"`, `the position of x in s` (`index`), `s contains "x"`.
* **Whole-string patterns:** `If s matches "{name}: {a}-{b}":` binds `name`, `a`, `b` inside the block. A captured piece of only digits (optional `-`) becomes an `int`. `{_}` matches without binding. `Read s as "{a},{b}".` binds the names or raises an error naming the line. Compiled to an anchored regex with `(.*?)` groups; literal parts are escaped.
* **Scanning:** `every match of "mul({a},{b})" in s` is the list of capture tuples of all non-overlapping matches (`re.finditer`). `For each match of "mul({a},{b})" in s:` loops and binds `a` and `b`. Same capture rules.

### Conditions

```
If COND:
    ...
Otherwise if COND:
    ...
Otherwise:
    ...
```

### Loops

| Sentence | Python |
| -- | -- |
| `While COND:` / `Until COND:` | `while c:` / `while not c:` |
| `For each X in xs:` | `for x in xs:` (ledger/tally: keys) |
| `For each X and Y in xs:` | `for x, y in xs:` (ledger/tally: `.items()`) |
| `For each X at I in xs:` | `for i, x in enumerate(xs):` |
| `For every X from A to B:` | `for x in range(a, b + 1):` (inclusive; `down to` counts backwards) |
| `For every X below N:` | `for x in range(n):` |
| `Repeat N times:` | `for _ in range(n):` |
| `Repeat forever:` | `while True:` |
| `Repeat until NAME stops changing:` | fixpoint, see *Built-in algorithms* |
| `Repeat N times, skipping cycles in NAME:` | cycle skip, see *Built-in algorithms* |
| `Stop.` / `Skip.` | `break` / `continue` |

Combinatoric loops (pairs, groups, orders, choices, windows) are listed under *Built-in algorithms*.

### Recipes (functions)

```
To count paths from place and goal, remembering:
    If place is goal:
        Report 1.
    Report the sum of count paths from next and goal for each next in the roads from place in tunnels.
```

* Header: `To WORDS (from|with|of|for|on) PARAM[, PARAM] [and PARAM][, remembering]:`. The words before the preposition form the name (`count_paths`). A parameter may name its kind: `from grid as a floorplan and start`.
* Calls repeat the same words and preposition: `count paths from start and "out"`. A first parser pass collects all recipe names, so calls may come before definitions. The longest name match wins.
* Call arguments are parsed at the plus/minus level (6) and separated by `,` or the last `and`. A comparison, boolean `and`/`or`, `for each` or `where` ends the argument list. So `If safe of levels and done:` is `safe(levels) and done`.
* `Report EXPR.` returns; `Report.` returns `None`.
* Emitted as a nested `def` inside every part (and `parse`) that calls it, after the unpack line. Recipes that call each other are nested together, in dependency order. They read the enclosing names; assigning an enclosing name is a checker error (pass it in instead).
* `, remembering` adds `@functools.cache`. Because the recipe is nested, its cache starts fresh for every call of `part1`/`part2`. At call sites, every argument that is not an int, string, bool or tuple of those is wrapped in `freeze(...)`, so the recipe receives the frozen value (tuples, frozensets).

### Output

* `Santa receives a star for EXPR.` — the part's answer.
* `The elves whisper EXPR[, EXPR].` — debug print (`print(...)`).
* `Show NAME.` — pretty-print a floorplan or collection (helper `show`).

## Built-in data structures

Each structure has a lore name, a creation sentence and verbs, and maps to one plain Python type. The checker records each name's **kind** from its creation sentence, its unwrap format, or a parameter annotation (`from s as a sack`). Verbs whose Python depends on the kind (`Put`, `Take`, `Remove`, `For each A and B in`) on a name of unknown kind are a checker error: "Tell me what NAME is, e.g. `from NAME as a sack`." There is no runtime dispatch.

**Creation (all kinds):** `A KIND called NAME.` (empty) · `A KIND called NAME holds EXPR[, EXPR].` (initial items) · `Into a KIND called NAME, put EXPR.` · `Let NAME be EXPR as a KIND.` (converts an existing collection). Creating again with the same name rebinds it, like `Let`.

**Ends of sequences:** every kind uses the same two words, `front` and `back`. `Put X into NAME.` adds at the back. `Take X from NAME.` takes from the kind's natural end (Sack: back, Chimney: front, Workshop: most urgent). The other end is always spelled out: `Put X at the front of NAME.`, `Take X from the back of NAME.`, `Take X from the front of NAME.`

| Lore name | Is | Python | Key sentences |
| -- | -- | -- | -- |
| list | list | `list` | `Put X into xs.` → `append` · `Put X at the front of xs.` → `insert(0, x)` · `Remove X from xs.` → `remove` · `xs at I is now X.` |
| Sack | stack (LIFO) | `list` | `Put X into s.` → `append` · `Take X from s.` → `x = s.pop()` · `the top of s` → `s[-1]` |
| Chimney | queue / deque | `collections.deque` | `Put X into q.` → `append` · `Put X at the front of q.` → `appendleft` · `Take X from q.` → `x = q.popleft()` · `Take X from the back of q.` → `x = q.pop()` |
| Workshop | priority queue (min) | `list` + `heapq` | `Put X into w with priority P.` → `heapq.heappush(w, (p, next(TIE), x))` · `Take X from w.` → `_, _, x = heapq.heappop(w)` · `Take X and P from w.` → `p, _, x = …` · `A workshop called w holds X with priority P.` |
| Stocking | set | `set` | `Put X into s.` → `add` · `Remove X from s.` → `discard` · `X is in s` · `a shared with b` (`&`), `a joined with b` (`|`), `a without b` (`-`) |
| Ledger | map | `dict` (`defaultdict` if `with default V`) | `A ledger called l with default 0.` · `l at K is now V.` (new keys allowed) · `l at K` · `K is in l` · `the keys of l`, `the values of l` |
| Tally | counter / multiset | `collections.Counter` | `Count X in t.` → `t[x] += 1` · `Add N to X in t.` → `t[x] += n` · `t at X` / `how many X in t` · `the N most common in t` · `the total of t` → `t.total()` |
| Floorplan | 2D grid | `list[list[str]]` | see below |
| Garland | ring / rotating list | `collections.deque` | `Rotate g by N.` → `g.rotate(n)` · `Put X into g.` · `Take X from g.` (front) |
| Family | union-find | helper class `Family` | `Join A and B in f.` · `A and B are related in f` · `the groups of f` (list of sets) · `the number of groups in f` |
| Map of roads | weighted graph | `defaultdict(dict)` | `Add a road from A to B[ of length N][ both ways] to r.` · `the roads from A in r` (neighbors) · `the length of road from A to B in r` · `the places of r` |
| Span | inclusive integer range | `tuple (lo, hi)` | `the span from A to B` · `X is within s` · `the length of s` (`hi - lo + 1`) · `the overlap of a and b` (span or `nothing`) · `spans merged` (sorted, merged list) |

Notes:

* Any collection works with `For each`, `the size of`, `is empty`, `is in`, `how many X in` and `as a list`.
* `TIE` is one module-level helper, `TIE = itertools.count()`, shared by every Workshop and every Search in the file. Priorities never need to be comparable beyond the first tuple element.
* Lists, Ledgers and Tallies are passed by reference, like in Python. `a copy of x` makes a shallow copy and `a deep copy of x` a deep one.

### Floorplan (grids)

Places are `(row, col)` tuples, with row 0 at the top. Directions are constant vectors: `north` (-1, 0), `east` (0, 1), `south` (1, 0), `west` (0, -1), and the diagonals `north-east` etc. Directions are values, not a kind.

| Sentence / expression | Python |
| -- | -- |
| `grid at P` | `grid[p[0]][p[1]]` |
| `grid at P is now "#".` | `grid[p[0]][p[1]] = "#"` |
| `grid shows "#" at P` (condition) | `grid[p[0]][p[1]] == "#"` |
| `P is inside grid` | `0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[0])` |
| `P is not inside grid` | `not (0 <= p[0] < len(grid) and 0 <= p[1] < len(grid[0]))` |
| `the place where grid shows "S"` | helper `find(grid, "S")` (first, row-major) |
| `the places in grid [showing "#"]` | helper `places(grid, ch=None)` |
| `the neighbors of P in grid` | helper `neighbors4(grid, p)` (inside only) |
| `the eight neighbors of P in grid` | helper `neighbors8(grid, p)` |
| `P moved D [by N]` | helper `move(p, d, n=1)` |
| `D turned left`, `D turned right`, `D turned around` | helpers `turn_left(d)`, `turn_right(d)`, `(-d[0], -d[1])` |
| `the four directions`, `every direction` | `[NORTH, EAST, SOUTH, WEST]`, all 8 |
| `the height of grid`, `the width of grid` | `len(grid)`, `len(grid[0])` |
| `the top-left of grid` (also `top-right`, `bottom-left`, `bottom-right`) | corner tuples |
| `grid turned right`, `grid flipped`, `the columns of grid` | rotate clockwise, reverse rows, transpose (new grids; `turned` on a known floorplan) |
| `the direction called "^"` | helper `ARROWS` lookup for `^ > v <` and `U R D L` |

Place arithmetic always goes through `moved`. `plus` on tuples would concatenate them in Python, so `P plus D` with a direction constant is a compile error that suggests `P moved D`.

## Built-in algorithms

The flexible `Search` block covers BFS, Dijkstra, A\*, flood fill and path counting with one syntax. The other algorithms are single sentence forms. All of them are emitted as visible inline Python, never as a library call.

### Search

```
Search SPACE for GOAL-KIND, called NAME:
    A state is FIELD, FIELD and FIELD.
    Starting from EXPR, EXPR, EXPR.          (repeatable: several starts)
    The next states are:
        ... Go to EXPR, EXPR, EXPR.         (any statements; each Go to yields one successor)
    Every step costs EXPR.                   (optional; evaluated on the successor's fields)
    Only where COND.                         (optional; filter on the successor's fields)
    Avoiding "#".                            (floorplan only; = Only where not SPACE shows "#" at place)
    Stop when COND.                          (optional; goal test on a popped state)
    Guessing by EXPR.                        (optional; A* heuristic on a state's fields)
    Remembering the path.                    (optional)
```

| GOAL-KIND | Algorithm | NAME holds |
| -- | -- | -- |
| `the shortest way` | BFS (Dijkstra if `Every step costs` is given) | steps / cost at the first goal, or `nothing` |
| `the cheapest way` | Dijkstra (A\* with `Guessing by`) | cost at the first goal, or `nothing` |
| `every reachable state` | BFS flood fill, no goal | ledger: state → distance |
| `every way` | count paths to the goal in a DAG (memoized DFS) | integer count |

**Rules**

* `A state is …` names the fields. Inside the sub-sentences the field names are bound to the current state (or to the successor, for costs and filters). Without that line the state has one field, `state`.
* **Grid default:** if SPACE is a floorplan and there is no `The next states are` block, the state is one field `place`, the successors are `the neighbors of place in SPACE`, and every step costs 1.
* **Calling convention:** each sub-sentence becomes a nested function named `NAME_next_states`, `NAME_step_cost`, `NAME_allowed`, `NAME_is_goal`, `NAME_guess` (only those used), with the fields as parameters. A state is stored as a tuple when it has several fields and called with `f(*state)`; with one field it is the bare value, called with `f(state)`.
* **No outer assignment:** statements inside the sub-blocks may not assign names outside the search (a checker error). Read the result after the search instead.
* **Hygiene:** every variable the loop needs is prefixed `NAME_` (`heat_best`, `heat_heap`, `heat_queue`, `heat_state`), so two searches in one part never collide with each other or with user names.
* `TIE` is the shared `itertools.count()` helper. With `Remembering the path.`, `the path of NAME` is `NAME_path`, the list of states from start to goal.

**Emitted loops (MUST match).** Shown for several fields; for one field drop the `*`. `NAME_starts` is the list of `Starting from` states, in order.

BFS (`the shortest way`, no costs):

```python
NAME = None
NAME_seen = set(NAME_starts)
NAME_queue = deque((s, 0) for s in NAME_starts)
while NAME_queue:
    NAME_state, NAME_steps = NAME_queue.popleft()
    if NAME_is_goal(*NAME_state):
        NAME = NAME_steps
        break
    for NAME_next in NAME_next_states(*NAME_state):
        if NAME_next in NAME_seen or not NAME_allowed(*NAME_next):
            continue
        NAME_seen.add(NAME_next)
        NAME_queue.append((NAME_next, NAME_steps + 1))
```

Dijkstra / A\* (`the cheapest way`, or costs given). Without `Guessing by`, the first tuple element is just `NAME_new`:

```python
NAME = None
NAME_best = {s: 0 for s in NAME_starts}
NAME_heap = [(NAME_guess(*s), next(TIE), 0, s) for s in NAME_starts]
heapq.heapify(NAME_heap)
while NAME_heap:
    _, _, NAME_cost, NAME_state = heapq.heappop(NAME_heap)
    if NAME_cost > NAME_best[NAME_state]:
        continue
    if NAME_is_goal(*NAME_state):
        NAME = NAME_cost
        break
    for NAME_next in NAME_next_states(*NAME_state):
        if not NAME_allowed(*NAME_next):
            continue
        NAME_new = NAME_cost + NAME_step_cost(*NAME_next)
        if NAME_next not in NAME_best or NAME_new < NAME_best[NAME_next]:
            NAME_best[NAME_next] = NAME_new
            heapq.heappush(NAME_heap, (NAME_new + NAME_guess(*NAME_next), next(TIE), NAME_new, NAME_next))
```

Flood fill (`every reachable state`):

```python
NAME = {s: 0 for s in NAME_starts}
NAME_queue = deque(NAME_starts)
while NAME_queue:
    NAME_state = NAME_queue.popleft()
    for NAME_next in NAME_next_states(*NAME_state):
        if NAME_next in NAME or not NAME_allowed(*NAME_next):
            continue
        NAME[NAME_next] = NAME[NAME_state] + 1
        NAME_queue.append(NAME_next)
```

Path counting (`every way`):

```python
@functools.cache
def NAME_ways(NAME_state):
    if NAME_is_goal(*NAME_state):
        return 1
    return sum(NAME_ways(n) for n in NAME_next_states(*NAME_state) if NAME_allowed(*n))

NAME = sum(NAME_ways(s) for s in NAME_starts)
```

With `Remembering the path.`, BFS and Dijkstra also keep `NAME_parent = {s: None for s in NAME_starts}`, set `NAME_parent[NAME_next] = NAME_state` wherever a state is added or improved, and on the goal walk back from `NAME_state` into `NAME_path` (then `reverse()`).

**Short form:** `The shortest way through GRID from P to Q[, avoiding "#"], is called NAME.` is a Search with grid defaults and `Stop when place is Q`.

### Loops over states

Fixpoint, `Repeat until grid stops changing:`. The snapshot is copied by kind: floorplan `[row[:] for row in grid]`, list/set/dict/Counter `.copy()`, ints and strings directly, unknown `copy.deepcopy`. `Skip.` works because the test is in the `while`:

```python
grid_before = None
while grid != grid_before:
    grid_before = [row[:] for row in grid]
    ...body...
```

Cycle skip, `Repeat N times, skipping cycles in grid:`. The loop body MUST depend only on the named state. The counter is incremented before the body, so `Skip.` works:

```python
grid_seen = {}
grid_i = 0
while grid_i < N:
    grid_key = freeze(grid)
    if grid_seen is not None and grid_key in grid_seen:
        grid_cycle = grid_i - grid_seen[grid_key]
        grid_i += (N - grid_i) // grid_cycle * grid_cycle
        grid_seen = None
        continue
    if grid_seen is not None:
        grid_seen[grid_key] = grid_i
    grid_i += 1
    ...body...
```

### Other algorithms

| Need | Gingerbread | Emitted as |
| -- | -- | -- |
| Memoized recursion | `To ways for design, remembering:` | nested `def` + `@functools.cache`, args frozen |
| Pairs | `For every pair A and B in xs:` | `itertools.combinations(xs, 2)` |
| Groups | `For every group G of 3 in xs:` | `itertools.combinations(xs, 3)` |
| Orders | `For every order O of xs:` | `itertools.permutations` |
| Choices with repeats | `For every choice C of 3 from ops:` | `itertools.product(ops, repeat=3)` |
| Cartesian product | `For every choice A from xs and B from ys:` | `itertools.product(xs, ys)` |
| Windows | `For every window W of 3 in xs:` | `zip`-based window loop |
| Topological order | `the order of r by dependencies` (r = map of roads) | Kahn's algorithm with a `deque` |
| Binary search | `the smallest N from LO to HI where COND` | bisect loop (COND must be monotonic) |
| Polygon | `the area of polygon pts` · `the inner points of polygon pts` | shoelace formula + Pick's theorem |
| Number theory | `the gcd of …`, `the lcm of …`, `x modulo y` | `math.gcd`, `math.lcm`, `%` |
| Sorting | `xs sorted by EXPR [descending]` | `sorted(xs, key=lambda it: …)` |

`freeze(x)` turns lists, sets, dicts and grids (recursively) into tuples and frozensets.

## Grammar reference

The parser is a hand-written, line-oriented recursive-descent parser. Each sentence is tried against the statement forms in a fixed priority order, and the first full match wins. A sentence that matches two forms is a grammar bug and MUST fail a test.

### Lexing

1. Split the file into lines. Track indentation (multiples of 4 spaces), join continuation lines, drop blank lines, and keep `Note:` lines as comment nodes.
2. Tokenize: `STRING`, `INT`, `WORD` (lowercased; the original kept for error messages), `SYMBOL` (`( ) [ ] , + - * / % ** < > <= >= == != { }`), `END` (`.`) and `OPEN` (`:` at the end of a line).
3. Turn number words `zero`…`twelve` into `INT` (so the grammar says `part INT`, and `the eight neighbors` is `the INT neighbors`).
4. The lexer drops nothing. Optional articles, `then` and narrators are handled by the parser (see *Design principles* 2–3). The lemma table for narrator verb forms lives in `lexer.py`.

### Reserved words

The reserved word list MUST be generated from the grammar: every literal word in any production is reserved (a test asserts this). It includes at least: `is called now let be not in and or plus minus times divided exactly by modulo to power of at from with for each every where if otherwise while until repeat stop skip report put into take remove increase decrease multiply unpack swap search starting go costs only avoiding guessing remembering part santa receives star whisper show yes no nice naughty nothing it count add rotate join holds default priority front back top total size first last rest turned left right around items length match matches read as below down`, the kind names `list sack chimney workshop stocking ledger tally floorplan garland family roads span`, and the direction constants (`north` … `north-west`). Corners are hyphenated words (`top-left`), so `left` stays a turn word only.

### Statement forms (EBNF)

`ART` = an optional `the`/`a`/`an` that the parser skips. `NARR` = an optional narrator.

```
program    = [header] { toplevel } ;
header     = "this" "is" ART "tale" "of" "day" INT "," INT END ;
toplevel   = unwrap | recipe | part | statement ;
unwrap     = NARR "unwrapped" ART "gifts" "as" format "called" NAME END ;
format     = "text" | "lines" | "blocks" | "numbers" | "number" "lines" | ART "floorplan" ;
part       = "part" INT OPEN block ;                       (* INT is 1 or 2 *)
recipe     = "to" WORD { WORD } prep params ["," "remembering"] OPEN block ;
prep       = "from" | "with" | "of" | "for" | "on" ;
params     = param { "," param } [ "and" param ] ;
param      = NAME [ "as" ART KIND ] ;
block      = INDENT statement { statement } DEDENT ;

statement  = NARR ( let | assign | reassign | update | unpack | swap | create | put | take
           | remove | ifst | loop | search | answer | report | print
           | "stop" END | "skip" END | call END ) ;
let        = "let" NAME "be" expr END ;
assign     = expr "is" "called" NAME END ;
reassign   = target "is" "now" expr END ;               (* target = NAME | postfix "at" sum *)
update     = ("increase"|"decrease") target ["by" expr] END | "multiply" target "by" expr END ;
create     = ART KIND "called" NAME ["with" "default" expr] ["holds" exprlist ["with" "priority" expr]] END
           | "into" ART KIND "called" NAME "," "put" exprlist END ;
put        = "put" sum ( "into" NAME ["with" "priority" expr] | "at" ART "front" "of" NAME ) END ;
take       = "take" NAME ["and" NAME] "from" [ART ("front"|"back") "of"] NAME END ;
ifst       = "if" cond OPEN block { "otherwise" "if" cond OPEN block } [ "otherwise" OPEN block ] ;
answer     = "receives" ART "star" "for" expr END ;      (* narrator "santa" required *)
search     = "search" postfix "for" goalkind "," "called" NAME OPEN searchbody ;
goalkind   = ART "shortest" "way" | ART "cheapest" "way" | "every" "reachable" "state" | "every" "way" ;
searchbody = INDENT [ "a" "state" "is" fields END ] { "starting" "from" exprlist END }
             [ ART "next" "states" "are" OPEN block ]     (* block may contain: "go" "to" exprlist END *)
             [ "every" "step" "costs" expr END ] [ "only" "where" cond END ] [ "avoiding" STRING END ]
             [ "stop" "when" cond END ] [ "guessing" "by" expr END ] [ "remembering" ART "path" END ] DEDENT ;
fields     = ART NAME { "," ART NAME } [ "and" ART NAME ] ;
call       = WORD { WORD } prep args ;                  (* longest known recipe name *)
args       = sum { "," sum } [ "and" sum ] ;
```

The loop, collection and grid sentences follow the tables in the *Usage manual* and *Built-in data structures*. Those tables are normative: each row is one production. Expressions use precedence climbing with the 10 levels listed under *Variables and arithmetic* (`sum` = level 6, `postfix` = level 10). Multi-word operators (`is at least`, `divided exactly by`, `paired with`) are matched greedily as single operator tokens before precedence parsing.

### Ambiguity rules

* `is` inside a condition means equality. As a statement it only appears in `is called`, `is now` and the Search line `A state is …`.
* `and`: the statement form decides first (parameter, field and argument lists, `For every pair A and B`, `is between A and B`, `Join A and B`). Only then is it boolean.
* `at` after an expression is indexing, except in the fixed phrases `at the front of` and `grid shows X at P`, which are tried first.
* `of` after a known recipe name is a call. After `the sum`, `the size` etc. it belongs to the aggregate. Otherwise it is an error with a suggestion.
* A narrator is only stripped if a statement verb follows (`We is now 3.` is an error: `we` is reserved).

## Transpiler architecture & code generation

The transpiler is four passes in plain Python 3.13 with no dependencies. The code it generates MUST run on Python 3.11, so PyPy 3.11 can execute it: no `type` statements, no PEP 695 generics, no 3.12 f-string nesting.

Pipeline: [dayNN.gb](<http://dayNN.gb>) → Lexer ([lexer.py](<http://lexer.py>)) → Parser ([parser.py](<http://parser.py>), builds [ast.py](<http://ast.py>) nodes) → Checker ([checker.py](<http://checker.py>); side output: errors with line + closest sentence forms) → Emitter ([emit.py](<http://emit.py>); side input: [helpers.py](<http://helpers.py>), copied into day files when used) → [dayNN.py](<http://dayNN.py>) (part1/part2, runs on CPython or PyPy; side: `gb run` runs it and maps errors back to .gb lines).

Only the checker and emitter know about collection kinds. The lexer and parser stay purely syntactic, so a future VM backend can reuse them unchanged.

### Pass responsibilities

1. **Lexer** — see *Grammar reference → Lexing*. Every token keeps its line and column.
2. **Parser** — builds an AST of frozen dataclasses: `Program`, `Recipe`, `Part`, one class per statement form (`Let`, `Assign`, `Put`, `Take`, `Search`, …) and per expression form (`BinOp`, `Call`, `Aggregate`, `Index`, `GridShows`, …). Every node carries `line` and the original sentence text. `ast.py` is agreed first (see *Implementation plan*).
3. **Checker** — resolves names per scope (shared setup, each part, each recipe). It records each name's kind (`list`, `sack`, `chimney`, `workshop`, `stocking`, `ledger`, `tally`, `floorplan`, `garland`, `family`, `roads`, `span`, `unknown`), builds the recipe table and the recipe call graph (which part needs which recipes), and reports: undefined names, `is now` before a name exists, kind-dependent verbs on `unknown` kinds, assignments to outer names inside recipes or search sub-blocks, and `plus` with a direction constant.
4. **Emitter** — walks the checked AST and writes Python text following the rules and formatting below.

### Code generation rules

* **File shape (MUST):** header lines → imports → `TIE` and other used helpers → `parse(lines)` → `part1(lines)` → `part2(lines)` → `if __name__ == "__main__":` block. **Helpers always come before the main block**, otherwise running the file raises `NameError`. The main block matches the repo's `template.py`, but reads `sys.argv[1]` or `input`. See *Complete examples*.
* **Shared setup:** `parse(lines)` returns the shared names as a tuple, in definition order. Each part starts with `a, b, c = parse(lines)` (`a = parse(lines)` for one name). Calling `parse` again per part costs a second parse but keeps part 2 safe from part 1's mutations.
* **Recipes:** emitted as nested `def`s right after the unpack line of each function that calls them (directly or through other recipes), in dependency order. Not emitted at module level.
* **Comments:** before the Python of each sentence, `# [L<line>] <original sentence>`. This includes block openers (the comment goes above the `if`/`for`/`while`/`def`) and every Search sub-sentence (above the code it produces). The unwrap sentence gets one inside `parse`. `Part one:` / `Part two:` get none: the `def part1(lines):` line stands for them. `Note:` lines become plain `# …` comments.
* **Name hygiene:** hyphens become underscores. A user name gets a trailing underscore if it is in `keyword.kwlist`, in `dir(builtins)`, the name of a used module (`re`, `math`, `heapq`, `itertools`, `functools`, `collections`, `copy`, `os`, `sys`), any helper name, or `lines`. Emitter-internal names are always prefixed with the owning NAME (`heat_best`, `grid_seen`), so they cannot collide.
* **Kinds drive methods:** see the data structure table. Iterating a ledger or tally with two names emits `.items()`, with one name the keys.
* **Inline over helpers:** prefer short inline expressions (`grid[p[0]][p[1]]`, `p[0] + d[0]`) when they fit on one line. Use a helper when the logic needs more than one line (neighbors, union-find, freeze, split_blocks, polygon area).
* **Helpers:** live in `gingerbread/helpers.py` as top-level functions and constants. A registry maps each helper name to its source text and its dependencies (other helpers, imports). The emitter copies only the used helpers plus their dependencies, in registry order. No day file imports `gingerbread`.
* **Search emission:** the nested functions, then exactly the loop for its GOAL-KIND from *Built-in algorithms*.
* **Hash header (MUST):** line 1 is `# Generated by Gingerbread from dayNN.gb · sha256:<hex>` and line 2 is the edit note. `<hex>` = the first 16 hex characters of SHA-256 over the UTF-8 bytes from the start of line 3 to the end of the file, with LF line endings and a final newline. Files are written with `encoding="utf-8", newline="\n"`. See *Repo integration* for what `build` and `run` do with it.
* **Target Python 3.11:** no `type` statements, no PEP 695 generics, no 3.12 f-string nesting. A test compiles every golden output with Python 3.11 (`python3.11 -m py_compile`).
* **Determinism:** same `.gb` → byte-identical `.py`. No timestamps.

### Formatting (MUST, so golden tests don't drift)

* 4-space indentation, LF line endings, one final newline, no trailing spaces.
* Imports: all `import x` lines sorted alphabetically, then all `from x import y` lines sorted, no blank line between the two groups. `os` and `sys` are always imported (main block).
* Two blank lines between top-level definitions and before the main block. One blank line between nested `def`s and after the last nested `def`. No other blank lines inside functions.
* Strings use double quotes. Generated expressions are fully parenthesized only where Python precedence requires it.
* Golden tests compare text exactly (ignoring line 1). If a formatting detail is not covered here, add the rule here first.

## Repo integration & CLI

Gingerbread is its own package (`jochil/gingerbread`, MIT), installed as a tool: `uv tool install "gingerbread[aocd] @ git+https://github.com/jochil/gingerbread"`. The `aocd` extra is only needed by `gb new`. Solutions live in a **workspace**: any folder marked by a `gingerbread.toml` file, made by `gb init`. Days use the layout `YEAR/dayNN/`, with `aocd`-downloaded `input` and `input_exampleN` files.

### Layout

```
gingerbread/                # this repo
  gingerbread/              # the transpiler
    __init__.py
    __main__.py             # python -m gingerbread also works
    cli.py
    lexer.py
    parser.py
    ast.py                  # dataclasses for every node
    checker.py              # names, kinds, recipe table, errors
    emit.py                 # Python code generator
    helpers.py              # helper registry: source + dependencies
    errors.py
    template.gb             # the default template, shipped in the wheel
  tests/
    cases/                  # NAME.gb + NAME.expected.py golden pairs
    ports/                  # .gb ports of past days + expected answers
  editors/vscode-gingerbread/
  pyproject.toml

advent-of-code/             # a user's workspace
  gingerbread.toml          # written by gb init; marks the workspace
  template.gb               # written by gb init; optional, overrides the default
  2025/day01/
    day01.gb                # you write this
    day01.py                # generated
    input, input_example1
```

### pyproject.toml

```toml
[project]
name = "gingerbread"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
aocd = ["advent-of-code-data>=2.1.0"]

[project.scripts]
gb = "gingerbread.cli:main"
```

The transpiler itself uses only the standard library.

### CLI

Every command except `gb init` works inside a workspace, found by walking up from the current folder to the nearest `gingerbread.toml`. Outside one, `gb` stops with "not inside a Gingerbread workspace (no gingerbread.toml found). Run gb init in your Advent of Code folder first". `YEAR DAY` may be left out when the current folder is a day folder (`2025/day01`).

| Command | Does |
| -- | -- |
| `gb init [FOLDER]` | make FOLDER (default: the current folder) a workspace: write `gingerbread.toml` and a copy of the default `template.gb`; never overwrites |
| `gb build [YEAR DAY] [--force]` | transpile `dayNN.gb` → `dayNN.py`. From M2: refuses if `dayNN.py` was edited by hand (hash mismatch) or has no Gingerbread header, unless `--force` |
| `gb run [YEAR DAY] [--example N] [--pypy] [--trace]` | build (skipped with a warning if `dayNN.py` was edited by hand), then run `dayNN.py` with `input` or `input_exampleN` |
| `gb check [YEAR DAY]` | parse and check only; prints errors |
| `gb show [YEAR DAY]` | print the generated Python without writing it |
| `gb watch [YEAR DAY] [--example N] [--pypy]` | rebuild and rerun on every save of the `.gb` file (M2) |
| `gb new YEAR DAY` | create the day folder, download input and examples via aocd, copy `template.gb` (the workspace's, else the default) and build (M2) |

* Running: `gb run` executes `python dayNN.py <inputfile>` with the interpreter that runs `gb`, cwd = the day folder.
* `--pypy` runs `uv run --no-project --python pypy@3.11 dayNN.py <inputfile>`. `--no-project` keeps uv from picking up a project around the workspace; generated files need only the standard library.
* Without aocd installed, `gb new` still creates the folder and `dayNN.gb`, and prints the install command for the `aocd` extra.

### [template.gb](<http://template.gb>)

```
This is the tale of day DAY, YEAR.
The elves unwrapped the gifts as lines called rows.

Part one:
    Santa receives a star for the size of rows.

Part two:
    Santa receives a star for the size of rows.
```

### Runtime errors

When `dayNN.py` raises, `gb run` reads the traceback, finds the nearest `# [Ln]` comment above the failing Python line, and prints `day07.gb line 12: <sentence>` followed by the Python error. The full traceback is shown with `--trace`.

## Implementation plan

Build in five milestones; each is usable on its own and ends with its acceptance tests green. M1 must be done before Day 1 unlocks (2026-12-01, 06:00 CET). AoC 2025 had 12 puzzles; the plan assumes the same for 2026, so everything important lands in the first week.

1. **M1 — Core (tonight).**
   * Lexer, parser, checker and emitter for: header; unwrap (`text`, `lines`, `blocks`, `numbers`, `number lines`) and `read as`; shared setup → `parse()`; parts; `Let`, `is called`, `is now`, `at … is now`, `Increase`/`Decrease`/`Multiply`; all operators incl. the conditional; `If`/`Otherwise`; `While`/`Until`; all `For each` variants; `For every … from … to` / `below`; `Repeat N times` / `forever`; `Stop`/`Skip`.
   * Values: lists, strings (words, split, joined, trimmed, position, numbers in), aggregates and generators, `first N`/`last N`, `paired with`, `without item`, `sorted by`, `least/greatest by`, `how many`.
   * Collections with concrete verbs: Stocking, Ledger, Tally.
   * `whisper`, the answer sentence, `Note:`, `# [Ln]` comments, the hash header (written, not yet enforced), the formatting rules.
   * `pyproject.toml` changes, `gb build`, `gb run` (incl. the hand-edit skip), `gb check`, `gb show`.
   * Accept: Example 1 golden matches exactly; ports of 2025 day01, day02 and day07 give the stored example answers; every golden compiles on Python 3.11.
2. **M2 — Collections, recipes, patterns (by Day 3).** Sack, Chimney, Workshop (`TIE`), Span; kind annotations and the unknown-kind error; recipes (nested emission, call graph, `remembering`, `freeze`); `Unpack`, `Swap`; `matches`, `Read … as`, `every match of`; hash enforcement and `--force`; `gb watch`, `gb new`, the `main.py` prompt; "did you mean" suggestions.
   * Accept: port of 2025 day05 (spans) matches; recipe call-before-definition and nested-recipe tests; a memoized recipe with a grid argument works; 20+ error tests show a line number and a suggestion.
3. **M3 — Grids & search (by Day 4).** Floorplan type and helpers, directions, `moved`, `turned`, corners; the full `Search` block with all four goal kinds and the exact loops; the short form; `Avoiding`; `Remembering the path`; runtime error mapping to `.gb` lines.
   * Accept: Example 2 golden matches and prints `part1: 102`; BFS maze, flood fill, path counting and single-field search tests.
4. **M4 — Remaining algorithms (by Day 7).** Garland, Family, Map of roads, topological order, combinatoric loops, fixpoint and cycle-skip loops, binary search, polygon area, `--pypy`.
   * Accept: cycle skip over 1e9 iterations finishes in < 1 s and matches brute force on a small N; union-find and topo-sort tests.
5. **M5 — Polish (ongoing).** Better suggestions, a VS Code TextMate grammar for `.gb`, performance review of generated code.

### Work split

| Part | Owns | Depends on |
| -- | -- | -- |
| A — Front end | `lexer.py`, `parser.py`, grammar tests | `ast.py` |
| B — Back end | `checker.py` (kinds, scopes), `emit.py`, `helpers.py`, golden `.expected.py` files | `ast.py` |
| C — Tooling | `cli.py`, `errors.py`, hash rule, traceback mapping, `pyproject.toml`, `main.py`, `template.gb` | A and B interfaces |
| D — Ports & QA | `tests/ports/` (.gb ports + `answers.toml`), answer harness, 3.11 compile test | M1 build |

Step zero: one small PR with `ast.py` (all dataclass names and fields for M1–M3) and the `checker` → `emitter` interface (what the checked AST carries: kinds per name, recipe call graph). After that A and B can be built in parallel.

### Test strategy

* **Golden tests:** `tests/cases/X.gb` → emitted Python compared exactly with `X.expected.py`, ignoring line 1. Each must also run without error on a tiny input and compile on Python 3.11.
* **Answer tests:** the existing `dayNN.py` files hard-code their input file, so they can't be run by a harness. Instead, compute each ported day's example answers once (by running the old solution by hand) and store them in `tests/ports/answers.toml` (e.g. `2025-07 = [21, 40]`). The harness runs the generated file on `input_example1` and compares the `part1:`/`part2:` lines.
* **Grammar tests:** every sentence form parses to exactly one AST. Inserting or removing optional articles, `then` and narrators (with verb forms) must not change the AST. Names `a`, `b` and `i` must work as names.
* **Error tests (M2):** wrong sentences produce a line number and at least one suggestion.
* Run with `uv run pytest`.

## Complete examples

These two programs are the first golden tests. The Python shown is the expected output, apart from the hash in line 1.

### Example 1 — 2025 day 7 (port of the existing `day07.py`)

```
This is the tale of day 7, 2025.
The elves unwrapped the gifts as lines called rows.
The position of "S" in the first of rows is called start.

Part one:
    A stocking called beams holds start.
    0 is called splits.
    For each row in rows:
        A stocking called next-beams.
        For each beam in beams:
            If row at beam is "^":
                Increase splits by 1.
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

Expected `day07.py` (verified: prints `part1: 21` / `part2: 40` on `2025/day07/input_example1`):

```python
# Generated by Gingerbread from day07.gb · sha256:3f9c…
# Edit freely: once this file changes, `gb build` stops overwriting it.
import os
import sys
from collections import Counter


def parse(lines):
    # [L2] The elves unwrapped the gifts as lines called rows.
    rows = [line.rstrip("\n") for line in lines]
    # [L3] The position of "S" in the first of rows is called start.
    start = rows[0].index("S")
    return rows, start


def part1(lines):
    rows, start = parse(lines)
    # [L6] A stocking called beams holds start.
    beams = {start}
    # [L7] 0 is called splits.
    splits = 0
    # [L8] For each row in rows:
    for row in rows:
        # [L9] A stocking called next-beams.
        next_beams = set()
        # [L10] For each beam in beams:
        for beam in beams:
            # [L11] If row at beam is "^":
            if row[beam] == "^":
                # [L12] Increase splits by 1.
                splits += 1
                # [L13] Put beam minus 1 into next-beams.
                next_beams.add(beam - 1)
                # [L14] Put beam plus 1 into next-beams.
                next_beams.add(beam + 1)
            # [L15] Otherwise:
            else:
                # [L16] Put beam into next-beams.
                next_beams.add(beam)
        # [L17] beams is now next-beams.
        beams = next_beams
    # [L18] Santa receives a star for splits.
    return splits


def part2(lines):
    rows, start = parse(lines)
    # [L21] A tally called timelines holds start.
    timelines = Counter([start])
    # [L22] For each row in rows:
    for row in rows:
        # [L23] A tally called next-timelines.
        next_timelines = Counter()
        # [L24] For each beam and ways in timelines:
        for beam, ways in timelines.items():
            # [L25] If row at beam is "^":
            if row[beam] == "^":
                # [L26] Add ways to beam minus 1 in next-timelines.
                next_timelines[beam - 1] += ways
                # [L27] Add ways to beam plus 1 in next-timelines.
                next_timelines[beam + 1] += ways
            # [L28] Otherwise:
            else:
                # [L29] Add ways to beam in next-timelines.
                next_timelines[beam] += ways
        # [L30] timelines is now next-timelines.
        timelines = next_timelines
    # [L31] Santa receives a star for the total of timelines.
    return timelines.total()


if __name__ == "__main__":
    wd = os.path.dirname(os.path.realpath(__file__))
    name = sys.argv[1] if len(sys.argv) > 1 else "input"
    with open(os.path.join(wd, name), "r") as f:
        lines = f.readlines()

    print("part1:", part1(lines.copy()))
    print("part2:", part2(lines.copy()))
```

Things to notice: the stocking became a `set` and the tally a `Counter`; iterating a tally with two names emitted `.items()`; `next-beams` became `next_beams`; no helpers were needed, so none were copied in.

### Example 2 — 2023 day 17, part 1 (flexible search)

```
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

Expected `day17.py` (verified: prints `part1: 102` on the puzzle example and compiles on Python 3.11). Example input:

```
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

```python
# Generated by Gingerbread from day17.gb · sha256:8b1e…
# Edit freely: once this file changes, `gb build` stops overwriting it.
import heapq
import itertools
import os
import sys

TIE = itertools.count()
EAST = (0, 1)
SOUTH = (1, 0)


def move(p, d, n=1):
    return (p[0] + d[0] * n, p[1] + d[1] * n)


def turn_left(d):
    return (-d[1], d[0])


def turn_right(d):
    return (d[1], -d[0])


def parse(lines):
    # [L2] The elves unwrapped the gifts as a floorplan called city.
    city = [list(line.rstrip("\n")) for line in lines if line.strip()]
    return city


def part1(lines):
    city = parse(lines)
    # [L5] Search city for the cheapest way, called heat:
    # [L6] A state is a place, a heading and a run.
    # [L9] The next states are:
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
    # [L17] Santa receives a star for heat.
    return heat


def part2(lines):
    return None


if __name__ == "__main__":
    wd = os.path.dirname(os.path.realpath(__file__))
    name = sys.argv[1] if len(sys.argv) > 1 else "input"
    with open(os.path.join(wd, name), "r") as f:
        lines = f.readlines()

    print("part1:", part1(lines.copy()))
    print("part2:", part2(lines.copy()))
```

Things to notice: the helpers sit above the main block; every search variable is prefixed `heat_`; the missing part two still gets a `part2` that returns `None`.

## Decisions

| Question | Decision |
| -- | -- |
| Division | `divided by` and `/` are integer division (`//`). `divided exactly by` is true division. |
| Variable names | One word only. Inner hyphens are allowed (`next-beams` → `next_beams`). No multi-word names. |
| Submitting answers | No. Gingerbread only prints answers; you submit in the browser. |
| `Part two is like part one, but:` | Not now. Use recipes and shared setup; revisit after the first week of puzzles. |
| Narrators | Keep the list: elves, Santa, the Historian, Rudolph, they, we. (I was dropped after review so i works as a name.) |
| Linear-equation solver | No built-in. For those puzzles, edit the generated Python. |
| Stage API | `lexer.lex(source) -> list[Sentence]`; `parser.parse(sentences) -> ast.Program`; `checker.check(program, source_path=None) -> ast.CheckedProgram`; `emit.emit(checked, source_name) -> str`; `cli.transpile(source, source_name)` chains them. Each stage can be called and tested on its own, and `gb check` stops after `check`. |
| Where `CheckedProgram` lives | In `ast.py`, next to the nodes, so checker and emitter can be built in parallel against one contract file. |
| Error reporting | Every stage raises `errors.GingerbreadError` (line, message, column, suggestions). In M1 the first error wins. Warnings (e.g. header vs. folder) go into `CheckedProgram.warnings`. That keeps one error type that M2 suggestions can extend. |
| Hash function | One implementation: `emit.header_hash(body: str) -> str`, where `body` is the text from the start of line 3 to the end of the file. The CLI imports it to verify, so the rule is defined once. |
| `gb build` in M1 vs. hand-written files | `gb build` refuses to overwrite a `dayNN.py` that has no Gingerbread header unless `--force` is given. Generated files are still always overwritten until M2. This keeps existing hand-written solutions safe. |
| Precedence of forms the table omits | Postfix level (10): `shared with`, `joined with`, `without` (set ops), `split by`, `joined by`, `with … replaced by`, `trimmed`, `as a KIND`, `merged`. Comparison level (5): `starts with`, `ends with`, `contains`, `matches`, `shows … at`, `is inside`, `is within`, `are related in`. The results read like conditions, and set and string results are values. |
| AST shape details | `Unwrap` is a statement in `Program.shared`; recipe names are their words joined by a space (`"count paths"`); `If` holds `IfBranch`/`Otherwise` nodes with their own line; each Search sub-sentence is its own node; `For every … from/below` are `ForFromTo`/`ForBelow`; a search gets scope id `<scope>/search:<NAME>`. See the comment block in `gingerbread/ast.py`. |
| `read as` on a string vs. a block | The emitter decides statically. The source counts as a string only when that is visible: a string literal, a string operation, `the text of`, or the name from a `text` unwrap. A string gets `.splitlines()` first; everything else is treated as a block. This avoids a runtime check in readable code. Gap: `read as` on a plain string name is not supported yet. |
| `a copy of x` and `how many` by kind | `.copy()` for list/stocking/ledger/tally, `[row[:] for row in g]` for a floorplan, `copy.copy(x)` for unknown kinds (strings and tuples have no `.copy()`). `how many X in` a stocking or ledger is `int(x in s)`. Each choice is the shortest correct Python for that kind. |
| Helper layout | Imports, one blank line, the used constants as one block (`TIE`, then directions), two blank lines, then each helper function separated by two blank lines, in registry order. This reproduces Example 2's file head exactly. |
| Reserved words vs. "every literal word" | Reserved = the explicit list under *Reserved words*, plus the kind names, `roads`, the directions, the narrator words and `the`. Not every literal grammar word: the spec's own examples use `place`, `next`, `state` and `start` as names, so reserving them would break Example 2. `a`, `an` and `i` stay names. |
| Articles in `Take` name slots | `The elves took a place from the queue.` (spec example) works: an article is skipped in Take's name slots only when a non-reserved name follows, so `Take a from q.` still binds `a`. Other NAME slots never skip articles. |
| Recipe call arity | A call takes exactly as many arguments as the recipe header has parameters (from parser pass 1). That is what makes `If safe of levels and done:` parse as `safe(levels) and done`. |
| Recipe emission details | `# [Ln] <header>` goes above `@functools.cache`, then the nested `def`. Recipes that nothing calls are checked but not emitted. `Report.` becomes `return None`. `freeze(...)` wraps every argument of a remembering recipe unless it is statically hashable (int, str or bool literals and arithmetic on them, sizes, counts, names bound only to such values, already-frozen parameters). When in doubt, it wraps, because freezing an int costs nothing. |
| Known pitfall: the last call argument | By the grammar, the last argument is parsed at the plus/minus level and the arity is fixed, so `f of a and b plus f of c and d` is `f(a, b + f(c, d))`. This is not changed; the manual warns about it and suggests one `Let` per call, or parentheses: `(f of a and b) plus f of c and d`. |
| `--pypy` never installs PyPy | Before running, `gb` checks with `uv python find --no-project pypy@3.11`. If that fails, it stops with "install it with: uv python install pypy@3.11". Without the check, `uv run --python pypy@3.11` would download PyPy silently on first use. |
| Search loop variants | Only the functions a search uses are emitted. No `Only where`/`Avoiding` → no `NAME_allowed` and no check. No `Stop when` → no goal check, and NAME stays `None`. No guess → heap key `NAME_new`/`0`. Cheapest way without costs → `+ 1` inline. Path tracking puts `NAME_path = None` and `NAME_parent` right after `NAME = None`. `every way` puts its cached `NAME_ways` def right after `NAME_starts`. `Avoiding "#"` → `SPACE[place[0]][place[1]] != "#"`. |
| Search goal-kind rules | These are errors: `Stop when` with `every reachable state`, `every way` without `Stop when`, costs or path tracking with flood fill or `every way`, `Remembering the path` without `Stop when`, two searches with the same NAME in one function, a user name equal to a search-internal name (`NAME_seen`, `NAME_best`, …), and `the path of NAME` outside the function the search ran in. Each would otherwise give silently wrong or crashing code. |
| Short form expansion | The checker expands `ShortestWay` into the equivalent long-form Search (grid default, `Stop when place is Q`). Its made-up sub-sentences have no text, so the only comment is the one sentence the user wrote. |
| Search in shared setup | Allowed. `parse()` returns only the search's result NAME (a shared name), never its `NAME_*` internals. So a flood fill done once in setup can be read by both parts. |
| Scanning captures | In `every match of` / `For each match of`, a `{name}` group cannot contain the punctuation or whitespace that appears in the pattern's literal text. For `mul({a},{b})` the group is `([^(),]*?)`. With plain `(.*?)`, the official 2024 day 3 example gives a capture of `64](mul(11,8` and skips `mul(11,8)`, so the answer is wrong. Whole-string forms (`matches`, `Read … as`) keep `(.*?)`, because the anchors prevent this. |
| Pattern emission details | The match variable is `match` (a reserved Gingerbread word, so no user name collides with it). Extra patterns in one `and` chain use `match_2`, `match_3`, … A placeholder that ends a scanning pattern is greedy (`[^…]*`), because a lazy group at the end would always capture nothing. `every match of` with two or more names gives tuples, with one name plain values, and with none the matched texts. Captures bind inside the branch only: the rest of the same condition cannot use them. |
| Floorplan transforms | `grid flipped` → `[row[:] for row in grid[::-1]]` (rows copied, because the spec says new grids, and `grid[::-1]` would share rows). Flipped, turned-right and columns of a floorplan are floorplans again. A floorplan only turns right; `turned left/around` on a floorplan is an error that says to turn right 3 or 2 times. `the place where` with no match is `nothing`. |
| New forms (2026-11-30) | `the whole numbers in s` (unsigned ints, because `the numbers in "11-22"` gives `[11, -22]`), `the number of s` (`int(s)`), and `P is not inside G` (the negation of `is inside`, like `is not in`). These were added to the language surface after the first milestones. |
| Map of roads as a Search SPACE | With no next-states block, the state is `place` and the next states are `r[place]`. `the cheapest way` adds road lengths inline (`NAME_cost + r[NAME_state][NAME_next]`), `the shortest way` counts roads, and `Every step costs` overrides both. `Add a road` without `both ways` emits `r.setdefault(b, {})`, so every place is a key and `the places of r` is `list(r)`. |
| M4 helper and snapshot details | `the smallest N … where` is the helper `smallest_where(lo, hi, lambda n: …)`, because an expression cannot hold a loop. Polygon uses the helpers `polygon_area` and `inner_points`, exact through twice-area arithmetic. A fixpoint snapshot of a map of roads uses `copy.deepcopy`, because `.copy()` would share inner dicts. A fixpoint on a Family is an error, because it has no `==`. `holds` on a family makes singleton groups. |
| Kind changes inside a scope | Kinds are recorded per binding. A kind-dependent verb (Put, Take, Remove, Count, Add to, two-name For each, fixpoint snapshot) on a name whose kind differs from the one the emitter reads is an error naming both lines. `Add … to … in` on a ledger without `with default` is an error. |
| Pattern captures | Visible only inside their own branch (`If`/`Otherwise if`). Reading one after the `If` is an "I don't know NAME yet" error. A name bound before the `If` stays visible. Captures are never shared names. |
| Article before a value form | Optional only when the head word is reserved (`size`, `first`, `last`, `rest`, `total`, `length`, `count`, …), plus three explicit exceptions: `how many`, `any` and `sum of`. `sum` stays usable as a name (it becomes `sum_`), so after `Let sum be …`, write `the first sum of rows` with care. When the head is an ordinary word that could be a name (`height`, `width`, `values`, `keys`, `digits`, `text`, `position`, `columns`, …), `the` is required, so `the first height of rows` reads `height` as a name. This follows design principle 2: articles are optional only where a form expects them. |
| Shared names are surely bound | `parse()` returns only names that are surely bound at the end of the setup: bound at top level, or on every path of an `If` with `Otherwise`. Loop bodies and `If` without `Otherwise` don't count. A part or recipe reading a maybe-bound setup name is an error that suggests binding it before the loop. |
| Idiomatic comparisons | `x is nothing` → `x is None`, `x is not nothing` → `x is not None`. `not` applied directly to one `==`/`!=` emits the flipped operator (`not a is 3` → `a != 3`, `Until n is 0:` → `while n != 0:`). Compound conditions keep `not (…)`. |
| Recipe name rules | No word of a recipe name may be an article, kind word, direction, corner or reserved word, except `count` and `holds`. Those two cannot collide, and keep the spec's own `count paths from` working. Name plus preposition may not clash with a value-form head (`height of`, `sum of`, `smallest`, …). Each error suggests a valid header. |
| Own repository (2026-12-01) | Gingerbread moved out of `jochil/AoC` into the private repo `jochil/gingerbread`, with its history. AoC is back to its state before Gingerbread. The `main.py` language prompt is gone; `gb new` is the way to start a Gingerbread day. Other sections that describe Gingerbread living inside AoC are historical. |
| Workspace marker (2026-12-01) | `gb` finds its root by the nearest `gingerbread.toml`, written by `gb init`, instead of a `pyproject.toml` next to `gingerbread/`. That lets anyone use the installed tool in their own folder. The default `template.gb` ships inside the package; a workspace's own `template.gb` overrides it. Licensed MIT. |
| CRLF is not an edit (2026-12-01) | The hand-edit check turns CRLF into LF before comparing the hash, so a generated file checked out or saved with Windows line endings still counts as generated. `gb build` writes LF either way. |

**Later:** syntax highlighting and an LSP for `.gb`; a REPL (`gb play`); a native backend (bytecode VM or Cranelift) reusing `ast.py` and `checker.py`, if PyPy ever gets too slow.