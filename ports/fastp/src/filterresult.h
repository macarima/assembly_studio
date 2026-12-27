#ifndef FILTER_RESULT_H
#define FILTER_RESULT_H

#include <cstdint>
#include <iostream>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include <vector>
#include "common.h"
#include "options.h"
#include <fstream>
#include <map>

struct classcomp {
    bool operator() (const string& lhs, const string& rhs) const {
        if (lhs.length() < rhs.length())
            return true;
        else if(lhs.length() == rhs.length()) {
            return lhs < rhs;
        } else
            return false;
    }
};

using namespace std;

class FilterResult{
public:
    FilterResult(Options* opt, bool paired = false);
    ~FilterResult();
    inline int64_t* getFilterReadStats() {return mFilterReadStats;}
    void addFilterResult(int result, int readNum=1);
    static FilterResult* merge(vector<FilterResult*>& list);
    void print();
    // for single end
    void addAdapterTrimmed(string adapter, bool isR2 = false);
    // for paired end
    void addAdapterTrimmed(string adapter1, string adapter2);
    void incTrimmedAdapterRead(int count = 1);
    void addPolyXTrimmed(int base, int length);
    int64_t getTotalPolyXTrimmedReads();
    int64_t getTotalPolyXTrimmedBases();
    // a part of JSON report
    void reportJson(ofstream& ofs, string padding);
    // a part of JSON report for adapters
    void reportAdapterJson(ofstream& ofs, string padding);
    // a part of JSON report for polyX trim
    void reportPolyXTrimJson(ofstream& ofs, string padding);
    // a part of HTML report
    void reportHtml(ofstream& ofs, int64_t totalReads, int64_t totalBases);
    // a part of HTML report for adapters
    void reportAdapterHtml(ofstream& ofs, int64_t totalBases);
    void outputAdaptersJson(ofstream& ofs, map<string, int64_t, classcomp>& adapterCounts);
    int outputAdaptersHtml(ofstream& ofs, map<string, int64_t, classcomp>& adapterCounts, int64_t totalBases, int limitCount = 0);
    int getAdapterReportCount(map<string, int64_t, classcomp>& adapterCounts);
    // deal with base correction results
    int64_t* getCorrectionMatrix() {return mCorrectionMatrix;}
    int64_t getTotalCorrectedBases();
    void addCorrection(char from, char to);
    int64_t getCorrectionNum(char from, char to);
    void incCorrectedReads(int count);
    void addMergedPairs(int pairs);
    bool isLowComplexity(string& adapter);


public:
    Options* mOptions;
    bool mPaired;
    int64_t mCorrectedReads;
    int64_t mMergedPairs;
private:
    int64_t mFilterReadStats[FILTER_RESULT_TYPES];
    int64_t mTrimmedAdapterRead;
    int64_t mTrimmedAdapterBases;
    int64_t mTrimmedPolyXReads[4] = {0};
    int64_t mTrimmedPolyXBases[4] = {0};
    map<string, int64_t, classcomp> mAdapter1;
    map<string, int64_t, classcomp> mAdapter2;
    int64_t* mCorrectionMatrix;
};

#endif