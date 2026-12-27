//(c) 2016 by Authors
//This file is a part of ABruijn program.
//Released under the BSD license (see LICENSE file)

#include <stdexcept>
#include <iostream>
#include <unordered_set>
#include <algorithm>
#include <queue>
#include <cmath>
#include <cstdlib>

#include "../common/thread_storage.h"
#include "vertex_index.h"
#include "../common/logger.h"
#include "../common/parallel.h"
#include "../common/config.h"
#include "../common/memory_info.h"


void VertexIndex::countKmers()
{
	_kmerCounter.count();
}


void VertexIndex::buildIndexUnevenCoverage(int globalMinFreq, float selectRate,
										   int tandemFreq)
{
	//this->setRepeatCutoff(globalMinFreq);

	//_solidMultiplier = 1;

	std::vector<FastaRecord::Id> allReads;
	for (const auto& seq : _seqContainer.iterSeqs())
	{
		allReads.push_back(seq.id);
	}

	//first, count the number of k-mers that will be actually stored in the index
	if (_outputProgress) Logger::get().info() << "Filling index table (1/2)";
	std::function<void(const FastaRecord::Id&)> initializeIndex = 
	[this, globalMinFreq, selectRate, tandemFreq] (const FastaRecord::Id& readId)
	{
		if (!readId.strand()) return;

		auto topKmers = this->yieldFrequentKmers(readId, selectRate, tandemFreq);
		for (auto kmerFreq : topKmers)
		{
			kmerFreq.kmer.standardForm();

			if (kmerFreq.freq < (size_t)globalMinFreq) continue;

			_kmerIndex.addCount(kmerFreq.kmer);
		}
	};
	processInParallel(allReads, initializeIndex, 
					  Parameters::get().numThreads, _outputProgress);
	
	this->filterFrequentKmers(globalMinFreq, (float)Config::get("repeat_kmer_rate"));
	_kmerIndex.allocatePositions();

	if (_outputProgress) Logger::get().info() << "Filling index table (2/2)";
	std::function<void(const FastaRecord::Id&)> indexUpdate = 
	[this, globalMinFreq, selectRate, tandemFreq] (const FastaRecord::Id& readId)
	{
		if (!readId.strand()) return;

		auto topKmers = this->yieldFrequentKmers(readId, selectRate, tandemFreq);
		for (auto kmerFreq : topKmers)
		{
			if (kmerFreq.freq < (size_t)globalMinFreq ||
				kmerFreq.freq > _repetitiveFrequency) continue;

			KmerPosition kmerPos(kmerFreq.kmer, kmerFreq.position);
			FastaRecord::Id targetRead = readId;
			bool revCmp = kmerPos.kmer.standardForm();
			if (revCmp)
			{
				kmerPos.position = _seqContainer.seqLen(readId) - 
										kmerPos.position -
										Parameters::get().kmerSize;
				targetRead = targetRead.rc();
			}

			//does nothing if k-mer is not in the index, or is repetitive
			_kmerIndex.addPosition(kmerPos.kmer,
				_seqContainer.globalPosition(targetRead, kmerPos.position));
		}
	};
	processInParallel(allReads, indexUpdate, 
					  Parameters::get().numThreads, _outputProgress);

	_kmerCounter.clear();

	size_t totalEntries = this->finalizeIndex();
	Logger::get().debug() << "Selected k-mers: " << _kmerIndex.size();
	Logger::get().debug() << "Index size: " << totalEntries;
	Logger::get().debug() << "Mean k-mer index frequency: " 
		<< (float)totalEntries / _kmerIndex.size();
}

namespace
{
	template <class T>
	size_t getFreq(T& histIter)
		{return histIter->first;};

	template <class T>
	size_t getCount(T& histIter)
		{return histIter->second;};

}

