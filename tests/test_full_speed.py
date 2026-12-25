import os
import subprocess
import sys

from vitaminchess.arena.full_speed import keep_full_speed


def test_full_speed_for_this_process_and_a_child():
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        # Windows agrees; everywhere else there is nothing to ask for
        assert keep_full_speed() == keep_full_speed(child) == (os.name == "nt")
    finally:
        child.communicate(b"\n")
