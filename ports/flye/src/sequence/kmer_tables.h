//This file is a part of the Flye program.
//Released under the BSD license (see LICENSE file)

//Compact hash tables for k-mer counting and indexing. Unlike a general purpose table,
//they are split into many small parts, each growing on its own by 1/3. So there
//is little empty space, and never a second copy of the whole table

#pragma once

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <stdexcept>
#include <unordered_map>
#include <vector>

#include "kmer.h"

//Dense numbering of canonical k-mers. For odd k, exactly one of the
//two strands has A or C in the middle, which makes one bit redundant
struct CompactKmer
{
	static size_t numCanonical()
	{
		const size_t k = Parameters::get().kmerSize;
		return 1ULL << (k % 2 ? 2 * k - 1 : 2 * k);
	}

	//works for any strand
	static size_t index(Kmer kmer)
	{
		const size_t k = Parameters::get().kmerSize;
		if (k % 2 == 0)
		{
			kmer.standardForm();
			return kmer.numRepr();
		}
		if ((kmer.numRepr() >> k) & 1) kmer = kmer.reverseComplement();
		const size_t repr = kmer.numRepr();
		return (repr & ((1ULL << k) - 1)) | ((repr >> (k + 1)) << k);
	}
};

namespace kmer_tables
{
	inline size_t mixBits(size_t x)
	{
		return Kmer(x).hash();
	}

	static const size_t SHARD_BITS = 10;
	inline size_t shardOf(size_t hash) {return hash >> (64 - SHARD_BITS);}
	inline size_t slotOf(size_t hash, size_t capacity)
	{
		return ((hash & 0xFFFFFFFFULL) * capacity) >> 32;
	}
	inline bool needsToGrow(size_t size, size_t capacity)
	{
		return size + 1 > capacity / 4 * 3;
	}
	inline size_t grownCapacity(size_t capacity)
	{
		return std::max(capacity + capacity / 3, (size_t)64) / 4 * 4;
	}
}

//key (33 bits) -> counter (31 bits), 8 bytes for a slot
class KmerCountTable
{
public:
	KmerCountTable(): _shards(1 << kmer_tables::SHARD_BITS) {}

	void add(size_t key)
	{
		const size_t hash = kmer_tables::mixBits(key);
		Shard& shard = _shards[kmer_tables::shardOf(hash)];
		std::lock_guard<std::mutex> lock(shard.mutex);

		if (kmer_tables::needsToGrow(shard.size, shard.slots.size())) grow(shard);
		uint64_t& slot = shard.slots[findSlot(shard.slots, key, hash)];
		if (!slot)
		{
			slot = key << COUNT_BITS;
			++shard.size;
		}
		if ((slot & MAX_COUNT) != MAX_COUNT) ++slot;
	}

	//0 if there is no such key. Not to be called together with add()
	size_t find(size_t key) const
	{
		const size_t hash = kmer_tables::mixBits(key);
		const Shard& shard = _shards[kmer_tables::shardOf(hash)];
		if (shard.slots.empty()) return 0;
		return shard.slots[findSlot(shard.slots, key, hash)] & MAX_COUNT;
	}

	template <class F>
	void forEach(F fun) const
	{
		for (const auto& shard : _shards)
		{
			for (uint64_t slot : shard.slots) if (slot) fun(size_t(slot & MAX_COUNT));
		}
	}

	size_t size() const
	{
		size_t total = 0;
		for (const auto& shard : _shards) total += shard.size;
		return total;
	}

	void clear()
	{
		for (auto& shard : _shards)
		{
			std::vector<uint64_t>().swap(shard.slots);
			shard.size = 0;
		}
	}

private:
	static const size_t COUNT_BITS = 31;
	static const uint64_t MAX_COUNT = (1ULL << COUNT_BITS) - 1;

	struct Shard
	{
		Shard(): size(0) {}
		std::mutex mutex;
		std::vector<uint64_t> slots;	//0 = empty, since counters are positive
		size_t size;
	};

	static size_t findSlot(const std::vector<uint64_t>& slots, size_t key, size_t hash)
	{
		size_t pos = kmer_tables::slotOf(hash, slots.size());
		while (slots[pos] && (slots[pos] >> COUNT_BITS) != key)
		{
			if (++pos == slots.size()) pos = 0;
		}
		return pos;
	}

	static void grow(Shard& shard)
	{
		std::vector<uint64_t> newSlots(kmer_tables::grownCapacity(shard.slots.size()), 0);
		for (uint64_t slot : shard.slots)
		{
			if (!slot) continue;
			const size_t key = slot >> COUNT_BITS;
			newSlots[findSlot(newSlots, key, kmer_tables::mixBits(key))] = slot;
		}
		shard.slots.swap(newSlots);
	}

