#!/usr/bin/env python3
"""
build_exe.py - package the app as a standalone Windows executable.

    python build_exe.py     ->  dist/Lex Fridman Podcast Atlas.exe

The window title, taskbar entry and process name all read "Lex Fridman Podcast Atlas".
Only possible at a sane size because the embedding backend is fastembed (ONNX)
rather than PyTorch; excluding torch below keeps the build near ~60 MB instead
of ~700 MB.

Note for anyone distributing the result: an unsigned PyInstaller binary
downloaded from the internet trips SmartScreen and some antivirus heuristics.
That is expected for unsigned executables, not a sign of a problem - users who
prefer to avoid it can run run_atlas.bat instead.
"""
import os, shutil, subprocess, sys

NAME = "Lex Fridman Podcast Atlas"
HERE = os.path.dirname(os.path.abspath(__file__))

args = [
    sys.executable, "-m", "PyInstaller",
    "--name", NAME,
    "--onefile",
    "--console",
    "--clean",
    "--add-data", f"data{os.pathsep}data",
    "--add-data", f"static{os.pathsep}static",      # the page itself
    "--add-data", f"topics.json{os.pathsep}.",
    "--add-data", f"topic_centers.npy{os.pathsep}.",  # keeps topic names valid when users build a corpus
    "--collect-all", "fastembed",
    "--hidden-import", "corpus",
    "--hidden-import", "ask_lex",
    "--hidden-import", "build_graph",
    # Not needed at runtime; excluding them is what keeps the binary small.
    "--exclude-module", "torch",
    "--exclude-module", "sentence_transformers",
    "--exclude-module", "transformers",
    "--exclude-module", "matplotlib",
    "--exclude-module", "scipy",
    "--exclude-module", "spacy",
    "--exclude-module", "tkinter",
    "lex_atlas.py",
]

if __name__ == "__main__":
    print(f"building {NAME}.exe ...\n")
    exe = os.path.join(HERE, "dist", f"{NAME}.exe")
    if os.path.exists(exe):  # remove our own previous build so PyInstaller never has to ask
        os.remove(exe)
    r = subprocess.run(args, cwd=HERE)
    if r.returncode == 0 and os.path.exists(exe):
        mb = os.path.getsize(exe) / 1048576
        print(f"\nbuilt: {exe}  ({mb:.0f} MB)")
        for junk in ("build", f"{NAME}.spec"):
            p = os.path.join(HERE, junk)
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (
                os.remove(p) if os.path.exists(p) else None)
    else:
        sys.exit("build failed")
