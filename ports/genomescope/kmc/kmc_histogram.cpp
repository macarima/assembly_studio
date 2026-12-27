/* kmc_histogram DB OUT MAX: writes the k-mer histogram of a KMC database, one "count <space> number of k-mers" line per count
   from 1 to MAX, with zeros. Same result as "kmc_tools transform DB histogram OUT -cxMAX". */
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "kmc_api/kmc_file.h"

int main(int argc, char **argv)
{
	CKMCFile db;
	if (argc != 4) return 2;
	uint64_t top = strtoull(argv[3], nullptr, 10);
	if (!db.OpenForListing(argv[1])) { fprintf(stderr, "cannot read the k-mer database %s\n", argv[1]); return 1; }
	std::vector<uint64_t> n(top + 1);
	CKmerAPI kmer(db.KmerLength());
	uint32 count;
	while (db.ReadNextKmer(kmer, count))
		if (count <= top) ++n[count];
	db.Close();
	FILE *f = fopen(argv[2], "wb");
	if (!f) { fprintf(stderr, "cannot write %s\n", argv[2]); return 1; }
	for (uint64_t i = 1; i <= top; ++i) fprintf(f, "%llu %llu\n", (unsigned long long) i, (unsigned long long) n[i]);
	return fclose(f) ? 1 : 0;
}
