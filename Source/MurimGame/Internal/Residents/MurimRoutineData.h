#pragma once

#include "CoreMinimal.h"
#include "MurimResidentRoutineTypes.h"

/** Reads where everybody spends their days from Content/Data/Population/Residents_D1.json to Residents_D6.json. */
struct MURIMGAME_API FMurimRoutineData
{
	/**
	 * False when one of the files, or Haunts.json beside them, is no good as a whole: nobody has a day then. A fault in
	 * one row leaves out that person only. Others lose just the alternatives that lead nowhere without it, and their
	 * own day only if a habit does or too few alternatives remain. Either way one warning says who and why, without a
	 * local path.
	 */
	static bool Load(TArray<FMurimResidentRoutine>& OutRoutines, const FMurimClockConfig& Clock,
	                 const FString& OverrideFolder = FString());
};