	std::vector<Shard> _shards;
};

//k-mer -> list of positions in reads, 16 bytes for a slot and 5 bytes for a position.
//A single position is stored inside the slot. Building: addCount() for all k-mers, then
//markRepetitive(), allocatePositions(), addPosition() for the same k-mers, finalizeShard()
class KmerIndexTable
{
public:
	static const size_t NUM_SHARDS = 1 << kmer_tables::SHARD_BITS;

	//40-bit number
	struct Position
	{
		size_t get() const
		{
			uint64_t val = 0;
			std::memcpy(&val, bytes, sizeof(bytes));
			return val;
		}
		void set(size_t val)
		{
			std::memcpy(bytes, &val, sizeof(bytes));
		}
		uint8_t bytes[5];
	};
	static_assert(sizeof(Position) == 5, "Unexpected size of Position structure");

	struct ReadVector
	{
		ReadVector(): size(0), data(nullptr) {}
		ReadVector(size_t size, const Position* data): size(size), data(data) {}
		size_t size;
		const Position* data;
	};

	KmerIndexTable(): _shards(NUM_SHARDS) {}
	~KmerIndexTable() {this->clear();}
	KmerIndexTable(const KmerIndexTable&) = delete;
	void operator=(const KmerIndexTable&) = delete;

	void addCount(Kmer kmer)
	{
		const size_t hash = kmer.hash();
		Shard& shard = _shards[kmer_tables::shardOf(hash)];
		std::lock_guard<std::mutex> lock(shard.mutex);

		if (kmer_tables::needsToGrow(shard.size, shard.slots.size())) grow(shard);
		Slot& slot = shard.slots[findSlot(shard.slots, kmer.numRepr(), hash)];
		if (slot.key == EMPTY)
		{
			slot.key = kmer.numRepr();
			++shard.size;
		}
		if (slot.count() < MAX_COUNT) slot.set(slot.count() + 1, NO_POSITION);
		else ++shard.countExcess[slot.key];
	}

	template <class F>
	void forEachCount(F fun) const
	{
		for (const auto& shard : _shards)
		{
			for (const auto& slot : shard.slots)
			{
				if (slot.key != EMPTY) fun(shard.fullCount(slot));
			}
		}
	}

	//k-mers above the frequency will have no positions. Returns the sum of their counts
	size_t markRepetitive(size_t maxFrequency)
	{
		size_t total = 0;
		for (auto& shard : _shards)
		{
			for (auto& slot : shard.slots)
			{
				if (slot.key == EMPTY) continue;
				const size_t count = shard.fullCount(slot);
				if (count > maxFrequency)
				{
					total += count;
					slot.set(0, REPETITIVE);
					++shard.numRepetitive;
				}
			}
		}
		return total;
	}

	void allocatePositions()
	{
		size_t offset = MEM_CHUNK;
		for (auto& shard : _shards)
		{
			for (auto& slot : shard.slots)
			{
				if (slot.key == EMPTY || slot.count() < 2) continue;
				if (MEM_CHUNK < shard.fullCount(slot))
				{
					throw std::runtime_error("k-mer is too frequent");
				}
				if (MEM_CHUNK - offset < slot.count())
				{
					_memoryChunks.push_back(new Position[MEM_CHUNK]());
					offset = 0;
				}
				slot.set(slot.count(), (_memoryChunks.size() - 1) * MEM_CHUNK + offset);
				offset += slot.count();
			}
			std::unordered_map<uint64_t, size_t>().swap(shard.countExcess);
		}
	}

	//Until the list is full, its last element holds the number of added positions
	bool addPosition(Kmer kmer, size_t position)
	{
		const size_t hash = kmer.hash();
		Shard& shard = _shards[kmer_tables::shardOf(hash)];
		if (shard.slots.empty()) return false;
		Slot& slot = shard.slots[findSlot(shard.slots, kmer.numRepr(), hash)];
		if (slot.key == EMPTY) return false;

		std::lock_guard<std::mutex> lock(shard.mutex);
		const size_t count = slot.count();
		if (count == 0) return false;
		if (count == 1)
		{
			if (slot.value() != NO_POSITION) return false;
			slot.set(1, position);
			return true;
		}
		Position* data = this->listData(slot);
		const size_t numAdded = data[count - 1].get();
		if (numAdded >= count) return false;
		data[numAdded].set(position);
		if (numAdded + 1 < count) data[count - 1].set(numAdded + 1);
		return true;
	}

