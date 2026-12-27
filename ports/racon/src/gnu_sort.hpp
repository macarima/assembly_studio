/* Sorts in the same order as std::sort of GNU libstdc++, also where elements compare equal, so that the macOS version
   (libc++) stacks reads that start at the same position in the same order as on Linux and gives the same consensus.
   Quicksort with the median of three down to pieces of 16, then insertion sort; heapsort if the pieces stay large. */
#pragma once
#include <algorithm>
#include <iterator>
#include <utility>

namespace gnu {

template<typename It, typename Less>
void insert_unguarded(It last, Less less) {
    auto value = std::move(*last);
    for (It before = last - 1; less(value, *before); --before) {
        *last = std::move(*before);
        last = before;
    }
    *last = std::move(value);
}

template<typename It, typename Less>
void insertion_sort(It first, It last, Less less) {
    if (first == last) return;
    for (It i = first + 1; i != last; ++i) {
        if (less(*i, *first)) {
            auto value = std::move(*i);
            std::move_backward(first, i, i + 1);
            *first = std::move(value);
        } else {
            insert_unguarded(i, less);
        }
    }
}

template<typename It, typename Less>
void quick(It first, It last, int depth, Less less) {
    while (last - first > 16) {
        if (depth-- == 0) {
            std::make_heap(first, last, less);
            std::sort_heap(first, last, less);
            return;
        }
        It a = first + 1, b = first + (last - first) / 2, c = last - 1;
        if (less(*a, *b)) {
            std::iter_swap(first, less(*b, *c) ? b : less(*a, *c) ? c : a);
        } else {
            std::iter_swap(first, less(*a, *c) ? a : less(*b, *c) ? c : b);
        }
        It low = first + 1, high = last;
        while (true) {
            while (less(*low, *first)) ++low;
            --high;
            while (less(*first, *high)) --high;
            if (!(low < high)) break;
            std::iter_swap(low, high);
            ++low;
        }
        quick(low, last, depth, less);
        last = low;
    }
}

template<typename It, typename Less>
void sort(It first, It last, Less less) {
    if (first == last) return;
    int depth = 0;
    for (auto n = last - first; n > 1; n >>= 1) depth += 2;
    quick(first, last, depth, less);
    if (last - first > 16) {
        insertion_sort(first, first + 16, less);
        for (It i = first + 16; i != last; ++i) insert_unguarded(i, less);
    } else {
        insertion_sort(first, last, less);
    }
}

}
