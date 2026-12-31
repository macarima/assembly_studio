# coding: utf-8
"""
_augustus_scripts.py

Python versions of the two Perl scripts of AUGUSTUS that BUSCO calls to train it, for computers without Perl.
Not part of upstream BUSCO. Each function takes the arguments of its script and writes the same files.
"""
import os
import re
import shutil
import threading


class ScriptError(Exception):
    pass


class Genome:
    """Random access to the sequences of a FASTA file, so that not each gene reads the whole genome."""

    def __init__(self, path):
        self.path = path
        self.records = {}  # name: [offset of the first base, bases, bases per line or 0, bytes per line]
        with open(path, "rb") as f:
            record, pos, short = None, 0, False
            for line in f:
                pos += len(line)
                if line.startswith(b">"):
                    name = (line[1:].split() or [b""])[0].decode("utf-8", "replace")
                    record, short = [pos, 0, None, 0], False
                    self.records[name] = record
                    continue
                if record is None:
                    continue
                n = len(line.rstrip(b"\r\n"))
                if record[2] is None:
                    record[2:] = [n, len(line)]
                elif short and n or n > record[2] or n == record[2] and len(line) != record[3] and line.endswith(b"\n"):
                    record[2] = 0  # lines of different lengths: such a record is read as a whole
                short = short or n < (record[2] or 0)
                record[1] += n

    def length(self, name):
        return self.records[name][1]

    def fetch(self, name, first, last):
        """Bases first to last, counted from 1."""
        start, length, bases, width = self.records[name]
        last = min(last, length)
        with open(self.path, "rb") as f:
            if bases:
                offset = start + (first - 1) // bases * width + (first - 1) % bases
                end = start + (last - 1) // bases * width + (last - 1) % bases + 1
                f.seek(offset)
                return re.sub(rb"[\r\n]", b"", f.read(end - offset)).decode("ascii", "replace")
            f.seek(start)
            parts, have = [], 0
            for line in f:
                if line.startswith(b">") or have >= last:
                    break
                parts.append(line.rstrip(b"\r\n"))
                have += len(parts[-1])
        return b"".join(parts)[first - 1 : last].decode("ascii", "replace")


_lock = threading.Lock()
_genome = None


def _open_genome(path):
    global _genome
    key = (path, os.path.getsize(path), os.path.getmtime(path))
    with _lock:
        if _genome is None or _genome[0] != key:
            _genome = key, Genome(path)
        return _genome[1]


def _read_gene(path):
    """-> (sequence, strand, name, {"mRNA": exons, "CDS": exons}) of a GFF file with one transcript"""
    parts, found = {}, set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            c = line.rstrip("\r\n").split("\t", 8)
            if line.startswith("#") or len(c) < 9:
                continue
            kind = "CDS" if c[2] == "CDS" else "mRNA" if c[2] == "exon" else None
            m = re.search(r'transcript_id\s"([^"]+)"', c[8])
            if kind and m:
                found.add((c[0], c[6], m.group(1)))
                parts.setdefault(kind, []).append((int(c[3]), int(c[4])))
    if len(found) != 1 or "CDS" not in parts:
        raise ScriptError("{}: expected one transcript with CDS lines, found {}".format(path, len(found)))
    return (*found.pop(), {k: sorted(v) for k, v in parts.items()})


def _feature(key, exons, strand, name):
    text = ",".join("{}..{}".format(a, b) for a, b in exons)
    if len(exons) > 1:
        text = "join({})".format(text)
    if strand == "-":
        text = "complement({})".format(text)
    rows = []
    while len(text) >= 60:
        rows.append(text[:59])
        text = text[59:]
    if text:
        rows.append(text)
    pad = "\n" + " " * 21
    return "     {:<16}{}{}/gene=\"{}\"\n".format(key, pad.join(rows), pad, name)


def _sequence(seq):
    seq = seq.translate(str.maketrans("ACGTN", "acgtn"))
    count = {b: seq.count(b) for b in "acgtn"}
    rest = len(seq) - sum(count.values())
    out = ["BASE COUNT     {a} a   {c} c  {g} g   {t} t".format(**count)]
    if count["n"]:
        out[0] += "   {} n".format(count["n"])
    if rest:
        out[0] += "   {} ?".format(rest)
    out.append("ORIGIN")
    for i in range(0, len(seq), 60):
        row = seq[i : i + 60]
        out.append("{:>9} ".format(i + 1) + " ".join(row[j : j + 10] for j in range(0, len(row), 10)))
    return "\n".join(out) + "\n//\n"


def gff2gb(args):
    """gff2gbSmallDNA.pl GFF GENOME FLANK OUTPUT: the gene and its surroundings as a GenBank record"""
    gff, fasta, flank, output = args
    flank = int(flank)
    name, strand, gene, parts = _read_gene(gff)
    genome = _open_genome(fasta)
    text = ""
    if name in genome.records:
        exons = [e for v in parts.values() for e in v]
        start, end = min(e[0] for e in exons), max(e[1] for e in exons)
        first, last = max(1, start - flank), min(genome.length(name), end + flank)
        if first < start:  # like the original, which leaves out a gene that starts at the first base
            text = "LOCUS       {}_{}-{}   {} bp  DNA\n".format(name, first, last, last - first + 1)
            text += "FEATURES             Location/Qualifiers\n     source          1..{}\n".format(last - first + 1)
            for key in ("mRNA", "CDS"):
                if key in parts:
                    text += _feature(key, [(a - first + 1, b - first + 1) for a, b in parts[key]], strand, gene)
            text += _sequence(genome.fetch(name, first, last))
    with open(output, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return ""


def new_species(args):
    """new_species.pl --species=NAME: a species folder that etraining can fill, from the generic one"""
    name = next((a.split("=", 1)[1] for a in args if a.startswith("--species=")), "")
    if not name or "--prokaryotic" in args:
        raise ScriptError("new_species: a name is needed, and only eukaryotes are supported")
    species = os.path.join(os.environ["AUGUSTUS_CONFIG_PATH"], "species")
    generic, folder = os.path.join(species, "generic"), os.path.join(species, name)
    shutil.rmtree(folder, ignore_errors=True)  # left by a run that was stopped
    os.makedirs(folder)
    with open(os.path.join(generic, "generic_parameters.cfg"), encoding="utf-8") as f, open(
        os.path.join(folder, name + "_parameters.cfg"), "w", encoding="utf-8", newline="\n"
    ) as g:
        for line in f:
            g.write(line.replace("generic", name, 1).replace("use as template for your own species", "", 1))
    for end in ("weightmatrix.txt", "metapars.cfg", "metapars.utr.cfg", "metapars.cgp.cfg"):
        shutil.copyfile(os.path.join(generic, "generic_" + end), os.path.join(folder, name + "_" + end))
    return "The necessary files for training {} have been created.\n".format(name)


SCRIPTS = {"gff2gbSmallDNA.pl": gff2gb, "new_species.pl": new_species}
