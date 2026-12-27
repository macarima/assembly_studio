#ifndef STATS_H
#define STATS_H

#include <cstdint>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include <vector>
#include <map>
#include "read.h"
#include "options.h"

using namespace std;

class Stats{
public:
    // this @guessedCycles parameter should be calculated using the first several records
    Stats(Options* opt, bool isRead2 = false, int guessedCycles = 0, int bufferMargin = 1024);
    ~Stats();
    int getCycles();
    int64_t getReads();
    int64_t getBases();
    int64_t getQ20();
    int64_t getQ30();
    int64_t getQ40();
    int64_t getGCNumber();
    int64_t* getQualHist();
    // by default the qualified qual score is Q20 ('5')
    void statRead(Read* r);

    static Stats* merge(vector<Stats*>& list);
    void print();
    void summarize(bool forced = false);
    // a port of JSON report
    void reportJson(ofstream& ofs, string padding);
    // a port of HTML report
    void reportHtml(ofstream& ofs, string filteringType, string readName);
    void reportHtmlQuality(ofstream& ofs, string filteringType, string readName);
    void reportHtmlContents(ofstream& ofs, string filteringType, string readName);
    void reportHtmlKMER(ofstream& ofs, string filteringType, string readName);
    void reportHtmlORA(ofstream& ofs, string filteringType, string readName);
    bool isLongRead();
    void initOverRepSeq();
    int getMeanLength();

public:
    static string list2string(double* list, int size);
    static string list2string(double* list, int size, int64_t* coords);
    static string list2string(int64_t* list, int size);
    static int base2val(char base);

private:
    static const int CYCLE_ARRAY_COUNT = 34; // 8+8+8+8+1+1
    void setCyclePointers(int bufLen);
    void extendBuffer(int newBufLen);
    string makeKmerTD(int i, int j);
    string kmer3(int val);
    string kmer2(int val);
    void deleteOverRepSeqDist();
    bool overRepPassed(string& seq, int64_t count);

private:
    Options* mOptions;
    bool mIsRead2;
    int64_t mReads;
    int mEvaluatedSeqLen;
    /* 
    why we use 8 here?
    map A/T/C/G/N to 0~7 by their ASCII % 8:
    'A' % 8 = 1
    'T' % 8 = 4
    'C' % 8 = 3
    'G' % 8 = 7
    'N' % 8 = 6
    */
    // Single allocation for all cycle arrays (34 arrays × mBufLen longs)
    // Layout: [Q30[0..7] | Q20[0..7] | Content[0..7] | Qual[0..7] | TotalBase | TotalQual]
    int64_t *mCycleBuffer;
    int64_t *mCycleQ30Bases[8];
    int64_t *mCycleQ20Bases[8];
    int64_t *mCycleBaseContents[8];
    int64_t *mCycleBaseQual[8];
    int64_t *mCycleTotalBase;
    int64_t *mCycleTotalQual;
    int64_t *mKmer;
    int64_t mBaseQualHistogram[128];

    map<string, double*> mQualityCurves;
    map<string, double*> mContentCurves;
    map<string, int64_t> mOverRepSeq;
    map<string, int64_t*> mOverRepSeqDist;


    int mCycles;
    int mBufLen;
    int64_t mBases;
    int64_t mQ20Bases[8];
    int64_t mQ30Bases[8];
    int64_t mBaseContents[8];
    int64_t mQ20Total;
    int64_t mQ30Total;
    int64_t mQ40Total;
    bool summarized;
    int64_t mKmerMax;
    int64_t mKmerMin;
    int mKmerBufLen;
    int64_t mLengthSum;
};

#endif