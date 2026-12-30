#include "MurimResidentRoutineValidator.h"

namespace
{
const TCHAR* const PartNames[MurimDayParts] = {TEXT("dawn"), TEXT("morning"), TEXT("midday"), TEXT("afternoon"),
                                               TEXT("dusk"), TEXT("evening"), TEXT("night")};
constexpr int32 MostPlaces = 4;
constexpr int32 MostPlaceIdChars = 64;
constexpr int32 LeastVaryingParts = 4; // With fewer, the habit is no longer the usual place

/** Why no day can be planned by this clock, or nullptr. */
const TCHAR* FindFault(const FMurimClockConfig& Clock)
{
	if (Clock.TicksPerGameHour <= 0 || Clock.DaysPerSeason <= 0 || Clock.SeasonsPerYear <= 0)
	{
		return TEXT("the clock has an hour, season or year without length");
	}
	if (Clock.TicksPerGameDay != int64{24} * Clock.TicksPerGameHour)
	{
		return TEXT("the clock's day is not 24 of its hours long");
	}
	return nullptr;
}

/** What is wrong with the places of one part, or nullptr. */
const TCHAR* FindFault(const TArray<FString>& Places)
{
	if (Places.IsEmpty())
	{
		return TEXT("no place");
	}
	if (Places.Num() > MostPlaces)
	{
		return TEXT("more than 4 places");
	}
	for (int32 Index = 0; Index < Places.Num(); ++Index)
	{
		if (Places[Index].IsEmpty() || Places[Index].Len() > MostPlaceIdChars)
		{
			return TEXT("a place id is empty or too long");
		}
		if (Places.Find(Places[Index]) != Index)
		{
			return TEXT("a place is listed twice");
		}
	}
	return nullptr;
}
} // namespace

bool MurimResidentRoutineValidator::IsValidRoutine(const FMurimResidentRoutine& Routine, const FMurimClockConfig& Clock,
                                                   FString& OutFault)
{
	if (const TCHAR* Fault = FindFault(Clock))
	{
		OutFault = Fault;
		return false;
	}
	if (!Routine.Unreadable.IsEmpty() || Routine.ResidentId < 1)
	{
		OutFault = Routine.Unreadable.IsEmpty() ? TEXT("id") : Routine.Unreadable;
		return false;
	}
	int32 Varying = 0;
	for (int32 Part = 0; Part < MurimDayParts; ++Part)
	{
		if (const TCHAR* Fault = FindFault(Routine.Places[Part]))
		{
			OutFault = FString::Printf(TEXT("%s, %s"), PartNames[Part], Fault);
			return false;
		}
		Varying += Routine.Places[Part].Num() > 1 ? 1 : 0;
	}
	// Each day of a season changes another part or another pair of parts
	if (Varying < LeastVaryingParts || Varying * (Varying + 1) / 2 < Clock.DaysPerSeason)
	{
		OutFault = TEXT("too few parts with an alternative");
		return false;
	}
	return true;
}

FMurimConfigValidationResult
MurimResidentRoutineValidator::ValidateRoutines(TArray<FMurimResidentRoutine>& InOutRoutines,
                                                const FMurimClockConfig& Clock)
{
	FMurimConfigValidationResult Result;
	if (const TCHAR* Fault = FindFault(Clock))
	{
		Result.bValid = false;
		Result.Warnings.Add(Fault);
		InOutRoutines.Reset();
		return Result;
	}
	TArray<FMurimResidentRoutine> Good;
	TSet<int32> Known;
	for (const FMurimResidentRoutine& Routine : InOutRoutines)
	{
		FString Fault;
		if (IsValidRoutine(Routine, Clock, Fault) && !Known.Contains(Routine.ResidentId))
		{
			Known.Add(Routine.ResidentId);
			Good.Add(Routine);
			continue;
		}
		Result.Warnings.Add(FString::Printf(TEXT("%02d %s: %s"), Routine.ResidentId, *Routine.Name,
		                                    Fault.IsEmpty() ? TEXT("listed twice") : *Fault));
	}
	Good.Sort([](const FMurimResidentRoutine& A, const FMurimResidentRoutine& B)
	          { return A.ResidentId < B.ResidentId; });
	InOutRoutines = MoveTemp(Good);
	Result.bValid = !InOutRoutines.IsEmpty();
	return Result;
}
