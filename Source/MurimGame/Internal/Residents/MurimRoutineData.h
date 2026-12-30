#pragma once

#include "CoreMinimal.h"
#include "MurimResidentRoutineTypes.h"

/** Reads where everybody spends their days from Content/Data/Population/Residents_D1.json to Residents_D6.json. */
struct MURIMGAME_API FMurimRoutineData
{
	/**
	 * False when the clock, one of the files or Haunts.json beside them is no good as a whole: nobody has a day then. A
	 * fault in one row leaves out that person. An entry that leads nowhere, or to somebody without a day, is dropped
	 * and the next one of that part takes its place. That costs somebody their own day only if a part has no entry left
	 * or too few parts vary. One warning says who and why as it stands in the end, without a local path.
	 */
	static bool Load(TArray<FMurimResidentRoutine>& OutRoutines, const FMurimClockConfig& Clock,
	                 const FString& OverrideFolder = FString());
};
