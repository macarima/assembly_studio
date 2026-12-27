#(c) 2016 by Authors
#This file is a part of ABruijn program.
#Released under the BSD license (see LICENSE file)

"""
Quick and dirty alignment consensus
"""

from __future__ import absolute_import
from __future__ import division
import logging
from array import array
from collections import defaultdict
from itertools import groupby
from flye.six.moves import range

import multiprocessing
import traceback

from flye.polishing.alignment import shift_gaps, get_uniform_alignments
from flye.utils.sam_parser import SynchronizedSamReader, SynchonizedChunkManager
import flye.config.py_cfg as cfg
import flye.utils.fasta_parser as fp
from flye.utils.utils import process_in_parallel
from flye.six.moves import zip

logger = logging.getLogger()


class Profile(object):
    """
    Alignment statistics for each position of a contig
    """
    __slots__ = ("length", "short_insertions", "long_insertions", "matches")

    def __init__(self, length):
        self.length = length
        def zeros():
            return array("i", bytes(4 * length))
        #nucleotide -> number of reads with this insertion for each position
        self.short_insertions = defaultdict(zeros)
        #the same for longer ones: position -> inserted sequence -> number of reads
        self.long_insertions = {}
        #nucleotide (or gap) -> number of alignments for each position
        self.matches = defaultdict(zeros)


def _thread_worker(aln_reader, chunk_feeder, platform, results_queue, error_queue):
    try:
        while True:
            ctg_region = chunk_feeder.get_chunk()
            if ctg_region is None:
                break
            ctg_aln = aln_reader.get_alignments(ctg_region.ctg_id, ctg_region.start,
                                                ctg_region.end)
            ctg_id = ctg_region.ctg_id
            if len(ctg_aln) == 0:
                continue

            ctg_aln = aln_reader.trim_and_transpose(ctg_aln, ctg_region.start, ctg_region.end)
            ctg_aln, _mean_cov = get_uniform_alignments(ctg_aln)

            profile, aln_errors = _contig_profile(ctg_aln, platform)
            sequence = _flatten_profile(profile)
            results_queue.put((ctg_id, ctg_region.start, sequence, aln_errors))
            del ctg_aln, profile

    except Exception as e:
        logger.error("Thread exception")
        logger.error(traceback.format_exc())
        error_queue.put(e)


def get_consensus(alignment_path, contigs_path, contigs_info, num_proc,
                  platform):
    """
    Main function
    """

    CHUNK_SIZE = 1000000
    contigs_fasta = fp.read_sequence_dict(contigs_path)
    mp_manager = multiprocessing.Manager()
    aln_reader = SynchronizedSamReader(alignment_path, contigs_fasta, mp_manager,
                                       max_coverage=cfg.vals["max_read_coverage"],
                                       use_secondary=True)
    chunk_feeder = SynchonizedChunkManager(contigs_fasta, mp_manager, CHUNK_SIZE)

    #manager = multiprocessing.Manager()
    results_queue = mp_manager.Queue()
    error_queue = mp_manager.Queue()

    process_in_parallel(_thread_worker, (aln_reader, chunk_feeder,
                            platform, results_queue, error_queue), num_proc)

    if not error_queue.empty():
        raise error_queue.get()
    aln_reader.close()

    chunk_consensus = defaultdict(list)
    total_aln_errors = []
    while not results_queue.empty():
        ctg_id, region_start, ctg_seq, aln_errors = results_queue.get()
        total_aln_errors.extend(aln_errors)
        if len(ctg_seq) > 0:
            chunk_consensus[ctg_id].append((region_start, ctg_seq))

    out_fasta = {}
    for ctg in chunk_consensus:
        sorted_chunks = [x[1] for x in sorted(chunk_consensus[ctg], key=lambda p: p[0])]
        out_fasta[ctg] = "".join(sorted_chunks)

    mean_aln_error = sum(total_aln_errors) / (len(total_aln_errors) + 1)
    logger.info("Alignment error rate: %f", mean_aln_error)

    return out_fasta


def _contig_profile(alignment, platform):
    """
    Computes alignment profile
    """

    if not alignment:
        return None, []

    genome_len = alignment[0].trg_len

    aln_errors = [aln.err_rate for aln in alignment]
    profile = Profile(genome_len)
    matches = profile.matches

    #Different reads with the same insertion are counted, so all alignments of a read
    #should go together. This way it's enough to remember insertions of a single read
    for _qry_id, read_alignments in groupby(sorted(alignment, key=lambda a: a.qry_id),
                                            key=lambda a: a.qry_id):
        read_insertions = {}
        for aln in read_alignments:
            #after gap shifting it is possible that
            #two gaps are aligned against each other
            qry_seq = shift_gaps(aln.trg_seq, aln.qry_seq)
            trg_seq = shift_gaps(qry_seq, aln.trg_seq)

            trg_pos = aln.trg_start
            for trg_nuc, qry_nuc in zip(trg_seq, qry_seq):
                if trg_nuc == "-":
                    trg_pos -= 1
                if trg_pos >= genome_len:
                    trg_pos -= genome_len

                if trg_nuc == "-" and qry_nuc != "-":
                    ins_pos = trg_pos % genome_len
                    read_insertions[ins_pos] = read_insertions.get(ins_pos, "") + qry_nuc
                else:
                    matches[qry_nuc][trg_pos] += 1

                trg_pos += 1

        for pos, ins_str in read_insertions.items():
            if len(ins_str) == 1:
                profile.short_insertions[ins_str][pos] += 1
                continue
            ins_group = profile.long_insertions.get(pos)
            if ins_group is None:
                profile.long_insertions[pos] = {ins_str: 1}
            else:
                ins_group[ins_str] = ins_group.get(ins_str, 0) + 1

    return profile, aln_errors


def _flatten_profile(profile):
    if profile is None:
        return ""

    growing_seq = []
    symbols = sorted(profile.matches)
    counts = [profile.matches[s] for s in symbols]
    deletions = profile.matches["-"]
    ins_symbols = sorted(profile.short_insertions)
    ins_counts = [profile.short_insertions[s] for s in ins_symbols]

    for pos, pos_matches in enumerate(zip(*counts)):
        match_and_del_num = sum(pos_matches)
        del_num = deletions[pos]
        num_ins = 0
        for ins in ins_counts:
            num_ins += ins[pos]
        long_group = profile.long_insertions.get(pos)
        if long_group:
            num_ins += sum(long_group.values())

        #the first one, if there are many
        max_match = symbols[pos_matches.index(max(pos_matches))]
        is_deletion = (match_and_del_num == 0 or max_match == "-" or
                       del_num > match_and_del_num // 3)
        is_insertion = num_ins > match_and_del_num // 3

        if not is_deletion:
            growing_seq.append(max_match)
        if is_insertion:
            ins_group = dict(long_group) if long_group else {}
            ins_group.update((s, ins[pos]) for s, ins in zip(ins_symbols, ins_counts) if ins[pos])
            growing_seq.append(max(sorted(ins_group), key=ins_group.get))

    return "".join(growing_seq)