	//sorts positions, returns their number
	size_t finalizeShard(size_t shardId)
	{
		size_t total = 0;
		for (auto& slot : _shards[shardId].slots)
		{
			if (slot.key == EMPTY || slot.count() == 0) continue;
			if (slot.count() == 1)
			{
				if (slot.value() == NO_POSITION) slot.set(0, NO_POSITION);
			}
			else
			{
				//k-mers that got no positions: the first and the last ones can't be both zero
				Position* data = this->listData(slot);
				if (data[0].get() == 0 && data[slot.count() - 1].get() == 0)
				{
					slot.set(0, NO_POSITION);
				}
				else
				{
					std::sort(data, data + slot.count(),
							  [](const Position& p1, const Position& p2)
							  	{return p1.get() < p2.get();});
				}
			}
			total += slot.count();
		}
		return total;
	}

	ReadVector find(Kmer kmer) const
	{
		const Slot* slot = this->findKmer(kmer);
		if (!slot || slot->count() == 0) return ReadVector();
		if (slot->count() == 1) return ReadVector(1, reinterpret_cast<const Position*>(&slot->data));
		return ReadVector(slot->count(), this->listData(*slot));
	}

	bool isRepetitive(Kmer kmer) const
	{
		const Slot* slot = this->findKmer(kmer);
		return slot && slot->count() == 0 && slot->value() == REPETITIVE;
	}

	//without repetitive ones
	size_t size() const
	{
		size_t total = 0;
		for (const auto& shard : _shards) total += shard.size - shard.numRepetitive;
		return total;
	}

	void clear()
	{
		for (auto& shard : _shards)
		{
			std::vector<Slot>().swap(shard.slots);
			shard.countExcess.clear();
			shard.size = 0;
			shard.numRepetitive = 0;
		}
		for (auto chunk : _memoryChunks) delete[] chunk;
		std::vector<Position*>().swap(_memoryChunks);
	}

private:
	static const uint64_t EMPTY = ~0ULL;
	static const size_t VALUE_BITS = 40;
	static const uint64_t VALUE_MASK = (1ULL << VALUE_BITS) - 1;
	static const uint64_t NO_POSITION = VALUE_MASK;
	static const uint64_t REPETITIVE = VALUE_MASK - 1;
	static const size_t MAX_COUNT = (1ULL << (64 - VALUE_BITS)) - 1;
	static const size_t MEM_CHUNK = 32 * 1024 * 1024 / sizeof(Position);

	struct Slot
	{
		Slot(): key(EMPTY), data(NO_POSITION) {}
		size_t   count() const {return data >> VALUE_BITS;}
		uint64_t value() const {return data & VALUE_MASK;}
		void set(size_t count, uint64_t value) {data = ((uint64_t)count << VALUE_BITS) | value;}

		uint64_t key;
		uint64_t data;	//little-endian, so that the first 5 bytes are Position
	};

	struct Shard
	{
		Shard(): size(0), numRepetitive(0) {}

		size_t fullCount(const Slot& slot) const
		{
			if (slot.count() < MAX_COUNT) return slot.count();
			auto excess = countExcess.find(slot.key);
			return slot.count() + (excess != countExcess.end() ? excess->second : 0);
		}

		std::mutex mutex;
		std::vector<Slot> slots;
		std::unordered_map<uint64_t, size_t> countExcess;	//for counts above MAX_COUNT
		size_t size;
		size_t numRepetitive;
	};

	static size_t findSlot(const std::vector<Slot>& slots, uint64_t key, size_t hash)
	{
		size_t pos = kmer_tables::slotOf(hash, slots.size());
		while (slots[pos].key != EMPTY && slots[pos].key != key)
		{
			if (++pos == slots.size()) pos = 0;
		}
		return pos;
	}

	const Slot* findKmer(Kmer kmer) const
	{
		const size_t hash = kmer.hash();
		const Shard& shard = _shards[kmer_tables::shardOf(hash)];
		if (shard.slots.empty()) return nullptr;
		const Slot& slot = shard.slots[findSlot(shard.slots, kmer.numRepr(), hash)];
		return slot.key != EMPTY ? &slot : nullptr;
	}

	static void grow(Shard& shard)
	{
		std::vector<Slot> newSlots(kmer_tables::grownCapacity(shard.slots.size()));
		for (const auto& slot : shard.slots)
		{
			if (slot.key == EMPTY) continue;
			newSlots[findSlot(newSlots, slot.key, kmer_tables::mixBits(slot.key))] = slot;
		}
		shard.slots.swap(newSlots);
	}

	Position* listData(const Slot& slot) const
	{
		return _memoryChunks[slot.value() / MEM_CHUNK] + slot.value() % MEM_CHUNK;
	}

	std::vector<Shard> 		_shards;
	std::vector<Position*> 	_memoryChunks;
};
