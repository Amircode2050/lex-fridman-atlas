#!/usr/bin/env python3
"""
update.py - one command to build the corpus, or to add new episodes to it.

    python update.py            fetch new episodes, index them, rebuild the graph and map
    python update.py --notes    also refresh the Obsidian frontmatter and notes

The first run builds everything (about an hour, mostly unattended, resumable).
Later runs only process what is new. Restart lex_atlas.py afterwards.
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [["scrape_lex.py", "--update"], ["ask_lex.py", "build"], ["build_graph.py"], ["build_map.py"]]
NOTES = [["enrich_frontmatter.py"], ["gen_graph_notes.py"]]

if __name__ == "__main__":
    for step in STEPS + (NOTES if "--notes" in sys.argv else []):
        print(f"\n== {' '.join(step)}")
        if subprocess.run([sys.executable, os.path.join(HERE, step[0]), *step[1:]], cwd=HERE).returncode:
            sys.exit(f"\n{step[0]} failed; fix the error above and run update.py again (finished steps are skipped).")
    print("\nDone. Restart lex_atlas.py to see the new episodes.")
