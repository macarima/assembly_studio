// indexlr: minimizers of the sequences in a FASTA file, for ntJoin.
//
//   indexlr -k K -w W [-t THREADS] [-o OUT] FILE      (FILE may be gzipped)
//
// Gives the minimizers of "indexlr --long --pos" of btllib 1.8.0 (GPLv3), one line for each sequence:
//   name <TAB> hash:position hash:position ...
// The hash is btllib's own ntHash, and minimize() follows Indexlr::minimize(). The original reads its files through
// other programs started with fork(), which Windows does not have, so everything around it is new.
#include <btllib/nthash_kmer.hpp>

#include <atomic>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>
#include <zlib.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

struct Sequence
{
  std::string name, bases, line;
};

struct Kmer
{
  uint64_t min_hash = 0, out_hash = 0;
  size_t pos = 0;
};

// the rightmost smallest hash of every window of w k-mers; k-mers with other letters than ACGTU do not count
static void
minimize(Sequence& s, size_t k, size_t w)
{
  s.line = s.name + '\t';
  if (k > s.bases.size() || w > s.bases.size() - k + 1) {
    return;
  }
  std::vector<Kmer> buffer(w + 1);
  const Kmer* current = nullptr;
  long long before = -1;
  size_t i = 0;
  bool first = true;
  for (btllib::NtHash nh(s.bases, 2, k); nh.roll(); ++i) {
    Kmer& now = buffer[i % (w + 1)];
    now.min_hash = nh.hashes()[0];
    now.out_hash = nh.hashes()[1];
    now.pos = nh.get_pos();
    if (i + 1 < w) {
      continue;
    }
    const Kmer& left = buffer[(i + 1 - w) % (w + 1)];
    if (!current || current->pos < left.pos) {
      current = &left;
      for (size_t j = i + 1 - w; j <= i; ++j) {
        const Kmer& x = buffer[j % (w + 1)];
        if (x.min_hash <= current->min_hash) {
          current = &x;
        }
      }
    } else if (now.min_hash <= current->min_hash) {
      current = &now;
    }
    if ((long long)current->pos > before && current->min_hash != UINT64_MAX) {
      before = (long long)current->pos;
      if (!first) {
        s.line += ' ';
      }
      first = false;
      s.line += std::to_string(current->out_hash) + ':' + std::to_string(current->pos);
    }
  }
}

static void
die(const std::string& text)
{
  fprintf(stderr, "ERROR: %s\n", text.c_str());
  exit(1);
}

class Reader
{
public:
  explicit Reader(const char* path)
    : path(path)
    , f(gzopen(path, "rb"))
    , buffer(1 << 20)
  {
    if (!f) {
      die(std::string("cannot read ") + path);
    }
    gzbuffer(f, 1 << 18);
  }
  ~Reader() { gzclose(f); }

  // false: end of the file
  bool line(std::string& out)
  {
    out.clear();
    for (;;) {
      if (at == end) {
        const int n = gzread(f, buffer.data(), (unsigned)buffer.size());
        int error = Z_OK;
        gzerror(f, &error);
        if (n < 0 || (error != Z_OK && error != Z_STREAM_END)) {
          die(std::string("damaged or incomplete file: ") + path);
        }
        if (n == 0) {
          return !out.empty();
        }
        at = 0;
        end = (size_t)n;
      }
      const char* from = buffer.data() + at;
      const char* nl = (const char*)memchr(from, '\n', end - at);
      const size_t n = nl ? (size_t)(nl - from) : end - at;
      out.append(from, n);
      at += n + (nl ? 1 : 0);
      if (nl) {
        while (!out.empty() && (out.back() == '\r' || out.back() == ' ')) {
          out.pop_back();
        }
        if (out.empty()) {
          continue; // empty line
        }
        return true;
      }
    }
  }

private:
  const char* path;
  gzFile f;
  std::vector<char> buffer;
  size_t at = 0, end = 0;
};

static long
number(const char* text, long low, long high)
{
  char* end;
  const long n = strtol(text, &end, 10);
  if (*end || end == text || n < low || n > high) {
    die(std::string("not a number from ") + std::to_string(low) + " to " + std::to_string(high) + ": " + text);
  }
  return n;
}

int
main(int argc, char** argv)
{
  size_t k = 0, w = 0, threads = 1;
  const char *in = nullptr, *out = nullptr;
  for (int i = 1; i < argc; ++i) {
    const std::string a = argv[i];
    if (a.size() == 2 && a[0] == '-' && strchr("kwto", a[1]) && i + 1 < argc) {
      ++i;
      switch (a[1]) {
        case 'k': k = (size_t)number(argv[i], 4, 1000); break; // ntHash reads the bases in groups of 4
        case 'w': w = (size_t)number(argv[i], 1, 1000000); break;
        case 't': threads = (size_t)number(argv[i], 1, 1024); break;
        default: out = argv[i];
      }
    } else if (!in && a[0] != '-') {
      in = argv[i];
    } else {
      die("unknown option: " + a);
    }
  }
  if (!k || !w || !in) {
    fprintf(stderr, "usage: indexlr -k K -w W [-t THREADS] [-o OUT] FILE\n");
    return 1;
  }
  FILE* fo = stdout;
  if (out) {
    fo = fopen(out, "wb");
    if (!fo) {
      die(std::string("cannot write ") + out);
    }
  }
#ifdef _WIN32
  else {
    _setmode(_fileno(stdout), _O_BINARY);
  }
#endif

  Reader reader(in);
  std::string line;
  bool more = reader.line(line);
  if (more && line[0] != '>') {
    die(std::string("not a FASTA file: ") + in);
  }
  const size_t batch_bases = (size_t)256 << 20;
  while (more) {
    std::vector<Sequence> batch;
    size_t bases = 0;
    while (more && bases < batch_bases) {
      Sequence s;
      const size_t space = line.find_first_of(" \t");
      s.name = line.substr(1, space == std::string::npos ? space : space - 1);
      while ((more = reader.line(line)) && line[0] != '>') {
        s.bases += line;
      }
      bases += s.bases.size();
      batch.push_back(std::move(s));
    }
    std::atomic<size_t> todo{ 0 };
    std::vector<std::thread> workers;
    for (size_t t = 0; t < threads && t < batch.size(); ++t) {
      workers.emplace_back([&]() {
        for (size_t i; (i = todo++) < batch.size();) {
          minimize(batch[i], k, w);
          std::string().swap(batch[i].bases);
        }
      });
    }
    for (auto& t : workers) {
      t.join();
    }
    for (auto& s : batch) {
      s.line += '\n';
      if (fwrite(s.line.data(), 1, s.line.size(), fo) != s.line.size()) {
        die("cannot write the result. Is the disk full?");
      }
    }
  }
  if (fflush(fo) || (out && fclose(fo))) {
    die("cannot write the result. Is the disk full?");
  }
  return 0;
}
