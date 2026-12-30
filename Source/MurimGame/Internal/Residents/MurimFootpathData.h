#pragma once

#include "Containers/UnrealString.h"
#include "MurimFootpaths.h"

/** Reads Content/Data/Footpaths/Index.json and its numbered pages in order. */
struct MURIMGAME_API FMurimFootpathData
{
	/** Any bad file or invalid graph leaves Out empty and produces one warning without a local path. */
	static bool Load(FMurimFootpaths& Out, const FString& OverrideFolder = FString());
};
