#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"

/**
 * Expected v0.2.12 (SJ0212 schemaVersion 3) Shuangjin Proper city census & invariant limits (T-CORE-19, §§1–2).
 */
struct MURIMCORE_API FMurimCityV3CountsConfig
{
	static constexpr int32 SchemaVersion = 3;
	static constexpr int32 DistrictCount = 6;
	static constexpr int64 MaxJsonPageBytes = 65536;
	static constexpr int32 ExpectedStandingBuildings = 356;
	static constexpr int32 ExpectedOpenAirStructures = 5;
	static constexpr int32 ExpectedTotalLots = 361;
	static constexpr int32 ExpectedRooms = 690;
	static constexpr int32 ExpectedStandingByDistrict[DistrictCount] = {54, 98, 38, 54, 92, 20};
	static constexpr int32 MinOpenStorefronts = 123;
	static constexpr int32 ExpectedOpenStorefronts = 123;
	static constexpr int32 ExpectedWorkingDoors = 353;
	static constexpr int32 ExpectedConnectives = 70;
	static constexpr int32 ExpectedUniqueConnectiveDesigns = 61;
	static constexpr int32 ExpectedStalls = 220;
	static constexpr int32 ExpectedScenes = 142;
	static constexpr int32 ExpectedCoverBoxes = 394;
	static constexpr int32 ExpectedMotionCategories = 16;
	static constexpr int32 MaxCoverBoxes = 4096;
	static constexpr double MaxCorridorGapCm = 3500.0;

	// District 2 (Canal Market & Arch Bridges) v0.2.12 targets (DEC-134..136)
	static constexpr int32 ExpectedD2StandingBuildings = 98;
	static constexpr int32 ExpectedD2TotalLots = 100;
	static constexpr int32 ExpectedD2Rooms = 190;
	static constexpr int32 ExpectedD2OpenStorefronts = 57;
	static constexpr int32 ExpectedD2WorkingDoors = 92;
	static constexpr int32 ExpectedD2GroundLinks = 24;
	static constexpr int32 ExpectedD2Connectives = 22;
	static constexpr int32 ExpectedD2Stalls = 100;
	static constexpr int32 ExpectedD2Scenes = 44;
	static constexpr int32 ExpectedD2CoverBoxes = 109;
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
	int32 TotalLotCount = 0;
	int32 RoomCount = 0;
	int32 StandingByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 OpenStorefrontCount = 0;
	int32 WorkingDoorCount = 0;
	int32 ConnectiveCount = 0;
	int32 UniqueConnectiveDesignCount = 0;
	int32 StallCount = 0;
	int32 SceneCount = 0;
	int32 CoverBoxCount = 0;
	int32 MotionCategoryCount = 16;
	int32 D2TotalLotCount = 0;
	int32 D2RoomCount = 0;
	int32 D2OpenStorefrontCount = 0;
	int32 D2WorkingDoorCount = 0;
	int32 D2GroundLinkCount = 0;
	int32 D2ConnectiveCount = 0;
	int32 D2StallCount = 0;
	int32 D2SceneCount = 0;
	int32 D2CoverBoxCount = 0;
};

/**
 * Pure deterministic v0.2.12 city data validator (T-CORE-19): verifies census counts, <= 64 KiB JSON page
 * envelopes & SHA-256 digests, open-storefront non-door aperture exclusion, street corridor gap bounds,
 * and continuous yaw placement.
 */
namespace MurimCityV3Validator
{
MURIMCORE_API bool IsValidSha256Hex(const FString& HexDigest);

MURIMCORE_API FMurimConfigValidationResult ValidatePageEnvelope(int64 PageByteSize, int32 SchemaVersion,
                                                                const FString& Sha256Hex);

MURIMCORE_API bool IsDoorTargetingOpenStorefrontPrimaryBay(const FMurimV3DoorRecord& Door,
                                                           const TSet<FString>& OpenStorefrontBuildingIds);

MURIMCORE_API FMurimConfigValidationResult ValidateDataset(const FMurimV3DatasetSummary& Summary,
                                                           const TArray<FMurimV3LotRecord>& StandingLots,
                                                           const TArray<FMurimV3DoorRecord>& WorkingDoors,
                                                           const TArray<FMurimV3CorridorSpanRecord>& Corridors);
} // namespace MurimCityV3Validator
