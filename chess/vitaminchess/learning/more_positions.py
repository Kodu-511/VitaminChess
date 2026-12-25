#More training positions for the v2.8 models: the quiet positions of the v2.3 training file, now with a Stockfish score,
#added to the v2.6 training split. Validation and test stay as they are, and no board of theirs is used.
#Run: python chess/vitaminchess/learning/more_positions.py
#A stopped run carries on where it was.
import argparse
import csv
import shutil
import sys
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.learning.dataset import DATA_DIR
from vitaminchess.learning.scored_dataset import COLUMNS, POSITION_COLUMNS, SCORED_DIR, read_rows, score_split

NODES = 5000 #a quarter of what the v2.6 positions got, for more than three times as many positions


def board_of(fen):
    return " ".join(fen.split()[:2])


'''
Writes the positions that are not in any v2.6 split yet. dataset.py splits by game in the same way, so none of them comes
from a validation or test game.
'''
def write_new_positions(source, scored, out):
    if out.exists():
        return
    used = {board_of(row["fen"]) for split in ("train", "validation", "test")
            for row in read_rows(scored / (split + "-positions.csv"))}
    held = {row["game"] for split in ("validation", "test") for row in read_rows(scored / (split + "-positions.csv"))}
    partial = out.with_suffix(".part")
    with open(partial, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(POSITION_COLUMNS)
        for row in read_rows(source):
            board = board_of(row["fen"])
            if row["game"] in held or board in used:
                continue
            used.add(board)
            writer.writerow([row["game"], row["ply"], "game", 1, row["fen"], row["result"]])
    partial.replace(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score more training positions with Stockfish.")
    parser.add_argument("--source", default=str(DATA_DIR / "train.csv"), help="quiet positions from dataset.py")
    parser.add_argument("--scored", default=str(SCORED_DIR), help="folder of scored_dataset.py")
    parser.add_argument("--out", default=str(DATA_DIR / "v2.8"), help="folder for the larger training split")
    parser.add_argument("--nodes", type=int, default=NODES)
    parser.add_argument("--jobs", type=int, default=10)
    args = parser.parse_args(argv)
    keep_full_speed()
    scored, out = Path(args.scored), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_new_positions(args.source, scored, out / "more-positions.csv")
    more = score_split("more", out, args.jobs, args.nodes)
    with open(out / "train.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        for path in (scored / "train.csv", more):
            writer.writerows(row for row in read_rows(path) if row["quiet"] == "1")
    shutil.copyfile(scored / "validation.csv", out / "validation.csv")
    print("wrote", out / "train.csv")


if __name__ == "__main__":
    main()
