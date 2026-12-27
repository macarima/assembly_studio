//(c) 2016 by Authors
//This file is a part of ABruijn program.
//Released under the BSD license (see LICENSE file)

#pragma once

#include <string>
#include <unordered_map>
#include <unordered_set>
#include <map>
#include <vector>
#include <iostream>
#include <cstring>

#include <cuckoohash_map.hh>

#include "kmer.h"
#include "kmer_tables.h"
#include "sequence_container.h"
#include "../common/config.h"
#include "../common/logger.h"


typedef std::map<size_t, size_t> KmerDistribution;

//Counts of canonical k-mers for k <= 17. Memory depends on the amount of reads:
//- dense: a flat table with 4 bits for each canonical k-mer (4.3 Gb for k = 17),
//  the excess over 15 is stored in a hash table;
//- sparse: a bitmap of the k-mers that were seen (1.1 Gb for k = 17),
//  the excess over 1 is stored in a hash table. Used for small read sets,
//  where k-mers seen more than once are few.
//The counts are exact and equal in both cases
class KmerCounter
{
public:
	KmerCounter(const SequenceContainer& seqContainer):
		_seqContainer(seqContainer), _outputProgress(false),
		_sparse(false), _flatCounter(nullptr), _flatLen(0),
		_numKmers(0)
	{}

	~KmerCounter()
	{
		this->clear();
	}

	KmerCounter(const KmerCounter&) = delete;
	void operator=(const KmerCounter&) = delete;

	const KmerDistribution& getKmerHist() const
	{
		return _kmerDistribution;
	}

	void   count();
	size_t getFreq(Kmer kmer) const;	//takes canonical k-mer
	size_t getKmerNum() const {return _numKmers;}
	void clear();
	void setOutputProgress(bool progress) {_outputProgress = progress;}

private:
	const SequenceContainer& 	_seqContainer;
	bool _outputProgress;
	bool _sparse;

	std::atomic<uint8_t>*	_flatCounter;
	size_t 					_flatLen;
	KmerCountTable 			_excess;
	KmerDistribution 		_kmerDistribution;

	std::atomic<size_t> 	_numKmers;
};

class VertexIndex
{
public:
	~VertexIndex()
	{
		this->clear();
	}
	VertexIndex(const SequenceContainer& seqContainer):
		_seqContainer(seqContainer), _outputProgress(false), 
		_sampleRate(1.0f), _repetitiveFrequency(0),
		_kmerCounter(seqContainer)
		//_solidMultiplier(1)
		//_flankRepeatSize(flankRepeatSize)
	{}

	VertexIndex(const VertexIndex&) = delete;
	void operator=(const VertexIndex&) = delete;

private:
	struct ReadPosition
	{
		ReadPosition(FastaRecord::Id readId = FastaRecord::ID_NONE, 
					 int32_t position = 0):
			readId(readId), position(position) {}
		FastaRecord::Id readId;
		int32_t position;
	};

	typedef KmerIndexTable::ReadVector ReadVector;

public:
	typedef std::map<size_t, size_t> KmerDistribution;

	class KmerPosIterator
	{
	public:
		KmerPosIterator(ReadVector rv, size_t index, bool revComp, 
						const SequenceContainer& seqContainer):
			rv(rv), index(index), revComp(revComp), 
			seqContainer(seqContainer), kmerSize(Parameters::get().kmerSize) 
		{}

		bool operator==(const KmerPosIterator& other) const
		{
			return index == other.index && rv.data == other.rv.data;
		}
		bool operator!=(const KmerPosIterator& other) const
		{
			return !(*this == other);
		}

		//__attribute__((always_inline))
		ReadPosition operator*() const
		{
			size_t globPos = rv.data[index].get();
			FastaRecord::Id seqId;
			int32_t position;
			int32_t seqLen;
			seqContainer.seqPosition(globPos, seqId, position, seqLen);

			if (!revComp)
			{
				return ReadPosition(seqId, position);
			}
			else
			{
				return ReadPosition(seqId.rc(), seqLen - position - kmerSize);
			}
		}

		KmerPosIterator& operator++()
		{
			++index;
			return *this;
		}
	
	private:
		ReadVector rv;
		size_t index;
		bool   revComp;
		const  SequenceContainer& seqContainer;
		size_t kmerSize;
	};

	class IterHelper
	{
	public:
		IterHelper(ReadVector rv, bool revComp, 
				   const SequenceContainer& seqContainer): 
			rv(rv), revComp(revComp), seqContainer(seqContainer) {}

		KmerPosIterator begin()
		{
			return KmerPosIterator(rv, 0, revComp, seqContainer);
		}

		KmerPosIterator end()
		{
			return KmerPosIterator(rv, rv.size, revComp, seqContainer);
		}

	private:
		ReadVector rv;
		bool revComp;
		const SequenceContainer& seqContainer;
	};

	void countKmers();
	void buildIndexUnevenCoverage(int minCoverage, float selectRate, 
								  int tandemFreq);
	void buildIndexMinimizers(int minCoverage, int wndLen);
	void clear();

	IterHelper iterKmerPosCanonical(Kmer stdKmer, bool revComp) const
	{
		return IterHelper(_kmerIndex.find(stdKmer), revComp, _seqContainer);
	}

	bool isRepetitiveCanonical(Kmer stdKmer) const
	{
		return _kmerIndex.isRepetitive(stdKmer);
	}

	void outputProgress(bool set) 
	{
		_outputProgress = set;
		_kmerCounter.setOutputProgress(set);
	}

	const KmerDistribution& getKmerHist() const
	{
		return _kmerCounter.getKmerHist();
		//return _kmerDistribution;
	}

	float getSampleRate() const {return _sampleRate;}

private:
	//void setRepeatCutoff(int minCoverage);


	struct KmerFreq
	{
		Kmer kmer;
		int32_t position;
		size_t freq;
	};
	std::vector<KmerFreq>
		yieldFrequentKmers(const FastaRecord::Id& seqId,
						   float selctRate, int tandemFreq);

	void filterFrequentKmers(int minCoverage, float rate);
	size_t finalizeIndex();

	const SequenceContainer& _seqContainer;
	//KmerDistribution 		 _kmerDistribution;
	bool    _outputProgress;
	float   _sampleRate;
	size_t  _repetitiveFrequency;
	//int32_t _solidMultiplier;

	KmerIndexTable _kmerIndex;
	KmerCounter _kmerCounter;
};