void VertexIndex::filterFrequentKmers(int minCoverage, float rate)
{
	size_t totalKmers = 0;
	size_t uniqueKmers = 0;
	_kmerIndex.forEachCount([&](size_t count)
	{
		if (count >= (size_t)minCoverage)
		{
			totalKmers += count;
			uniqueKmers += 1;
		}
	});
	float meanFrequency = (float)totalKmers / (uniqueKmers + 1);
	_repetitiveFrequency = rate * meanFrequency;
	
	size_t repetitiveKmers = _kmerIndex.markRepetitive(_repetitiveFrequency);

	float filteredRate = (float)repetitiveKmers / totalKmers;
	Logger::get().debug() << "Mean k-mer frequency: " 
						  << meanFrequency;
	Logger::get().debug() << "Repetitive k-mer frequency: " 
						  << _repetitiveFrequency;
	Logger::get().debug() << "Filtered " << repetitiveKmers 
						  << " repetitive k-mers (" <<
						  filteredRate << ")";
}

//sorts positions of each k-mer, returns the total number of positions
size_t VertexIndex::finalizeIndex()
{
	Logger::get().debug() << "Sorting k-mer index";
	std::vector<size_t> shards(KmerIndexTable::NUM_SHARDS);
	for (size_t i = 0; i < shards.size(); ++i) shards[i] = i;

	std::atomic<size_t> totalEntries(0);
	std::function<void(const size_t&)> sortShard = 
	[this, &totalEntries](const size_t& shardId)
	{
		totalEntries += _kmerIndex.finalizeShard(shardId);
	};
	processInParallel(shards, sortShard, Parameters::get().numThreads, false);
	return totalEntries;
}

std::vector<VertexIndex::KmerFreq>
	VertexIndex::yieldFrequentKmers(const FastaRecord::Id& seqId,
									float selectRate, int tandemFreq)
{
	struct FlatSlot
	{
		Kmer key;
		uint32_t count;
		uint32_t epoch;
	};
	PER_THREAD(std::vector<FlatSlot>, flatTable);
	thread_local uint32_t curEpochTls = 1;
	uint32_t& curEpoch = curEpochTls;

	const DnaSequence& seq = _seqContainer.getSeq(seqId);
	const size_t seqLen = seq.length();
	if (seqLen < Parameters::get().kmerSize) return {};
	const size_t numKmers = seqLen - Parameters::get().kmerSize + 1;

	size_t tableMask = 0;
	if (tandemFreq > 0)
	{
		size_t cap = 1024;
		while (cap < numKmers * 2) cap <<= 1;
		if (flatTable.size() < cap)
		{
			flatTable.assign(cap, FlatSlot{Kmer(0), 0, 0});
		}
		tableMask = flatTable.size() - 1;
		if (++curEpoch == 0)
		{
			for (auto& s : flatTable) s.epoch = 0;
			curEpoch = 1;
		}
	}

	std::vector<KmerFreq> topKmers;
	topKmers.reserve(numKmers);

	for (const auto& kmerPos : IterKmers(seq))
	{
		auto stdKmer = kmerPos.kmer;
		stdKmer.standardForm();
		size_t freq = _kmerCounter.getFreq(stdKmer);

		if (tandemFreq > 0)
		{
			size_t idx = stdKmer.hash() & tableMask;
			while (flatTable[idx].epoch == curEpoch && flatTable[idx].key != stdKmer)
			{
				idx = (idx + 1) & tableMask;
			}
			if (flatTable[idx].epoch != curEpoch)
			{
				flatTable[idx] = {stdKmer, 1, curEpoch};
			}
			else
			{
				++flatTable[idx].count;
			}
		}
		topKmers.push_back({kmerPos.kmer, kmerPos.position, freq});
	}

	if (topKmers.empty()) return {};
	const size_t maxKmers = std::min<size_t>(selectRate * topKmers.size(), topKmers.size() - 1);
	std::nth_element(topKmers.begin(), topKmers.begin() + maxKmers, topKmers.end(),
					 [](const KmerFreq& k1, const KmerFreq& k2)
					 {return k1.freq > k2.freq;});
	const size_t minFreq = topKmers[maxKmers].freq;

	topKmers.erase(std::remove_if(topKmers.begin(), topKmers.end(),
						[&flatTable, minFreq, tandemFreq, tableMask](KmerFreq kf)
						{
							if (kf.freq < minFreq) return true;
							if (tandemFreq > 0)
							{
								kf.kmer.standardForm();
								size_t idx = kf.kmer.hash() & tableMask;
								while (flatTable[idx].key != kf.kmer)
								{
									idx = (idx + 1) & tableMask;
								}
								return flatTable[idx].count > (uint32_t)tandemFreq;
							}
							return false;
						}),
				   topKmers.end());

	return topKmers;
}



