/* bbstats: the part of BBTools' stats.sh that BUSCO reads (format=2, in=, n=, gc=), without Java.
 * Written for the BUSCO port; follows the counting rules of jgi.AssemblyStats2. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <ctype.h>
#include <zlib.h>

typedef struct { int64_t *a; size_t n, m; } vec_t;
static void push(vec_t *v, int64_t x)
{
	if (v->n == v->m) {
		v->m = v->m ? v->m * 2 : 1024;
		v->a = (int64_t *) realloc(v->a, v->m * sizeof(int64_t));
		if (!v->a) { fprintf(stderr, "out of memory\n"); exit(1); }
	}
	v->a[v->n++] = x;
}
static int desc(const void *a, const void *b)
{
	int64_t x = *(const int64_t *) a, y = *(const int64_t *) b;
	return x < y ? 1 : x > y ? -1 : 0;
}
static void nl(vec_t *v, int64_t total, int64_t limit, int64_t *count, int64_t *len)
{
	int64_t rem = total;
	size_t i;
	*count = *len = 0;
	for (i = 0; i < v->n; ++i) {
		rem -= v->a[i];
		if (rem < limit) { *count = i + 1; *len = v->a[i]; return; }
	}
}

int main(int argc, char **argv)
{
	const char *in = NULL, *gc = NULL;
	int maxn = 10, i;
	for (i = 1; i < argc; ++i) {
		if (!strncmp(argv[i], "in=", 3)) in = argv[i] + 3;
		else if (!strncmp(argv[i], "gc=", 3)) gc = argv[i] + 3;
		else if (!strncmp(argv[i], "n=", 2)) maxn = atoi(argv[i] + 2);
		else if (strstr(argv[i], "version")) { printf("BBMap version 40.07-compatible (bbstats)\n"); return 0; }
	}
	gzFile f = in ? gzopen(in, "rb") : NULL;
	if (!f) { fprintf(stderr, "Cannot open the input file\n"); return 1; }
	FILE *g = gc ? fopen(gc, "w") : NULL;
	if (g) fprintf(g, "#Name\tLength\tA\tC\tG\tT\tN\tIUPAC\tOther\tGC\n");
	static unsigned char num[256];
	memset(num, 7, sizeof(num));
	const char *iupac = "RYSWKMBDHV";
	for (; *iupac; ++iupac) num[(int) *iupac] = num[tolower(*iupac)] = 6;
	num['A'] = num['a'] = 0; num['C'] = num['c'] = 1; num['G'] = num['g'] = 2;
	num['T'] = num['t'] = num['U'] = num['u'] = 3; num['N'] = num['n'] = 5;
	static unsigned char buf[1 << 18];
	vec_t sc = {0}, ct = {0};
	int64_t cnt[8] = {0}, all[8] = {0}, slen = 0, clen = 0, ns = 0, nc = 0, ssum = 0, csum = 0;
	char *hdr = NULL;
	size_t hl = 0, hm = 0;
	int header = 0, n = 0;
	for (;;) {
		int p = 0;
		n = gzread(f, buf, sizeof(buf));
		if (n < 0) { int e; fprintf(stderr, "Cannot read the input: %s\n", gzerror(f, &e)); return 1; }
		for (; p <= n; ++p) {
			int end = n == 0;
			unsigned char c = end ? '>' : 0;
			if (!end) { if (p == n) break; c = buf[p]; }
			if (header && !end) {
				if (c <= '\r' && c != '\t') { header = 0; continue; }
				if (g) {
					if (hl + 2 > hm) { hm = hm ? hm * 2 : 256; hdr = (char *) realloc(hdr, hm); if (!hdr) return 1; }
					hdr[hl++] = c == '\t' ? ' ' : (char) c;
				}
				continue;
			}
			if (c == '>') {
				if (slen > 0) {
					if (clen > 0 || nc == 0) { if (clen > 0) push(&ct, clen); csum += clen; }
					push(&sc, slen);
					ssum += slen;
					if (g) {
						double acgt = (double) (cnt[0] + cnt[1] + cnt[2] + cnt[3]), t = (double) slen;
						int64_t a = cnt[0] + cnt[1] + cnt[2] + cnt[3];
						if (!a) acgt = 1;
						fprintf(g, "%.*s\t%lld\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f\t%.4f\n", (int) hl, hdr ? hdr : "", (long long) slen,
						        cnt[0] / acgt, cnt[1] / acgt, cnt[2] / acgt, cnt[3] / acgt, cnt[5] / t, cnt[6] / t, cnt[7] / t, (cnt[1] + cnt[2]) / acgt);
					}
				}
				for (i = 0; i < 8; ++i) { all[i] += cnt[i]; cnt[i] = 0; }
				slen = clen = ns = nc = 0;
				hl = 0;
				header = 1;
				if (end) break;
			} else if (c > '\r') {
				int k = num[c];
				++cnt[k]; ++slen;
				if (k != 5) { ns = 0; ++clen; }
				else if (++ns == maxn && clen > 0) { push(&ct, clen); csum += clen; clen = 0; ++nc; }
			}
		}
		if (n == 0) break;
	}
	gzclose(f);
	if (g && fclose(g) != 0) { fprintf(stderr, "Cannot write the composition file\n"); return 1; }
	int64_t sn, sl, cn, cl;
	if (sc.n) qsort(sc.a, sc.n, sizeof(int64_t), desc);
	if (ct.n) qsort(ct.a, ct.n, sizeof(int64_t), desc);
	nl(&sc, ssum, ssum - ssum / 2, &sn, &sl);
	nl(&ct, csum, csum - csum / 2, &cn, &cl);
	printf("Main genome scaffold total:         \t%lld\n", (long long) sc.n);
	printf("Main genome contig total:           \t%lld\n", (long long) ct.n);
	printf("Main genome scaffold sequence total:\t%lld\n", (long long) ssum);
	printf("Main genome contig sequence total:  \t%lld  \t%.3f%% gap\n", (long long) csum, ssum ? 100.0 * (ssum - csum) / ssum : 0.0);
	printf("Main genome scaffold N/L50:         \t%lld/%lld\n", (long long) sn, (long long) sl);
	printf("Main genome contig N/L50:           \t%lld/%lld\n", (long long) cn, (long long) cl);
	return 0;
}
