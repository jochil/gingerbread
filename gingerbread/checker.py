"""Gingerbread checker: scopes, names, kinds and name hygiene (see docs/SPEC.md, Pass responsibilities).

`check(program)` walks the AST once, scope by scope, and returns the `ast.CheckedProgram` the emitter
needs. The first error is raised as `GingerbreadError`; warnings are collected in `.warnings`.

Scopes follow Python functions: shared setup (`parse()`), each part, each recipe, and one scope per
Search for its nested functions. Blocks do not create scopes. While walking a scope the checker keeps
the *current* kind of every bound name (flow-sensitive: last write wins, disagreeing branches give
`unknown`); the kind left at the end of the scope is what `CheckedProgram.kinds` records.
"""

from __future__ import annotations

import builtins
import keyword
import os
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import PurePath

from gingerbread import ast, helpers
from gingerbread.errors import GingerbreadError
from gingerbread.lexer import NUMBER_WORDS
from gingerbread.parser import RESERVED

UNKNOWN = ast.Kind.UNKNOWN

#: modules a generated file may import (spec: Code generation rules -> Name hygiene)
MODULE_NAMES = frozenset({"re", "math", "heapq", "itertools", "functools", "collections", "copy", "os", "sys"})

#: helper and constant names the spec mentions; unioned with `helpers.REGISTRY` once that exists
FALLBACK_HELPER_NAMES = frozenset({
    "split_blocks", "ints", "move", "turn_left", "turn_right", "neighbors4", "neighbors8", "find", "places",
    "show", "freeze", "Family", "topo_order", "TIE", "ARROWS",
    "NORTH", "EAST", "SOUTH", "WEST", "NORTH_EAST", "SOUTH_EAST", "SOUTH_WEST", "NORTH_WEST",
})  # fmt: skip

#: other names the generated file relies on inside functions: the `lines` parameter, the functions
#: every part calls, and names imported with `from collections import …`
GENERATED_NAMES = frozenset({"lines", "parse", "part1", "part2", "deque", "defaultdict"})

FORMAT_KINDS = {ast.Format.FLOORPLAN: ast.Kind.FLOORPLAN, ast.Format.TEXT: ast.Kind.UNKNOWN}

#: statement field that names an existing collection (read, never bound)
REFERENCE_FIELDS: dict[type, str] = {
    ast.Show: "name",
}

#: kinds `Take` works on
TAKE_KINDS = frozenset({ast.Kind.SACK, ast.Kind.CHIMNEY, ast.Kind.WORKSHOP, ast.Kind.GARLAND})

#: verbs that only work on one kind: statement class -> (field naming the collection, kind, example)
KIND_VERBS: dict[type, tuple[str, ast.Kind, str]] = {
    ast.Rotate: ("target", ast.Kind.GARLAND, "A garland called {name}."),
    ast.Join: ("family", ast.Kind.FAMILY, "A family called {name}."),
    ast.AddRoad: ("roads", ast.Kind.ROADS, "A map of roads called {name}."),
}

#: kinds a Search SPACE may have without `The next states are:` (their default moves)
DEFAULT_MOVES = (ast.Kind.FLOORPLAN, ast.Kind.ROADS)

#: suffixes of the emitter's internal names for a search called NAME (`NAME_best`, `NAME_queue`, …);
#: a user name may not take one of them in the same function (spec: Search -> Hygiene)
SEARCH_INTERNALS = (
    "starts", "seen", "queue", "state", "steps", "next", "best", "heap", "cost", "new", "parent", "path",
    "ways", "next_states", "step_cost", "allowed", "is_goal", "guess",
)  # fmt: skip

#: suffixes of the emitter's internal names for `Repeat until NAME stops changing:` (fixpoint) and
#: `Repeat N times, skipping cycles in NAME:` (cycle skip), e.g. `grid_before`, `grid_seen`
FIXPOINT_INTERNALS = ("before",)
CYCLE_INTERNALS = ("seen", "i", "key", "cycle")

#: goal kinds that stop at a goal (BFS, Dijkstra, A*) and those that do not loop to a goal
GOAL_WAYS = (ast.GoalKind.SHORTEST, ast.GoalKind.CHEAPEST)

#: the emitter's extra match variables for an `If` with several patterns in one `and` chain (`match`
#: itself is a reserved word); a user name like `match-2` gets a trailing underscore instead
MATCH_VARIABLE = re.compile(r"match_\d+")

#: what a pattern placeholder must look like: one name, as the lexer reads a word (spec: Strings)
PLACEHOLDER = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")

FOLDER_YEAR = re.compile(r"\d{4}")
FOLDER_DAY = re.compile(r"day(\d{1,2})")


def check(program: ast.Program, source_path: str | os.PathLike | None = None) -> ast.CheckedProgram:
    """Validate `program` and return the CheckedProgram for the emitter. Raises GingerbreadError."""
    checked = _Checker(program, reserved_names()).run()
    checked.warnings.extend(_header_warnings(program.header, source_path))
    return checked


# --- name hygiene -----------------------------------------------------------------------------------


def reserved_names() -> frozenset[str]:
    """Python names a user name must not take: keywords, builtins, modules, helpers and generated names."""
    registry = getattr(helpers, "REGISTRY", None) or {}
    return frozenset(
        {*keyword.kwlist, *dir(builtins), *MODULE_NAMES, *FALLBACK_HELPER_NAMES, *registry, *GENERATED_NAMES}
    )


def python_name(name: str, reserved: frozenset[str] | None = None) -> str:
    """Python identifier for a .gb name or recipe name: hyphens/spaces -> `_`, plus `_` if reserved."""
    py = name.replace("-", "_").replace(" ", "_")
    if py in (reserved_names() if reserved is None else reserved) or MATCH_VARIABLE.fullmatch(py):
        py += "_"
    return py


# --- search helpers (shared with the emitter) -------------------------------------------------------


def expand_shortest_way(node: ast.ShortestWay) -> ast.Search:
    """The long form of `The shortest way through G from P to Q[, avoiding "#"], is called NAME.`

    A Search of G for the shortest way with the grid defaults, `Starting from P.`, `Avoiding "#".` and
    `Stop when place is Q.` The sub-sentences carry the short form's line and an empty sentence, so the
    emitter writes no comment for them (the short form's own comment stands for all of them).
    """
    sub = {"line": node.line, "sentence": ""}
    expr = {"line": node.line, "sentence": node.sentence}
    return ast.Search(
        node.grid,
        ast.GoalKind.SHORTEST,
        node.name,
        starts=(ast.SearchStart((node.start,), **sub),),
        avoiding=None if node.avoiding is None else ast.SearchAvoiding(node.avoiding, **sub),
        stop_when=ast.SearchStopWhen(ast.BinOp("eq", ast.Name("place", **expr), node.goal, **expr), **sub),
        line=node.line,
        sentence=node.sentence,
    )


