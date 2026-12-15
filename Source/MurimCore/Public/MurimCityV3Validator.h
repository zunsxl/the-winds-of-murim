#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"

/**
 * Expected v0.2.2 (SJ022 schemaVersion 3) Shuangjin Proper city census & invariant limits (T-CORE-19, §§1–2).
 */
struct MURIMCORE_API FMurimCityV3CountsConfig
{
	static constexpr int32 SchemaVersion = 3;
	static constexpr int32 DistrictCount = 6;
	static constexpr int32 ExpectedStandingBuildings = 340;
	static constexpr int32 ExpectedStandingByDistrict[DistrictCount] = {54, 82, 38, 54, 92, 20};
	static constexpr int32 MinOpenStorefronts = 110;
	static constexpr int32 ExpectedOpenStorefronts = 114;
	static constexpr int32 ExpectedConnectives = 60;
	static constexpr int32 ExpectedStalls = 204;
	static constexpr int32 ExpectedScenes = 130;
	static constexpr int32 ExpectedMotionCategories = 16;
	static constexpr int32 MaxCoverBoxes = 4096;
	static constexpr double MaxCorridorGapCm = 3500.0;
};

struct MURIMCORE_API FMurimV3LotRecord
{
	FString Id;
	EMurimDistrictId DistrictId = EMurimDistrictId::D1_TwinFordWharves;
	bool bModular = true;
	bool bOpenStorefront = false;
	double YawDeg = 0.0;
	double HalfLengthCm = 300.0;
	FString StreetCorridorId;
	double CorridorProjCm = 0.0;
};

struct MURIMCORE_API FMurimV3DoorRecord
{
	FString DoorId;
	FString BuildingId;
	FString FromSpace;
	FString ToSpace;
};

struct MURIMCORE_API FMurimV3CorridorSpanRecord
{
	FString CorridorId;
	double TotalLengthCm = 0.0;
};

struct MURIMCORE_API FMurimV3DatasetSummary
{
	int32 SchemaVersion = 3;
	int32 StandingCount = 0;
	int32 StandingByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 OpenStorefrontCount = 0;
	int32 ConnectiveCount = 0;
	int32 StallCount = 0;
	int32 SceneCount = 0;
	int32 CoverBoxCount = 0;
	int32 MotionCategoryCount = 16;
};

/**
 * Pure deterministic v0.2.2 city data validator (T-CORE-19): verifies census counts,
 * open-storefront non-door aperture exclusion, street corridor gap bounds, and continuous yaw placement.
 */
namespace MurimCityV3Validator
{
MURIMCORE_API bool IsDoorTargetingOpenStorefrontPrimaryBay(const FMurimV3DoorRecord& Door,
                                                           const TSet<FString>& OpenStorefrontBuildingIds);

MURIMCORE_API FMurimConfigValidationResult ValidateDataset(const FMurimV3DatasetSummary& Summary,
                                                           const TArray<FMurimV3LotRecord>& StandingLots,
                                                           const TArray<FMurimV3DoorRecord>& WorkingDoors,
                                                           const TArray<FMurimV3CorridorSpanRecord>& Corridors);
} // namespace MurimCityV3Validator
