#pragma once

#include "MurimResidentTypes.h"
#include "MurimRng.h"

/** What one person could see of the hero this time. */
struct MURIMCORE_API FMurimResidentSight
{
	double DistanceCm = 1.0e9;
	double OffDeg = 180.0; // Between the way the body faces and the hero
	bool bClear = false;   // Nothing built stands between
};

/**
 * Who looks at the hero (v0.4.0). The nearest few with a clear view look for a while, rest, and may look again. Those
 * further off carry on even while the nearer ones rest, so that a street never turns as one.
 */
class MURIMCORE_API FMurimResidentAttentionModel
{
public:
	explicit FMurimResidentAttentionModel(const FMurimResidentAttentionConfig& InConfig = {});

	void Configure(const FMurimResidentAttentionConfig& InConfig);
	/** Everybody forgets her. */
	void Reset(int32 Count, uint64 Seed);
	/** One entry for each person, always in the same order. An empty list means that there is nobody to look at. */
	void Step(double DeltaSeconds, const TArray<FMurimResidentSight>& Sights);

	bool IsLooking(int32 Index) const
	{
		return People.IsValidIndex(Index) && People[Index].State == EState::Looks;
	}
	int32 CountLooking() const;
	/** In reach and in front of the body. Ask this before spending a trace on bClear. */
	bool CouldNotice(const FMurimResidentSight& Sight) const;
	const FMurimResidentAttentionConfig& GetConfig() const
	{
		return Config;
	}

private:
	enum class EState : uint8
	{
		Free,
		Notices, // Has seen her and takes a moment
		Looks,
		Rests
	};
	struct FPerson
	{
		EState State = EState::Free;
		double LeftSec = 0.0;
		bool bNear = false; // Among the nearest last time
	};

	double Between(double Least, double Most);
	void PickNearest(const TArray<FMurimResidentSight>& Sights);
	void StepPerson(FPerson& Person, double DeltaSeconds);

	FMurimResidentAttentionConfig Config;
	TArray<FPerson> People;
	FMurimRng Rng;
};
