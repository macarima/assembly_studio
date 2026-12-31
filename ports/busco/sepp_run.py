"""Starts SEPP (used by BUSCO's automatic lineage selection) with the programs in the engines folder."""
import multiprocessing
import os
import sys
import tempfile

ENGINES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin')


sys.path.append(os.path.join(os.path.dirname(ENGINES), 'pylib'))


def merge(job):
    """SEPP 4.5 starts a Java program for this step; SEPP 4.6's Python version of it needs no Java."""
    import io
    import json
    import sepp_merge
    tree, subsets = sepp_merge._read_input(io.StringIO(job.stdindata))
    sepp_merge.merge(tree, subsets, job.out_file)
    # BUSCO takes the first column as the edge number, as the Java program wrote it; pplacer's own order differs
    with open(job.out_file, encoding='utf-8') as f:
        d = json.load(f)
    n = d['fields'].index('edge_num')
    for row in [d['fields']] + [row for p in d['placements'] for row in p['p']]:
        row.insert(0, row.pop(n))
    with open(job.out_file, 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)


def main():
    multiprocessing.set_start_method('fork')  # SEPP's workers rely on what the parent has already loaded
    from sepp import config, jobs
    from sepp.exhaustive import ExhaustiveAlgorithm
    jobs.MergeJsonJob.run = merge

    with tempfile.NamedTemporaryFile('w', suffix='.config', encoding='utf-8') as f:
        for tool in ('pplacer', 'hmmalign', 'hmmsearch', 'hmmbuild'):
            f.write(f'[{tool}]\npath={os.path.join(ENGINES, tool)}\n')
            if tool == 'hmmsearch':
                f.write('piped=False\nelim=10000\nfilters=True\n')
        f.write('[jsonmerger]\npath=\n[exhaustive]\nstrategy = centroid\nminsubsetsize = 20\n'
                'placementminsubsetsizefacotr = 4\nplacer = pplacer\nweight_placement_by_alignment = True\n')
        f.flush()
        config.set_main_config_path(f.name)
        ExhaustiveAlgorithm().run()


if __name__ == '__main__':
    main()