def search_fields(node: ast.Search) -> tuple[str, ...]:
    """The state's fields: `A state is …`, else `state`, or `place` with the grid default.

    Without `The next states are:` the checker only accepts a floorplan or a map of roads (their
    default moves, with the one field `place`), so this needs no kinds.
    """
    if node.state is not None:
        return node.state.fields
    return ("state",) if node.next_states is not None else ("place",)


def avoiding_field(fields: tuple[str, ...]) -> str | None:
    """The field `Avoiding "#".` looks at: `place`, or the only field; None if there is none."""
    if "place" in fields:
        return "place"
    return fields[0] if len(fields) == 1 else None


def _field_list(fields: tuple[str, ...]) -> str:
    return fields[0] if len(fields) == 1 else ", ".join(fields[:-1]) + " and " + fields[-1]


def _mentions(expr: ast.Expr, names: Iterable[str]) -> str | None:
    """The first of `names` that `expr` reads as a plain name, else None."""
    wanted = set(names)
    for node in ast.walk(expr):
        if isinstance(node, ast.Name) and node.name in wanted:
            return node.name
    return None


# --- header vs. folder ------------------------------------------------------------------------------


def _header_warnings(header: ast.Header | None, source_path: str | os.PathLike | None) -> list[GingerbreadError]:
    """Warn when `This is the tale of day N, YEAR.` disagrees with a `YEAR/dayNN/` folder in the path."""
    if header is None or source_path is None:
        return []
    folders = PurePath(source_path).parts[:-1]
    for year, day in reversed(list(zip(folders, folders[1:]))):
        day_match = FOLDER_DAY.fullmatch(day)
        if FOLDER_YEAR.fullmatch(year) and day_match:
            if (header.day, header.year) != (int(day_match.group(1)), int(year)):
                message = f"The header says day {header.day}, {header.year}, but the file is in {year}/{day}"
                return [GingerbreadError(line=header.line, message=message)]
            return []
    return []


# --- the visitor ------------------------------------------------------------------------------------


@dataclass
class _Frame:
    """One scope while it is being walked: its id, role and the current kind of each bound name."""

    scope: str
    role: str  # "shared" | "part" | "recipe" | "search"
    env: dict[str, ast.Kind] = field(default_factory=dict)
    loop_depth: int = 0
    fields: tuple[str, ...] = ()  # a search scope: the state's fields (for `Go to`)
    state_loops: list[str] = field(default_factory=list)  # names of the fixpoint/cycle-skip loops we are in
    no_default: set[str] = field(default_factory=set)  # ledgers here that may have no default (`dict`)
    paths: set[str] = field(default_factory=set)  # search results here that remember their path
    sure: set[str] = field(default_factory=set)  # names bound on every path so far (not loop variables)


def _error(line: int, message: str) -> GingerbreadError:
    return GingerbreadError(line=line, message=message)


def _kind_label(kind: ast.Kind) -> str:
    """A kind as the sentences say it: `map of roads` for roads, else its name."""
    return "map of roads" if kind is ast.Kind.ROADS else str(kind)


def _merge(envs: Iterable[dict[str, ast.Kind]]) -> dict[str, ast.Kind]:
    """Join the name kinds of alternative paths: a name keeps its kind only if all paths agree."""
    merged: dict[str, ast.Kind] = {}
    for env in envs:
        for name, kind in env.items():
            merged[name] = kind if merged.get(name, kind) == kind else UNKNOWN
    return merged


def _pattern_names(names: Iterable[str]) -> list[str]:
    return [name for name in names if name != "_"]


def _check_pattern(pattern: str, names: Iterable[str], line: int) -> None:
    """Every `{…}` of a pattern is `_` or a name that can be used afterwards, and no name repeats."""
    seen: set[str] = set()
    for name in names:
        if name == "_":
            continue
        if not PLACEHOLDER.fullmatch(name):
            hint = "use one lowercase name like {a}, or {_} to match without keeping it"
            raise _error(line, f'The pattern "{pattern}" has {{{name}}}; {hint}')
        if name in RESERVED or name in NUMBER_WORDS:
            reason = f"'{name}' is a reserved word and cannot be a name"
            raise _error(line, f'{{{name}}} in the pattern "{pattern}": {reason}')
        if name in seen:
            raise _error(line, f'The pattern "{pattern}" uses {{{name}}} twice; give each piece its own name')
        seen.add(name)


def _captures(cond: ast.Expr) -> list[str]:
    """Names an `If … matches "PAT":` binds: a Matches condition, alone or in an `and` chain."""
    if isinstance(cond, ast.Matches):
        return _pattern_names(cond.names)
    if isinstance(cond, ast.BinOp) and cond.op == "and":
        return _captures(cond.left) + _captures(cond.right)
    return []


