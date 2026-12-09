#include "MurimRng.h"

FMurimRng::FMurimRng(uint64 InSeed)
	: State(InSeed)
{
}

void FMurimRng::Reset(uint64 InSeed)
{
	State = InSeed;
}

uint64 FMurimRng::GetState() const
{
	return State;
}

uint64 FMurimRng::NextUInt64()
{
	State += 0x9E3779B97F4A7C15ULL;
	uint64 Z = State;
	Z = (Z ^ (Z >> 30)) * 0xBF58476D1CE4E5B9ULL;
	Z = (Z ^ (Z >> 27)) * 0x94D049BB133111EBULL;
	return Z ^ (Z >> 31);
}

double FMurimRng::NextDouble01()
{
	constexpr double Scale = 1.0 / 9007199254740992.0; // 2^-53
	return static_cast<double>(NextUInt64() >> 11) * Scale;
}

int32 FMurimRng::NextIntRange(int32 MinInclusive, int32 MaxInclusive)
{
	if (MaxInclusive <= MinInclusive)
	{
		return MinInclusive;
	}
	const uint64 Span = static_cast<uint64>(static_cast<int64>(MaxInclusive) - static_cast<int64>(MinInclusive) + 1);
	const uint64 Offset = NextUInt64() % Span;
	return static_cast<int32>(static_cast<int64>(MinInclusive) + static_cast<int64>(Offset));
}
