#pragma once

#include "MurimCoreTypes.h"

/**
 * Shared contracts for the standing residents (v0.4.0). Distances are centimetres, times are seconds, angles are
 * degrees. Body space has X ahead, Y to the person's own right and Z up, so a positive yaw is a turn to their right.
 */

/** The angle that each full look turns an eye by, which is also as far as this person's eyes go. */
struct MURIMCORE_API FMurimResidentLookLimits
{
	double InDeg = 30.0; // Towards the nose
	double OutDeg = 30.0;
	double UpDeg = 24.0;
	double DownDeg = 27.0;
};

/** Eye centres of the bind pose as the file gives them: mesh space, facing +Y with the person's left at +X. */
struct MURIMCORE_API FMurimResidentEyes
{
	FMurimVec3 LeftCm{3.2, 9.0, 157.0};
	FMurimVec3 RightCm{-3.2, 9.0, 157.0};
	FMurimResidentLookLimits Look;
};

/** One row of Content/Data/Residents.json. */
struct MURIMCORE_API FMurimResidentSpec
{
	int32 Id = 0;
	FString Key; // As in the asset path
	FString District;
	FString Place;
	FMurimVec3 FeetCm;
	double YawDeg = 0.0;
	FMurimResidentEyes Eyes;
	bool bContactShadow = true;
	FString Unreadable; // The first field that the file does not hold in a usable form
};

/** Who looks at the hero, how many at once and for how long. */
struct MURIMCORE_API FMurimResidentAttentionConfig
{
	double NoticeCm = 800.0;
	double HalfViewDeg = 75.0;
	int32 MaxLookers = 3;
	double LookMinSec = 2.5;
	double LookMaxSec = 5.0;
	double RestMinSec = 6.0;
	double RestMaxSec = 14.0;
};

struct MURIMCORE_API FMurimResidentsConfig
{
	static constexpr int32 CastSize = 24;

	int32 SchemaVersion = 1;
	FMurimResidentAttentionConfig Attention;
	TArray<FMurimResidentSpec> Residents;

	/** The name in the asset path for 1 to 24, or an empty text. */
	static const TCHAR* KeyOf(int32 Id);
	/** "07 Dyer", for log lines. */
	static FString NameOf(int32 Id);
};
