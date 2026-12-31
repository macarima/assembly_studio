// Only what nthash_kmer.hpp needs of btllib's status.hpp
#pragma once
#include <cstdlib>
#include <iostream>
#include <string>

namespace btllib {
inline void check_error(bool condition, const std::string& msg)
{
  if (condition) {
    std::cerr << "ERROR: " << msg << std::endl;
    std::exit(1);
  }
}
}
