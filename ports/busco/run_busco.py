"""Start BUSCO with the programs that are shipped next to it. Takes the same options as `busco`."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = ".exe" if os.name == "nt" else ""
TOOLS = {
    "hmmsearch": "hmmsearch",
    "miniprot_index": "miniprot",
    "miniprot_align": "miniprot",
    "miniprot": "miniprot",
    "metaeuk": "metaeuk",
    "prodigal": "prodigal",
    "bbtools": "bbstats",
    "augustus": "augustus",
    "etraining": "etraining",
    "makeblastdb": "makeblastdb",
    "tblastn": "tblastn",
}
if os.name != "nt":
    TOOLS["sepp"] = "run_sepp"


def engines_dir():
    return os.environ.get("BUSCO_ENGINES") or os.path.join(HERE, "bin")


def write_config(path):
    """BUSCO reads the location of every program from this file. '%' has a special meaning there."""
    folder = engines_dir().replace("%", "%%")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("[busco_run]\n")
        for tool, program in TOOLS.items():
            f.write("\n[{}]\npath = {}\ncommand = {}{}\n".format(tool, folder, program, EXE))


def data_url():
    """The first dataset server that answers; BUSCO itself would wait minutes for a silent one."""
    import urllib.request

    for url in ("https://busco-data.ezlab.org/v5/data/", "https://busco-data.s3.amazonaws.com/"):
        try:
            with urllib.request.urlopen(url + "file_versions.tsv", timeout=8) as r:
                if r.status == 200:
                    return url
        except (OSError, ValueError):
            pass
    return None


def main():
    # Text files are UTF-8 for BUSCO's own code as well.
    if not sys.flags.utf8_mode:
        import subprocess

        env = dict(os.environ, PYTHONUTF8="1")
        sys.exit(subprocess.call([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], env=env))

    import shutil
    import tempfile

    sys.path.append(os.path.join(HERE, "pylib"))
    fd, config = tempfile.mkstemp(suffix=".ini", prefix="busco_")
    os.close(fd)
    write_config(config)
    os.environ["BUSCO_CONFIG_FILE"] = config
    os.environ["BUSCO_AUGUSTUS"] = os.path.join(HERE, "augustus")
    os.environ["BLAST_USAGE_REPORT"] = "false"  # BLAST would tell NCBI about each run
    # MetaEuk runs its steps as shell scripts and needs sh.exe from the engines folder.
    os.environ["PATH"] = engines_dir() + os.pathsep + os.environ.get("PATH", "")
    os.environ["BUSCO_PYTHON"] = sys.executable
    if sys.platform == "darwin":
        # The shipped Python does not know where macOS keeps its certificates (needed for dataset downloads).
        import certifi

        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    own = []
    while "--local_dataset" in sys.argv:  # datasets that are not in the download folder, for the automatic selection
        i = sys.argv.index("--local_dataset")
        own.append(sys.argv[i + 1])
        del sys.argv[i : i + 2]
    os.environ["BUSCO_LOCAL_DATASETS"] = "|".join(own)
    if "--offline" not in sys.argv and "--download_base_url" not in sys.argv:
        url = data_url()
        if url:
            sys.argv += ["--download_base_url", url]
    if "--opt-out-run-stats" not in sys.argv:
        sys.argv.append("--opt-out-run-stats")
    from busco import run_BUSCO

    try:
        run_BUSCO.main()
        config_path = os.environ.get("AUGUSTUS_CONFIG_PATH", "")
        if os.path.basename(config_path) == "augustus_config":
            shutil.rmtree(config_path, ignore_errors=True)
    finally:
        try:
            os.remove(config)
        except OSError:
            pass


if __name__ == "__main__":
    main()