void VertexIndex::buildIndexMinimizers(int minCoverage, int wndLen)
{
	if (_outputProgress) Logger::get().info() << "Building minimizer index";

	std::vector<FastaRecord::Id> allReads;
	size_t totalLen = 0;
	for (const auto& seq : _seqContainer.iterSeqs())
	{
		allReads.push_back(seq.id);
		if (seq.id.strand()) totalLen += seq.sequence.length();
	}

	if (_outputProgress) Logger::get().info() << "Pre-calculating index storage";
	std::function<void(const FastaRecord::Id&)> initializeIndex = 
	[this, minCoverage, wndLen] (const FastaRecord::Id& readId)
	{
		if (!readId.strand()) return;

		auto minimizers = yieldMinimizers(_seqContainer.getSeq(readId), wndLen);
		for (auto kmerPos : minimizers)
		{
			auto stdKmer = kmerPos.kmer;
			stdKmer.standardForm();
			_kmerIndex.addCount(stdKmer);
		}
	};
	processInParallel(allReads, initializeIndex, 
					  Parameters::get().numThreads, _outputProgress);

	this->filterFrequentKmers(minCoverage, (float)Config::get("repeat_kmer_rate"));
	_kmerIndex.allocatePositions();
	
	if (_outputProgress) Logger::get().info() << "Filling index";
	std::function<void(const FastaRecord::Id&)> indexUpdate = 
	[this, minCoverage, wndLen] (const FastaRecord::Id& readId)
	{
		if (!readId.strand()) return;
		auto minimizers = yieldMinimizers(_seqContainer.getSeq(readId), wndLen);
		for (auto kmerPos : minimizers)
		{
			FastaRecord::Id targetRead = readId;
			bool revCmp = kmerPos.kmer.standardForm();
			if (revCmp)
			{
				kmerPos.position = _seqContainer.seqLen(readId) - 
										kmerPos.position -
										Parameters::get().kmerSize;
				targetRead = targetRead.rc();
			}

			//does nothing if k-mer is not in the index, or is repetitive
			_kmerIndex.addPosition(kmerPos.kmer,
				_seqContainer.globalPosition(targetRead, kmerPos.position));
		}
	};
	processInParallel(allReads, indexUpdate, 
					  Parameters::get().numThreads, _outputProgress);

	size_t totalEntries = this->finalizeIndex();
	Logger::get().debug() << "Selected k-mers: " << _kmerIndex.size();
	Logger::get().debug() << "K-mer index size: " << totalEntries;
	Logger::get().debug() << "Mean k-mer frequency: " 
		<< (float)totalEntries / _kmerIndex.size();

	float minimizerRate = (float)totalLen / totalEntries;
	Logger::get().debug() << "Minimizer rate: " << minimizerRate;
	_sampleRate = minimizerRate;
}


void VertexIndex::clear()
{
	_kmerIndex.clear();
	_kmerCounter.clear();
}


