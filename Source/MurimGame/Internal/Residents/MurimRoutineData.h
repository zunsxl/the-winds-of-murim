#pragma once

#include "CoreMinimal.h"
#include "MurimResidentRoutineTypes.h"

/** Reads where everybody spends their days from Content/Data/Population/Residents_D1.json to Residents_D6.json. */
struct MURIMGAME_API FMurimRoutineData
{
	/**
	 * False when one of the files as a whole is no good: nobody has a day then. A fault in one row leaves out that
	 * person only, unless it is the number, which takes along those who visit them. Either way one warning says who is
	 * missing and why, without a local path.
	 */
	static bool Load(TArray<FMurimResidentRoutine>& OutRoutines, const FMurimClockConfig& Clock,
	                 const FString& OverrideFolder = FString());
};