class _Checker:
    def __init__(self, program: ast.Program, reserved: frozenset[str]) -> None:
        self.program = program
        self.reserved = reserved
        self.kinds: dict[tuple[str, str], ast.Kind] = {}
        self.python_names: dict[tuple[str, str], str] = {}
        self.shared_names: list[str] = []
        self.maybe_shared: set[str] = set()  # shared-setup names bound only inside a loop or an `If`
        self.recipes = {recipe.name: recipe for recipe in program.recipes}
        self.calls: dict[str, list[str]] = {}  # function scope -> recipes it calls directly, first call first
        self.frames: list[_Frame] = []
        self._line = 0  # line of the statement being checked (for errors raised while binding)
        self.recipe_python_names = {name: python_name(name, reserved) for name in self.recipes}
        self.recipe_of_python_name = {py: name for name, py in self.recipe_python_names.items()}
        self.shared_reads: dict[str, set[str]] = {}  # recipe name -> shared names its body reads
        self.shared_calls: list[tuple[ast.Call, frozenset[str]]] = []  # calls in parse() + names bound then
        self.bind_lines: dict[tuple[str, str], int] = {}  # first line that binds each (scope, name)
        self.searches: list[tuple[str, ast.Search]] = []  # (function scope, search), for name hygiene
        self.state_loops: list[tuple[str, ast.Stmt]] = []  # (function scope, fixpoint/cycle skip), likewise
        self.kind_history: dict[tuple[str, str], list[tuple[int, ast.Kind]]] = {}  # every binding: (line, kind)
        self.kind_uses: list[tuple[str, str, ast.Kind, int, bool]] = []  # (scope, name, kind, line, unknown ok)

    # --- driver -------------------------------------------------------------------------------------

    def run(self) -> ast.CheckedProgram:
        self._check_layout()
        shared = self._open(ast.SHARED_SCOPE, "shared")
        self._block(self.program.shared)
        self._close()
        self._settle_shared_names(shared)
        for unit in sorted([*self.program.recipes, *self.program.parts], key=lambda node: node.line):
            self.frames = [shared]
            if isinstance(unit, ast.Recipe):
                self._open(ast.recipe_scope(unit.name), "recipe")
                # A parameter starts with the kind its annotation names (`from s as a sack`), so
                # Put/Take on it work; without one it is `unknown`.
                self._line = unit.line
                for i, param in enumerate(unit.params):
                    if any(other.name == param.name for other in unit.params[:i]):
                        raise _error(unit.line, f"The recipe '{unit.name}' has two parameters called {param.name}")
                    self._bind(param.name, param.kind or UNKNOWN)
            else:
                self._open(ast.part_scope(unit.number), "part")
            self._block(unit.body)
            self._close()
        self.frames = []
        self._check_shared_calls()
        self._check_internal_names()
        checked = ast.CheckedProgram(
            program=self.program,
            kinds=self.kinds,
            python_names=self.python_names,
            recipe_calls=self._recipe_calls(),
            shared_names=self.shared_names,
            recipe_python_names=dict(self.recipe_python_names),
        )
        self._check_kind_changes(checked)
        return checked

    def _check_kind_changes(self, checked: ast.CheckedProgram) -> None:
        """A kind-dependent verb must see the kind the emitter will use: one kind per name and scope.

        The emitter writes `Put`, `Take`, `Remove`, `Count`, `Add … to … in`, two-name `For each` and
        the fixpoint snapshot from the one kind `CheckedProgram.kinds` records for the name (the kind
        at the end of the scope). If the name has another kind there, because it was made again as
        something else later in the scope or only on some paths, the Python would be wrong, so this
        is an error that names both lines.
        """
        for scope, name, used, line, unknown_ok in self.kind_uses:
            final = checked.kind(scope, name)
            if final is used or (unknown_ok and final is UNKNOWN):
                continue
            owner: str | None = scope
            while (owner, name) not in self.kind_history:
                owner = ast.parent_scope(owner)
            history = self.kind_history[(owner, name)]
            changes = [at for at, kind in history if kind is not used]
            other = next((at for at in changes if at > line), changes[-1] if changes else history[-1][0])
            what = f"a {_kind_label(final)}" if final is not UNKNOWN else "a value whose kind Gingerbread cannot tell"
            raise _error(
                line,
                f"{name} is a {_kind_label(used)} here, but line {other} makes it {what}; "
                f"a name keeps one kind in a part or recipe, so give the new {name} its own name",
            )

    def _settle_shared_names(self, shared: _Frame) -> None:
        """`parse()` returns only the names that are surely bound when it ends.

        Surely bound: bound at the top level of the setup, or on every path (each branch of an `If`
        that has an `Otherwise:`). A name first bound inside a loop body or an `If` without
        `Otherwise:` may be unbound, so returning it could raise UnboundLocalError; it stays out of
        the shared names, and a part or recipe that reads it gets an error (see `_ref`).
        """
        self.maybe_shared = {name for name in self.shared_names if name not in shared.sure}
        self.shared_names = [name for name in self.shared_names if name in shared.sure]

    def _check_layout(self) -> None:
        """Shared setup comes before the parts; one unwrap; each part and recipe name appears once."""
        if self.program.parts:
            first_part = min(part.line for part in self.program.parts)
            for stmt in self.program.shared:
                if not isinstance(stmt, ast.Note) and stmt.line > first_part:
                    raise _error(stmt.line, "Shared setup must come before 'Part one:'; move this sentence up")
        unwraps = [stmt for stmt in self.program.shared if isinstance(stmt, ast.Unwrap)]
        if len(unwraps) > 1:
            raise _error(unwraps[1].line, "The gifts can only be unwrapped once")
        parts: set[int] = set()
        for part in self.program.parts:
            if part.number in parts:
                raise _error(part.line, f"Part {part.number} appears twice")
            parts.add(part.number)
        recipes: dict[str, str] = {}  # Python name -> recipe name
        for recipe in self.program.recipes:
            py = python_name(recipe.name, self.reserved)
            if recipe.name in recipes.values():
                raise _error(recipe.line, f"There is already a recipe called '{recipe.name}'")
            if py in recipes:
                raise _error(recipe.line, f"'{recipe.name}' is too close to the recipe '{recipes[py]}'; rename one")
            recipes[py] = recipe.name

    def _check_shared_calls(self) -> None:
        """A recipe called in the shared setup may only read shared names that exist at that point.

        The nested `def` reads the names of `parse()` when it runs, so a name made later in the shared
        setup would raise NameError. In a part every shared name is unpacked before any code runs.
        """
        for call, bound in self.shared_calls:
            for name in self._nesting_order([call.recipe]):
                missing = sorted(self.shared_reads.get(name, set()) - bound)
                if missing:
                    raise _error(
                        call.line,
                        f"The recipe '{name}' reads {missing[0]}, which the shared setup only makes later; "
                        f"move this sentence below the one that makes {missing[0]}",
                    )

    def _check_internal_names(self) -> None:
        """No user name may equal an internal name of a search (`heat_best`, …) or of a fixpoint or
        cycle-skip loop (`grid_before`, `grid_seen`, …) in the same function, and a search and such a
        loop may not share one.

        The function's names are its own, those of its searches' nested functions, the shared names
        it unpacks (or reads through a closure) and the recipe names.
        """
        owners: list[tuple[str, str, int, dict[str, str]]] = []  # (function, owner text, line, internals)
        for function, search in self.searches:
            prefix = self.python_names[(function, search.name)]
            internals = {f"{prefix}_{suffix}": suffix for suffix in SEARCH_INTERNALS}
            owners.append((function, f"the search {search.name}", search.line, internals))
        for function, loop in self.state_loops:
            prefix = python_name(loop.name, self.reserved)
            suffixes = FIXPOINT_INTERNALS if isinstance(loop, ast.RepeatUntilStable) else CYCLE_INTERNALS
            internals = {f"{prefix}_{suffix}": suffix for suffix in suffixes}
            owners.append((function, f"the loop over the states of {loop.name}", loop.line, internals))
        for k, (function, owner, line, internals) in enumerate(owners):
            for other_function, other, _, other_internals in owners[:k]:
                shared = sorted(set(internals) & set(other_internals))
                if other_function == function and other != owner and shared:
                    raise _error(line, f"{owner} and {other} would both use {shared[0]} inside; rename one")
            users: list[tuple[str, str, int]] = []  # (raw name, Python name, line)
            for (scope, name), py in self.python_names.items():
                if scope == function or scope.startswith(function + "/search:"):
                    users.append((name, py, self.bind_lines.get((scope, name), line)))
                elif scope == ast.SHARED_SCOPE and function != ast.SHARED_SCOPE and name in self.shared_names:
                    users.append((name, py, self.bind_lines.get((scope, name), line)))
            for recipe in self.program.recipes:
                users.append((recipe.name, self.recipe_python_names[recipe.name], recipe.line))
            for name, py, user_line in users:
                if py in internals:
                    message = f"{name} would clash with {py}, which {owner} uses inside; pick another name"
                    raise _error(user_line, message)

    def _recipe_calls(self) -> dict[str, list[str]]:
        """Per function scope (shared, parts): every recipe it nests, transitively, callees first."""
        return {
            scope: self._nesting_order(direct)
            for scope, direct in self.calls.items()
            if not scope.startswith("recipe:")
        }

    def _nesting_order(self, roots: list[str]) -> list[str]:
        """Strongly connected components (Tarjan) in callee-first order; source order inside each."""
        position = {recipe.name: i for i, recipe in enumerate(self.program.recipes)}

        def callees(name: str) -> list[str]:
            return sorted(set(self.calls.get(ast.recipe_scope(name), [])), key=position.__getitem__)

        reachable, todo = set(), list(roots)
        while todo:
            name = todo.pop()
            if name not in reachable:
                reachable.add(name)
                todo.extend(callees(name))

        order: list[str] = []
        index: dict[str, int] = {}
        low: dict[str, int] = {}
        stack: list[str] = []

        def visit(name: str) -> None:
            index[name] = low[name] = len(index)
            stack.append(name)
            for callee in callees(name):
                if callee not in index:
                    visit(callee)
                    low[name] = min(low[name], low[callee])
                elif callee in stack:
                    low[name] = min(low[name], index[callee])
            if low[name] == index[name]:
                component = []
                while not component or component[-1] != name:
                    component.append(stack.pop())
                order.extend(sorted(component, key=position.__getitem__))

        for name in sorted(reachable, key=position.__getitem__):
            if name not in index:
                visit(name)
        return order

    # --- scopes and names ---------------------------------------------------------------------------

    @property
    def frame(self) -> _Frame:
        return self.frames[-1]

    def _open(self, scope: str, role: str) -> _Frame:
        frame = _Frame(scope, role)
        self.frames.append(frame)
        return frame

    def _flush(self, frame: _Frame) -> None:
        for name, kind in frame.env.items():
            self.kinds[(frame.scope, name)] = kind

    def _close(self) -> None:
        self._flush(self.frames.pop())

    def _function_scope(self) -> str:
        """The scope whose Python function the current code ends up in (a search nests in its parent)."""
        return next(frame.scope for frame in reversed(self.frames) if frame.role != "search")

    def _lookup(self, name: str) -> tuple[int, ast.Kind] | None:
        """(frame index, current kind) of the innermost frame that binds `name`."""
        for i in range(len(self.frames) - 1, -1, -1):
            if name in self.frames[i].env:
                return i, self.frames[i].env[name]
        return None

    def _bind(self, name: str, kind: ast.Kind, export: bool = True, line: int | None = None) -> None:
        """Bind `name` in the current scope with `kind` (no checks)."""
        frame = self.frame
        key = (frame.scope, name)
        if key not in self.python_names:
            py = python_name(name, self.reserved)
            if py in self.recipe_of_python_name:
                recipe = self.recipe_of_python_name[py]
                message = f"{name} is already the name of the recipe '{recipe}'; pick another name"
                raise _error(line or self._line, message)
            self.python_names[key] = py
            self.kinds[key] = kind
            self.bind_lines[key] = line or self._line
        frame.paths.discard(name)
        frame.no_default.discard(name)
        self.kind_history.setdefault(key, []).append((line or self._line, kind))
        if export:
            frame.sure.add(name)
            if frame.role == "shared" and name not in self.shared_names:
                self.shared_names.append(name)
        frame.env[name] = kind

    def _assign(self, name: str, kind: ast.Kind, line: int, *, must_exist: bool = False, export: bool = True) -> None:
        """Bind `name` like a Python assignment in the current scope, with the scope rules checked."""
        found = self._lookup(name)
        if found is None and must_exist:
            raise _error(line, f"{name} is not known yet; use 'Let {name} be …' first")
        if found is not None and found[0] == 0 and name in self.maybe_shared:
            found = None  # parse() never returns a maybe-bound setup name, so this is a new local name
        if found is not None and found[0] != len(self.frames) - 1:
            if self.frame.role == "recipe":
                raise _error(line, f"A recipe cannot change {name}, which belongs outside it; pass it in instead")
            if self.frame.role == "search":
                raise _error(
                    line, f"A search cannot change {name}, which belongs outside it; read the result after the search"
                )
        self._bind(name, kind, export, line)

    def _ref(self, name: str, line: int) -> ast.Kind:
        """Kind of a name that is read; error if it is not bound here or in an enclosing scope."""
        found = self._lookup(name)
        if found is None:
            raise _error(line, f"I don't know {name} yet; create it first, e.g. 'Let {name} be …'")
        index, kind = found
        scope = self._function_scope()
        if index == 0 and scope != ast.SHARED_SCOPE:
            if name in self.maybe_shared:  # bound only inside a loop or `If`: parse() cannot return it
                first = self.bind_lines[(ast.SHARED_SCOPE, name)]
                raise _error(
                    line,
                    f"{name} is only made inside a loop or an If of the shared setup (line {first}), "
                    f"so it may not exist when the parts start; bind it before the loop or If, "
                    f"e.g. 'Let {name} be nothing.'",
                )
            if name not in self.shared_names:  # a loop variable of the shared setup: parse() keeps it
                raise _error(
                    line,
                    f"{name} is a loop variable of the shared setup; only names made with Let, "
                    "'is called' or a creation are shared",
                )
            if scope.startswith("recipe:"):
                self.shared_reads.setdefault(scope.removeprefix("recipe:"), set()).add(name)
        return kind

    def _known_kind(self, name: str, line: int) -> ast.Kind:
        """Kind of a name used by a kind-dependent verb (`Put`, `Take`, `Remove`, `For each A and B in`)."""
        kind = self._ref(name, line)
        if kind is UNKNOWN:
            raise _error(line, f'Tell me what {name} is, e.g. "A stocking called {name}." or "from {name} as a sack"')
        self._kind_use(name, kind, line)
        return kind

    def _kind_use(self, name: str, kind: ast.Kind, line: int, unknown_ok: bool = False) -> None:
        """Remember that the Python written here depends on `name` being `kind` (see _check_kind_changes).

        `unknown_ok`: the emitter's code for an unknown kind is right for every kind (`copy.deepcopy`).
        """
        self.kind_uses.append((self.frame.scope, name, kind, line, unknown_ok))

    @contextmanager
    def _temporary(self, names: Iterable[str]) -> Iterator[None]:
        """Generator-style variables: bound (and recorded) for one expression, invisible afterwards."""
        env = self.frame.env
        saved = {name: env.get(name) for name in names}
        for name in saved:
            self._bind(name, UNKNOWN, export=False)
        try:
            yield
        finally:
            for name, kind in saved.items():
                if kind is None:
                    env.pop(name, None)
                else:
                    env[name] = kind

    def _expr_kind(self, expr: ast.Expr) -> ast.Kind:
        """Kind of a value, inferred only from forms that say it outright."""
        match expr:
            case ast.Name(name=name):
                found = self._lookup(name)
                return found[1] if found else UNKNOWN
            case ast.List():
                return ast.Kind.LIST
            case ast.AsKind(kind=kind):
                return kind
            case ast.ReadAsFormat(format=fmt):
                return FORMAT_KINDS.get(fmt, ast.Kind.LIST)
            case ast.Copy(operand=operand):
                return self._expr_kind(operand)
            case ast.Generator(agg="list"):
                return ast.Kind.LIST
            case ast.Generator(agg="set"):
                return ast.Kind.STOCKING
            case ast.SpanRange() | ast.Overlap():
                return ast.Kind.SPAN  # the overlap may also be `nothing`
            case ast.Merged() | ast.Sorted() | ast.Reversed() | ast.PairedWith() | ast.Windows():
                return ast.Kind.LIST  # emitted as sorted(...), list(reversed(...)), list(zip(...))
            case ast.Flipped(grid=grid) | ast.Columns(grid=grid) | ast.Turned(operand=grid):
                # a new grid from a known floorplan (`turned` on anything else turns a direction)
                if self._expr_kind(grid) is ast.Kind.FLOORPLAN:
                    return ast.Kind.FLOORPLAN
        return UNKNOWN

    # --- statements ---------------------------------------------------------------------------------

    def _block(self, body: Iterable[ast.Stmt]) -> None:
        for stmt in body:
            self._line = stmt.line
            getattr(self, f"_stmt_{type(stmt).__name__}", self._stmt_generic)(stmt)

    def _stmt_generic(self, stmt: ast.Stmt) -> None:
        """Statements that bind nothing: check the referenced collection and every expression."""
        if type(stmt) in REFERENCE_FIELDS:
            self._ref(getattr(stmt, REFERENCE_FIELDS[type(stmt)]), stmt.line)
        self._child_exprs(stmt)

    def _child_exprs(self, node: ast.Node) -> None:
        for child in ast.children(node):
            if isinstance(child, ast.Expr):
                self._expr(child)

    def _stmt_Unwrap(self, stmt: ast.Unwrap) -> None:
        self._assign(stmt.name, FORMAT_KINDS.get(stmt.format, ast.Kind.LIST), stmt.line)

    def _stmt_Let(self, stmt: ast.Let | ast.Assign) -> None:
        self._expr(stmt.value)
        self._assign(stmt.name, self._expr_kind(stmt.value), stmt.line)
        if isinstance(stmt.value, ast.AsKind) and stmt.value.kind is ast.Kind.LEDGER:  # a plain `dict(…)`
            self.frame.no_default.add(stmt.name)

    _stmt_Assign = _stmt_Let

    def _stmt_Reassign(self, stmt: ast.Reassign) -> None:
        self._expr(stmt.value)
        self._assign(stmt.name, self._expr_kind(stmt.value), stmt.line, must_exist=True)

    def _stmt_Update(self, stmt: ast.Update) -> None:
        if stmt.amount is not None:
            self._expr(stmt.amount)
        if isinstance(stmt.target, ast.Name):
            found = self._lookup(stmt.target.name)
            self._assign(stmt.target.name, found[1] if found else UNKNOWN, stmt.line, must_exist=True)
        else:
            self._expr(stmt.target)

    def _stmt_Unpack(self, stmt: ast.Unpack) -> None:
        self._expr(stmt.value)
        for name in stmt.names:
            self._assign(name, UNKNOWN, stmt.line)

    def _stmt_Swap(self, stmt: ast.Swap) -> None:
        first, second = self._ref(stmt.first, stmt.line), self._ref(stmt.second, stmt.line)
        self._assign(stmt.first, second, stmt.line)
        self._assign(stmt.second, first, stmt.line)

    def _stmt_Create(self, stmt: ast.Create) -> None:
        self._child_exprs(stmt)
        kind = stmt.kind
        if stmt.priority is not None and kind is not ast.Kind.WORKSHOP:
            raise _error(stmt.line, f"'with priority' only works for a workshop, but {stmt.name} is a {kind}")
        if kind is ast.Kind.WORKSHOP and stmt.items and stmt.priority is None:
            raise _error(
                stmt.line, f"Items in the workshop {stmt.name} need a priority, e.g. '… holds X with priority 0.'"
            )
        if kind is ast.Kind.WORKSHOP and stmt.priority is not None and not stmt.items:
            raise _error(stmt.line, "'with priority' needs items: '… holds X with priority P.'")
        if kind is ast.Kind.SPAN and len(stmt.items) != 2:
            example = f"'Let {stmt.name} be the span from 1 to 5.'"
            raise _error(stmt.line, f"A span holds exactly two numbers (low and high), e.g. {example}")
        self._assign(stmt.name, kind, stmt.line)
        if kind is ast.Kind.LEDGER and stmt.default is None:
            self.frame.no_default.add(stmt.name)

    def _stmt_Put(self, stmt: ast.Put) -> None:
        self._child_exprs(stmt)
        kind = self._known_kind(stmt.target, stmt.line)
        name = stmt.target
        if stmt.priority is not None and kind is not ast.Kind.WORKSHOP:
            raise _error(stmt.line, f"'with priority' only works for a workshop, but {name} is a {kind}")
        if kind is ast.Kind.WORKSHOP and stmt.end == "front":
            hint = f"'Put X into {name} with priority P.'"
            raise _error(stmt.line, f"{name} is a workshop, which has no front; use {hint}")
        if kind is ast.Kind.WORKSHOP and stmt.priority is None:
            raise _error(stmt.line, f"{name} is a workshop; say how urgent it is: 'Put X into {name} with priority P.'")
        if kind is ast.Kind.SACK and stmt.end == "front":
            raise _error(
                stmt.line, f"{name} is a sack, which only grows at the back; use a chimney to put at the front"
            )

    def _stmt_Rotate(self, stmt: ast.Rotate | ast.Join | ast.AddRoad) -> None:
        """`Rotate g by N.`, `Join A and B in f.`, `Add a road … to r.`: each works on one kind only."""
        self._child_exprs(stmt)
        field_name, wanted, example = KIND_VERBS[type(stmt)]
        name = getattr(stmt, field_name)
        kind = self._ref(name, stmt.line)
        if kind is not wanted:
            what = "a name of unknown kind" if kind is UNKNOWN else f"a {_kind_label(kind)}"
            raise _error(
                stmt.line,
                f"This only works on a {_kind_label(wanted)}, but {name} is {what}; "
                f"make it with '{example.format(name=name)}'",
            )

    _stmt_Join = _stmt_AddRoad = _stmt_Rotate

    def _stmt_Count(self, stmt: ast.Count | ast.AddTo) -> None:
        """`Count X in t.` / `Add N to X in t.`: the emitter writes them for the name's kind.

        `Add … to … in` a ledger made without `with default` would raise KeyError for a new key.
        """
        self._child_exprs(stmt)
        kind = self._ref(stmt.target, stmt.line)
        self._kind_use(stmt.target, kind, stmt.line)
        index, _ = self._lookup(stmt.target)
        if isinstance(stmt, ast.AddTo) and kind is ast.Kind.LEDGER and stmt.target in self.frames[index].no_default:
            name = stmt.target
            raise _error(
                stmt.line,
                f"{name} is a ledger without a default, so 'Add … to … in {name}' fails for a key it does not "
                f"have yet; make it with 'A ledger called {name} with default 0.', or use a tally",
            )

    _stmt_AddTo = _stmt_Count

    def _stmt_Remove(self, stmt: ast.Remove) -> None:
        self._child_exprs(stmt)
        self._known_kind(stmt.source, stmt.line)

    def _stmt_Take(self, stmt: ast.Take) -> None:
        kind = self._known_kind(stmt.source, stmt.line)
        name = stmt.source
        if kind not in TAKE_KINDS:
            hint = "use a sack, chimney or workshop"
            raise _error(stmt.line, f"'Take' does not work on {name}, which is a {kind}; {hint}")
        if kind is ast.Kind.WORKSHOP and stmt.end != "natural":
            raise _error(
                stmt.line, f"{name} is a workshop, which has no {stmt.end}; 'Take X from {name}.' takes the most urgent"
            )
        if stmt.priority_name is not None and kind is not ast.Kind.WORKSHOP:
            hint = f"write 'Take X from {name}.'"
            raise _error(stmt.line, f"Only a workshop has priorities, but {name} is a {kind}; {hint}")
        self._assign(stmt.name, UNKNOWN, stmt.line)
        if stmt.priority_name is not None:
            self._assign(stmt.priority_name, UNKNOWN, stmt.line)

    def _stmt_ReadAs(self, stmt: ast.ReadAs) -> None:
        self._expr(stmt.source)
        _check_pattern(stmt.pattern, stmt.names, stmt.line)
        for name in _pattern_names(stmt.names):
            self._assign(name, UNKNOWN, stmt.line)

    def _stmt_ShortestWay(self, stmt: ast.ShortestWay) -> None:
        """The short form is checked as its long form (`expand_shortest_way`)."""
        self._expr(stmt.grid)
        if self._expr_kind(stmt.grid) is not ast.Kind.FLOORPLAN:
            raise _error(stmt.line, "'The shortest way through …' needs a floorplan, e.g. 'unwrapped … as a floorplan'")
        if _mentions(stmt.goal, ["place"]):
            raise _error(
                stmt.line,
                "In the short form the state is called place, so the goal cannot use a name called place; "
                "rename it, or write the full Search block",
            )
        self._stmt_Search(expand_shortest_way(stmt))

    def _stmt_Answer(self, stmt: ast.Answer) -> None:
        if self.frame.role != "part":
            raise _error(stmt.line, "Santa can only receive a star inside 'Part one:' or 'Part two:'")
        self._expr(stmt.value)

    def _stmt_Report(self, stmt: ast.Report) -> None:
        if self.frame.role == "search":
            raise _error(stmt.line, "'Report' cannot be used inside a search; report after the search")
        if self.frame.role != "recipe":
            hint = "a part ends with 'Santa receives a star for …'"
            raise _error(stmt.line, f"'Report' only works inside a recipe; {hint}")
        if stmt.value is not None:
            self._expr(stmt.value)

    def _stmt_Stop(self, stmt: ast.Stop | ast.Skip) -> None:
        if self.frame.loop_depth == 0:
            word = "Stop" if isinstance(stmt, ast.Stop) else "Skip"
            raise _error(stmt.line, f"'{word}.' only works inside a loop")

    _stmt_Skip = _stmt_Stop

    def _stmt_If(self, stmt: ast.If) -> None:
        """Each branch starts from the names before the `If`; afterwards the branches are merged.

        Pattern captures (`If row matches "{a}-{b}":`) bind inside their branch only (spec: Strings):
        a capture that was not bound before the `If` is dropped when the branch ends, so reading it
        later is the usual "I don't know NAME yet" error. A name bound before the `If` stays.
        Captures are never shared names, since `parse()` could not return a name that may be unbound.
        """
        before = dict(self.frame.env)
        before_no_default = set(self.frame.no_default)
        before_sure = set(self.frame.sure)
        no_default = set(before_no_default) if stmt.otherwise is None else set()
        outcomes = []
        sure_outcomes = []
        for branch in stmt.branches:
            self.frame.env = dict(before)
            self.frame.no_default = set(before_no_default)
            self.frame.sure = set(before_sure)
            self._expr(branch.cond)
            captures = _captures(branch.cond)
            for name in captures:
                self._assign(name, UNKNOWN, branch.line, export=False)
            self._block(branch.body)
            for name in captures:
                if name not in before:
                    self.frame.env.pop(name, None)
            outcomes.append(self.frame.env)
            sure_outcomes.append(self.frame.sure)
            no_default |= self.frame.no_default
        self.frame.env = dict(before)
        self.frame.no_default = set(before_no_default)
        self.frame.sure = set(before_sure)
        if stmt.otherwise is not None:
            self._block(stmt.otherwise.body)
            no_default |= self.frame.no_default
        outcomes.append(self.frame.env)  # without `Otherwise:` this is `before`: no branch may run
        sure_outcomes.append(self.frame.sure)
        self.frame.env = _merge(outcomes)
        self.frame.sure = set.intersection(*sure_outcomes)  # surely bound only if bound on every path
        self.frame.no_default = no_default  # a ledger has no default if some path left it without one

    # loops: their expressions are evaluated first, then the loop variables are bound in this scope

    def _loop(self, stmt: ast.Stmt, names: Iterable[str]) -> None:
        self._stmt_generic(stmt)
        for name in names:
            self._assign(name, UNKNOWN, stmt.line, export=False)
        before = dict(self.frame.env)
        before_no_default = set(self.frame.no_default)
        before_sure = set(self.frame.sure)
        self.frame.loop_depth += 1
        self._block(stmt.body)
        self.frame.loop_depth -= 1
        self.frame.env = _merge([before, self.frame.env])  # the body may run zero times
        self.frame.no_default |= before_no_default
        self.frame.sure = before_sure  # so nothing it binds is surely bound

    def _stmt_ForEach(self, stmt: ast.ForEach) -> None:
        if len(stmt.names) == 2 and stmt.index_name is None and isinstance(stmt.iterable, ast.Name):
            self._known_kind(stmt.iterable.name, stmt.line)
        self._loop(stmt, [*stmt.names, *([stmt.index_name] if stmt.index_name else [])])

    def _stmt_ForEachMatch(self, stmt: ast.ForEachMatch) -> None:
        _check_pattern(stmt.pattern, stmt.names, stmt.line)
        self._loop(stmt, _pattern_names(stmt.names))

    def _stmt_ForFromTo(self, stmt: ast.ForFromTo | ast.ForBelow | ast.ForGroups | ast.ForOrders) -> None:
        self._loop(stmt, [stmt.name])

    _stmt_ForBelow = _stmt_ForGroups = _stmt_ForOrders = _stmt_ForChoices = _stmt_ForWindows = _stmt_ForFromTo

    def _stmt_ForPairs(self, stmt: ast.ForPairs | ast.ForProduct) -> None:
        self._loop(stmt, stmt.names)

    _stmt_ForProduct = _stmt_ForPairs

    def _stmt_While(self, stmt: ast.While | ast.Repeat) -> None:
        self._loop(stmt, [])

    _stmt_Repeat = _stmt_While

    def _stmt_RepeatUntilStable(self, stmt: ast.RepeatUntilStable | ast.RepeatSkippingCycles) -> None:
        """Fixpoint and cycle skip: NAME must exist; the loop's internals are `NAME_`-prefixed."""
        kind = self._ref(stmt.name, stmt.line)
        if isinstance(stmt, ast.RepeatUntilStable):  # the snapshot is copied by kind
            self._kind_use(stmt.name, kind, stmt.line, unknown_ok=True)
        if isinstance(stmt, ast.RepeatUntilStable) and kind is ast.Kind.FAMILY:
            hint = f"repeat until the groups of {stmt.name} stop changing"
            raise _error(stmt.line, f"A family cannot be compared with its earlier self; {hint}")
        if stmt.name in self.frame.state_loops:
            message = f"This loop is already inside a loop over the states of {stmt.name}; use another name"
            raise _error(stmt.line, message)
        self.state_loops.append((self._function_scope(), stmt))
        self.frame.state_loops.append(stmt.name)
        try:
            self._loop(stmt, [])
        finally:
            self.frame.state_loops.pop()

    _stmt_RepeatSkippingCycles = _stmt_RepeatUntilStable

    def _stmt_Search(self, stmt: ast.Search) -> None:
        self._expr(stmt.space)
        for start in stmt.starts:
            for value in start.values:
                self._expr(value)
        fields = self._search_rules(stmt)
        function = self._function_scope()
        if any(scope == function and other.name == stmt.name for scope, other in self.searches):
            raise _error(stmt.line, f"There is already a search called {stmt.name} here; give this one another name")
        frame = self._open(ast.search_scope(self.frame.scope, stmt.name), "search")
        frame.fields = fields
        for name in fields:
            self._bind(name, UNKNOWN)
        fields_only = dict(frame.env)
        if stmt.next_states is not None:
            self._block(stmt.next_states.body)  # its own nested function: its names end there
            self._flush(frame)
            frame.env = dict(fields_only)
        for sub in (stmt.cost, stmt.only_where, stmt.stop_when, stmt.guess):
            if sub is not None:
                self._line = sub.line
                self._child_exprs(sub)
        self._close()
        self._line = stmt.line
        result = ast.Kind.LEDGER if stmt.goal is ast.GoalKind.EVERY_REACHABLE else UNKNOWN
        self._assign(stmt.name, result, stmt.line)
        self.searches.append((function, stmt))
        if stmt.remember_path is not None:
            self.frame.paths.add(stmt.name)

    def _search_rules(self, stmt: ast.Search) -> tuple[str, ...]:
        """The search's fields, after checking the rules of the Search block (spec: Search -> Rules)."""
        goal = stmt.goal
        space_kind = self._expr_kind(stmt.space)
        floorplan = space_kind is ast.Kind.FLOORPLAN
        fields = search_fields(stmt)
        if len(set(fields)) != len(fields):
            raise _error(stmt.state.line, "A state cannot have two fields with the same name")
        if not stmt.starts:
            raise _error(stmt.line, "A search needs at least one 'Starting from …' line")
        if stmt.next_states is None:
            if space_kind not in DEFAULT_MOVES:
                raise _error(
                    stmt.line,
                    "Tell me how to move: add 'The next states are:' with 'Go to …' lines "
                    "(only a floorplan or a map of roads has default moves)",
                )
            if len(fields) != 1:
                raise _error(
                    stmt.state.line,
                    f"A state with several fields ({_field_list(fields)}) needs 'The next states are:'; "
                    f"the default moves of a {_kind_label(space_kind)} only know one place",
                )
        count = f"{len(fields)} field{'s' if len(fields) != 1 else ''} ({_field_list(fields)})"
        for start in stmt.starts:
            if len(start.values) != len(fields):
                raise _error(
                    start.line,
                    f"The state has {count}, but 'Starting from' gives {len(start.values)} value"
                    f"{'s' if len(start.values) != 1 else ''}",
                )
        if stmt.next_states is not None:
            for node in ast.walk(stmt.next_states):
                if isinstance(node, ast.GoTo) and len(node.values) != len(fields):
                    raise _error(
                        node.line,
                        f"The state has {count}, but 'Go to' gives {len(node.values)} value"
                        f"{'s' if len(node.values) != 1 else ''}",
                    )
        if stmt.avoiding is not None:
            if not floorplan:
                raise _error(
                    stmt.avoiding.line,
                    "'Avoiding' only works when searching a floorplan; use 'Only where …' instead",
                )
            if avoiding_field(fields) is None:
                raise _error(
                    stmt.avoiding.line,
                    f"'Avoiding' looks at the field place, but the state has {_field_list(fields)}; "
                    "call one field place or use 'Only where not … shows … at …'",
                )
        if stmt.next_states is None or stmt.avoiding is not None:  # SPACE is read inside the nested functions
            hidden = _mentions(stmt.space, fields)
            if hidden is not None:
                raise _error(stmt.line, f"The field {hidden} hides the {hidden} being searched; rename the field")
        if stmt.guess is not None and not (
            goal is ast.GoalKind.CHEAPEST or (goal is ast.GoalKind.SHORTEST and stmt.cost is not None)
        ):
            raise _error(
                stmt.guess.line,
                "'Guessing by' only works for the cheapest way (or the shortest way with 'Every step costs')",
            )
        if goal not in GOAL_WAYS:
            for sub, words in ((stmt.cost, "Every step costs"), (stmt.remember_path, "Remembering the path")):
                if sub is not None:
                    raise _error(sub.line, f"'{words}' only works for the shortest or the cheapest way, not {goal}")
        if goal is ast.GoalKind.EVERY_REACHABLE and stmt.stop_when is not None:
            raise _error(
                stmt.stop_when.line, "'every reachable state' visits everything and has no goal; drop 'Stop when'"
            )
        if goal is ast.GoalKind.EVERY_WAY and stmt.stop_when is None:
            raise _error(stmt.line, "'every way' counts the ways to a goal; add 'Stop when …'")
        if stmt.remember_path is not None and stmt.stop_when is None:
            raise _error(stmt.remember_path.line, "'Remembering the path' needs a goal; add 'Stop when …'")
        return fields

    def _stmt_GoTo(self, stmt: ast.GoTo) -> None:
        if self.frame.role != "search":
            raise _error(stmt.line, "'Go to …' only belongs inside 'The next states are:' of a search")
        self._child_exprs(stmt)

    def _path_of(self, expr: ast.PathOf) -> None:
        """`the path of NAME`: NAME is a search with `Remembering the path.` in this function."""
        self._ref(expr.name, expr.line)
        index, _ = self._lookup(expr.name)
        if expr.name not in self.frames[index].paths:
            raise _error(
                expr.line,
                f"'the path of {expr.name}' needs a search called {expr.name} with 'Remembering the path.'",
            )
        if index == 0 and self._function_scope() != ast.SHARED_SCOPE:
            raise _error(
                expr.line,
                f"The path of {expr.name} is only kept in the shared setup; move the search into this part",
            )

    # --- expressions --------------------------------------------------------------------------------

    def _expr(self, expr: ast.Expr) -> None:
        match expr:
            case ast.Name(name=name):
                self._ref(name, expr.line)
            case ast.PathOf():
                self._path_of(expr)
            case ast.Generator():
                self._expr(expr.iterable)
                with self._temporary(expr.names):
                    self._expr(expr.element)
                    if expr.where is not None:
                        self._expr(expr.where)
            case ast.CountWhere() | ast.AnyAll():
                self._expr(expr.iterable)
                with self._temporary(expr.names):
                    self._expr(expr.cond)
            case ast.SmallestWhere():
                self._expr(expr.low)
                self._expr(expr.high)
                with self._temporary([expr.name]):
                    self._expr(expr.cond)
            case ast.Call():
                self._call(expr)
            case ast.Matches() | ast.EveryMatch():
                _check_pattern(expr.pattern, expr.names, expr.line)
                self._child_exprs(expr)
            case ast.Turned(way="left" | "around") if self._expr_kind(expr.operand) is ast.Kind.FLOORPLAN:
                raise _error(
                    expr.line,
                    f"A floorplan can only be turned right, not {expr.way}. "
                    "Turn it right three times to turn it left, or twice to turn it around",
                )
            case ast.BinOp(op="add", left=ast.Direction()) | ast.BinOp(op="add", right=ast.Direction()):
                raise _error(expr.line, "Use 'P moved D' to move a place; 'plus' would join the tuples")
            case ast.BinOp(op="add" | "sub" as op) if self._is_span(expr.left) or self._is_span(expr.right):
                word = "plus" if op == "add" else "minus"
                if isinstance(expr.left, ast.SpanRange):  # `the span from A to B plus N` ends early
                    hint = f"Put the end in parentheses: the span from A to (B {word} N)"
                else:
                    hint = f"Build a new span instead: the span from A to (B {word} N)"
                raise _error(expr.line, f"'{word}' does not work on a span. {hint}")
            case _:
                self._child_exprs(expr)

    def _is_span(self, expr: ast.Expr) -> bool:
        """A span operand: `the span from A to B` itself, or anything whose kind is span."""
        return self._expr_kind(expr) is ast.Kind.SPAN

    def _call(self, call: ast.Call) -> None:
        recipe = self.recipes.get(call.recipe)
        if recipe is None:
            raise _error(call.line, f"I don't know a recipe called '{call.recipe}'")
        if len(call.args) != len(recipe.params):
            raise _error(call.line, f"'{call.recipe}' needs {len(recipe.params)} values, but got {len(call.args)}")
        scope = self._function_scope()
        callees = self.calls.setdefault(scope, [])
        if call.recipe not in callees:
            callees.append(call.recipe)
        if scope == ast.SHARED_SCOPE:
            self.shared_calls.append((call, frozenset(self.frames[0].env)))
        for arg in call.args:
            self._expr(arg)
