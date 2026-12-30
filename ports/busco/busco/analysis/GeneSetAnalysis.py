# coding: utf-8
"""
GeneSetAnalysis.py

Module called for proteins mode.

Author(s): Matthew Berkeley, Mathieu Seppey, Mose Manni, Felipe Simao, Rob Waterhouse

Copyright (c) 2015-2026, Evgeny Zdobnov (ez@ezlab.org). All rights reserved.

License: Licensed under the MIT license. See LICENSE.md file.

"""

from busco.analysis.BuscoAnalysis import BuscoAnalysis, register_analysis
from busco.BuscoLogger import BuscoLogger
from busco.analysis.Analysis import ProteinAnalysis
from Bio import SeqIO

logger = BuscoLogger.get_logger(__name__)


@register_analysis("proteins")
class GeneSetAnalysis(ProteinAnalysis, BuscoAnalysis):
    """
    This class runs a BUSCO analysis on a gene set.
    """

    _mode = "proteins"

    def __init__(self):
        """
        Initialize an instance.
        """
        super().__init__()

        # Populate the shared gene_details dict (created by BuscoAnalysis.__init__)
        # with a {record_id: {"aa_seq": record}} entry for every sequence in the
        # input file.  update() preserves the existing shared reference so that
        # HMMERRunner continues to see the same object.
        if self.input_file.endswith(".gz"):
            import gzip

            handle = gzip.open(self.input_file, "rt")
        else:
            handle = open(self.input_file, "rt")

        self.gene_details.update(
            {
                record.id: {"aa_seq": record}
                for record in list(SeqIO.parse(handle, "fasta"))
            }
        )

    def cleanup(self):
        super().cleanup()

    def run_analysis(self):
        """
        This function calls all needed steps for running the analysis.
        """
        super().run_analysis()
        self.run_hmmer(self.input_file)
        self.hmmer_runner.write_buscos_to_file()
        return

    def reset(self):
        super().reset()
