#The on/off switches: the v2.2 heuristics, the v2.5 search heuristics (docs/heuristics.md) and "tuned", which makes the evaluation use the
#weights learned from games instead of the handwritten ones (docs/learning.md). "fitted" uses the ones fitted to Stockfish's
#scores, and wins over "tuned" when both are on. "shapes" is only for the fast engine: "fitted" plus pairs of pieces.
#A set of names goes in SearchLimits.heuristics; the command line tools take "all", "none", "default" or a list.

HEURISTICS = ("ordering", "quiescence", "tapered", "pawns", "mobility", "king_safety", "tuned", "fitted", "shapes",
              "table", "pvs", "null_move", "late_moves", "leaf_pruning")
DEFAULT_HEURISTICS = frozenset({"ordering", "quiescence", "tapered", "pawns", "table", "pvs",
                                "null_move", "late_moves", "leaf_pruning", "shapes"}) #only the ones that won their test match


'''
Turns "all", "none", "default" or a list such as "ordering" into a set of names.
A list with only minus signs starts from the default set: "-ordering" is the default without ordering.
'''
def parse_heuristics(text):
    text = text.strip()
    if text == "all":
        return frozenset(HEURISTICS)
    if text == "default":
        return DEFAULT_HEURISTICS
    if text in ("none", ""):
        return frozenset()
    names = [name.strip() for name in text.split(",") if name.strip()]
    for name in names:
        if name.removeprefix("-") not in HEURISTICS:
            raise ValueError("unknown heuristic %r, pick from %s" % (name, ", ".join(HEURISTICS)))
    added = frozenset(name for name in names if not name.startswith("-"))
    removed = frozenset(name[1:] for name in names if name.startswith("-"))
    return (added or DEFAULT_HEURISTICS) - removed


'''
Text for tables and CSV files, in a fixed order
'''
def describe_heuristics(names):
    return "+".join(name for name in HEURISTICS if name in names) or "none"