void KmerCounter::count()
{
	if (Parameters::get().kmerSize > 17)
	{
		throw std::runtime_error("Can't use flat counter for k-mer size > 17");
	}

	std::vector<FastaRecord::Id> allReads;
	size_t totalLength = 0;
	for (const auto& seq : _seqContainer.iterSeqs())
	{
		if (!seq.id.strand()) continue;
		allReads.push_back(seq.id);
		totalLength += seq.sequence.length();
	}

	//At most a half of k-mers are in the excess table (12 bytes for each on average),
	//usually much less. So within this limit, sparse mode saves memory with usual data,
	//and at worst it needs less than a full table for both strands (8.6 Gb for k = 17)
	const size_t numCanonical = CompactKmer::numCanonical();
	_sparse = totalLength < numCanonical / 8;
	_flatLen = _sparse ? numCanonical / 8 : numCanonical / 2;
	_flatCounter = (std::atomic<uint8_t>*)std::calloc(_flatLen, 1);
	if (!_flatCounter) throw std::bad_alloc();
	Logger::get().debug() << "K-mer counter: " << (_sparse ? "sparse" : "dense");
 
	if (_outputProgress) Logger::get().info() << "Counting k-mers:";
	std::function<void(const FastaRecord::Id&)> readUpdate = 
	[this] (const FastaRecord::Id& readId)
	{
		size_t newKmers = 0;
		for (auto kmerPos : IterKmers(_seqContainer.getSeq(readId)))
		{
			const size_t kmerId = CompactKmer::index(kmerPos.kmer);
			if (_sparse)
			{
				const uint8_t bit = 1 << (kmerId % 8);
				if (_flatCounter[kmerId / 8].fetch_or(bit) & bit) _excess.add(kmerId);
				else ++newKmers;
				continue;
			}

			const size_t arrayPos = kmerId / 2;
			const bool highBits = kmerId % 2;
			uint8_t expected = _flatCounter[arrayPos]; 
			while (true)
			{
				uint8_t count = highBits ? (expected >> 4) : (expected & 15);
				if (count == 15)	//saturated
				{
					_excess.add(kmerId);
					break;
				}

				uint8_t updated = highBits ? (expected + 16) : (expected + 1);
				if (_flatCounter[arrayPos].compare_exchange_weak(expected, updated))
				{
					if (count == 0) ++newKmers;
					break;
				}
			}
		}
		_numKmers += newKmers;
	};
	processInParallel(allReads, readUpdate, Parameters::get().numThreads, _outputProgress);

	Logger::get().debug() << "Updating k-mer histogram";
	const size_t baseCount = _sparse ? 1 : 15;
	size_t globalSmallHist[16] = {0};
	if (_sparse)
	{
		globalSmallHist[1] = _numKmers;
	}
	else
	{
		const size_t numChunks = 256;
		std::vector<size_t> chunks(numChunks);
		for (size_t i = 0; i < numChunks; ++i) chunks[i] = i;

		std::mutex histMutex;
		const uint8_t* rawFlat = reinterpret_cast<const uint8_t*>(_flatCounter);

		std::function<void(const size_t&)> scanChunk =
		[this, rawFlat, numChunks, &histMutex, &globalSmallHist](const size_t& chunkId)
		{
			const size_t startByte = (_flatLen * chunkId) / numChunks;
			const size_t endByte = (_flatLen * (chunkId + 1)) / numChunks;
			size_t localHist[16] = {0};
			for (size_t i = startByte; i < endByte; ++i)
			{
				uint8_t byte = rawFlat[i];
				if (byte == 0) continue;
				++localHist[byte & 0xF];
				++localHist[byte >> 4];
			}

			std::lock_guard<std::mutex> lock(histMutex);
			for (int f = 1; f < 16; ++f) globalSmallHist[f] += localHist[f];
		};
		processInParallel(chunks, scanChunk, Parameters::get().numThreads, false);
	}
	_excess.forEach([&](size_t count)
	{
		--globalSmallHist[baseCount];
		_kmerDistribution[baseCount + count] += 1;
	});
	for (size_t f = 1; f < 16; ++f)
	{
		if (globalSmallHist[f] > 0) _kmerDistribution[f] += globalSmallHist[f];
	}

	Logger::get().debug() << "Hash size: " << _excess.size();
	Logger::get().debug() << "Total k-mers " << _numKmers;
}


size_t KmerCounter::getFreq(Kmer kmer) const
{
	const size_t kmerId = CompactKmer::index(kmer);
	if (_sparse)
	{
		if (!((_flatCounter[kmerId / 8] >> (kmerId % 8)) & 1)) return 0;
		return 1 + _excess.find(kmerId);
	}

	const uint8_t byte = _flatCounter[kmerId / 2];
	const size_t count = kmerId % 2 ? byte >> 4 : byte & 15;
	return count < 15 ? count : count + _excess.find(kmerId);
}

void KmerCounter::clear()
{
	_excess.clear();
	std::free((void*)_flatCounter);
	_flatCounter = nullptr;
}
