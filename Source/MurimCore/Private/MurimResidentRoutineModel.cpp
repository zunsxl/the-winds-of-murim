#include "MurimResidentRoutineModel.h"
#include "MurimClockModel.h"
#include "MurimRng.h"

namespace
{
/** Sets of parts that change together, one bit for each part. */
using FPartSets = TArray<uint8, TInlineAllocator<MurimDayParts*(MurimDayParts - 1) / 2>>;

void Shuffle(FPartSets& Sets, FMurimRng& Rng)
{
	for (int32 Last = Sets.Num() - 1; Last > 0; --Last)
	{
		Sets.Swap(Last, Rng.NextIntRange(0, Last));
	}
}

/** Feeds each output into the next seed. Adding the numbers up would let the streams of two people overlap. */
FMurimRng SeasonRng(uint64 Seed, int32 ResidentId, int64 Season)
{
	const uint64 Person = FMurimRng(Seed).NextUInt64() ^ static_cast<uint64>(ResidentId);
	return FMurimRng(FMurimRng(Person).NextUInt64() ^ static_cast<uint64>(Season));
}

/** Deals the season's sets out from its first day, each at most once. OutRng is the day's own. */
uint8 DealChanges(const FMurimResidentRoutine& Routine, FMurimRng Rng, int32 DayInSeason, FMurimRng& OutRng)
{
	FPartSets Singles;
	FPartSets Pairs;
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		if (Routine.Places[Part].Num() < 2)
		{
			continue;
		}
		const uint8 Bit = static_cast<uint8>(1 << Part);
		for (const uint8 Other : Singles)
		{
			Pairs.Add(Bit | Other);
		}
		Singles.Add(Bit);
	}
	Shuffle(Singles, Rng);
	Shuffle(Pairs, Rng);
	uint8 Changed = 0;
	for (int32 Index = 0; Index <= DayInSeason; ++Index)
	{
		// One day in four changes one part and the others two: 1.75 of 7 stops
		const bool bWantsSingle = Rng.NextIntRange(0, 3) == 0;
		FPartSets& Sets = (bWantsSingle || Pairs.IsEmpty()) && !Singles.IsEmpty() ? Singles : Pairs;
		Changed = Sets.IsEmpty() ? 0 : Sets.Pop();
		OutRng.Reset(Rng.NextUInt64());
	}
	return Changed;
}

int64 DayOf(const FMurimClockModel& Clock)
{
	const FMurimClockConfig& Config = Clock.GetConfig();
	const int64 Season =
	    static_cast<int64>(Clock.GetYear() - 1) * Config.SeasonsPerYear + static_cast<int64>(Clock.GetSeason());
	return Season * Config.DaysPerSeason + Clock.GetDayOfSeason() - 1;
}
} // namespace

FMurimResidentDay MurimResidentRoutineModel::PlanDay(uint64 Seed, const FMurimResidentRoutine& Routine, int64 Day,
                                                     const FMurimClockConfig& Clock)
{
	// Rounds down, because the night before the very first dawn belongs to day -1
	const int64 Season = (Day < 0 ? Day - Clock.DaysPerSeason + 1 : Day) / Clock.DaysPerSeason;
	const int32 DayInSeason = static_cast<int32>(Day - Season * Clock.DaysPerSeason);
	FMurimRng Rng;
	const uint8 Changed = DealChanges(Routine, SeasonRng(Seed, Routine.ResidentId, Season), DayInSeason, Rng);
	const int32 Spread = Clock.TicksPerGameHour / 3; // 20 game minutes

	FMurimResidentDay Out;
	Out.Day = Day;
	for (int32 Index = 0; Index < MurimDayParts; ++Index)
	{
		FMurimResidentStop& Stop = Out.Stops[Index];
		Stop.Part = static_cast<EMurimDayPart>(Index);
		const int32 Early = Stop.Part == EMurimDayPart::Dawn ? 0 : Spread;
		const int32 Late = Stop.Part == EMurimDayPart::Night ? 0 : Spread;
		Stop.LeaveTick = MurimDayPartHours[Index] * Clock.TicksPerGameHour + Rng.NextIntRange(-Early, Late);
		Stop.Option = (Changed >> Index) & 1 ? Rng.NextIntRange(1, Routine.Places[Index].Num() - 1) : 0;
	}
	return Out;
}

FMurimResidentWhereabouts MurimResidentRoutineModel::Where(uint64 Seed, const FMurimResidentRoutine& Routine,
                                                           const FMurimClockModel& Clock)
{
	const FMurimClockConfig& Config = Clock.GetConfig();
	const int64 Today = DayOf(Clock);
	int32 Tick = Clock.GetTickInDay();
	FMurimResidentDay Plan = PlanDay(Seed, Routine, Today, Config);
	if (Tick < Plan.Stops[0].LeaveTick)
	{
		Plan = PlanDay(Seed, Routine, Today - 1, Config);
		Tick += Config.TicksPerGameDay;
	}
	int32 Part = MurimDayParts - 1;
	while (Part > 0 && Tick < Plan.Stops[Part].LeaveTick)
	{
		--Part;
	}
	FMurimResidentWhereabouts Out;
	Out.Day = Plan.Day;
	Out.Stop = Plan.Stops[Part];
	const TArray<FString>& Places = Routine.Places[Part];
	Out.PlaceId = Places.IsValidIndex(Out.Stop.Option) ? Places[Out.Stop.Option] : FString();
	return Out;
}
