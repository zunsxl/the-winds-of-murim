#pragma once

#include "CoreMinimal.h"
#include "MurimResidentTypes.h"

/** Reads Content/Data/Residents.json by the rules of the other files, and knows where a person's assets lie. */
struct MURIMGAME_API FMurimResidentData
{
	/**
	 * False when the file as a whole is no good: nobody stands then. A fault in one row leaves out that person only.
	 * Either way one warning says who is missing and why, without a local path.
	 */
	static bool Load(FMurimResidentsConfig& OutConfig, const FString& OverrideFullPath = FString());

	/** Object paths, whether or not the assets exist. */
	static FString MeshPath(const FMurimResidentSpec& Resident);
	static FString StancePath(const FMurimResidentSpec& Resident);
	static FString WalkPath(const FMurimResidentSpec& Resident);
};
