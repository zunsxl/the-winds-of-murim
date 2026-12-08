#pragma once

#include "CoreTypes.h"

/**
 * Deterministic 64-bit SplitMix64 PRNG for MurimCore simulation state.
 */
class MURIMCORE_API FMurimRng
{
public:
	explicit FMurimRng(uint64 InSeed = 20260101ULL);

	void Reset(uint64 InSeed);
	uint64 GetState() const;

	uint64 NextUInt64();
	double NextDouble01();
	int32 NextIntRange(int32 MinInclusive, int32 MaxInclusive);

private:
	uint64 State = 20260101ULL;
};
