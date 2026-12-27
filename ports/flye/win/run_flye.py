"""Starts Flye from the folder that holds flye/ (package) and bin/ (programs), without installation."""
import os
import sys


def run():
    root = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, root)
    os.environ["PATH"] = os.path.join(root, "bin") + os.pathsep + os.environ["PATH"]
    from flye.main import main
    return main()


if __name__ == "__main__":  # worker processes import this file again
    sys.exit(run())
