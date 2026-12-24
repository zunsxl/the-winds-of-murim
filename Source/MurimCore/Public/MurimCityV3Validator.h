#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"

/**
 * Expected v0.2.18a (SJ0218A schemaVersion 3) Shuangjin Proper all-six-district city census & invariant limits
 * (T-CORE-19, §§1–2).
 */
struct MURIMCORE_API FMurimCityV3CountsConfig
{
	static constexpr int32 SchemaVersion = 3;
	static constexpr int32 DistrictCount = 6;
	static constexpr int64 MaxJsonPageBytes = 65536;
	// Approved v0.2.16 floors. The issue below describes one exact set of pages.
	static constexpr int32 MinStandingBuildings = 440;
	static constexpr int32 MinTotalLots = 445;
	static constexpr int32 MinRooms = 844;
	static constexpr int32 MinOpenStorefronts = 173;
	static constexpr int32 MinWorkingDoors = 426;
	static constexpr int32 MinGroundLinks = 80;
	static constexpr int32 MinConnectives = 131;
	static constexpr int32 MinStalls = 290;
	static constexpr int32 MinScenes = 250;
	static constexpr int32 MinCoverBoxes = 488;
	static constexpr int32 MinStandingByDistrict[DistrictCount] = {66, 102, 60, 66, 112, 34};
	static constexpr int32 MinTotalLotsByDistrict[DistrictCount] = {69, 104, 60, 66, 112, 34};
	static constexpr int32 MinRoomsByDistrict[DistrictCount] = {120, 196, 122, 132, 208, 66};
	static constexpr int32 MinOpenStorefrontsByDistrict[DistrictCount] = {30, 60, 18, 38, 15, 12};
	static constexpr int32 MinWorkingDoorsByDistrict[DistrictCount] = {65, 94, 60, 64, 109, 34};
	static constexpr int32 MinGroundLinksByDistrict[DistrictCount] = {21, 24, 7, 7, 11, 10};
	static constexpr int32 MinConnectivesByDistrict[DistrictCount] = {19, 30, 21, 20, 25, 16};
	static constexpr int32 MinStallsByDistrict[DistrictCount] = {46, 112, 32, 52, 28, 20};
	static constexpr int32 MinScenesByDistrict[DistrictCount] = {36, 63, 36, 41, 50, 24};
	static constexpr int32 MinCoverBoxesByDistrict[DistrictCount] = {76, 113, 68, 78, 114, 39};

	// v0.2.18a includes the North Border Cartway shops and working shipyard.
	static constexpr int32 ExpectedStandingBuildings = 448;
	static constexpr int32 ExpectedOpenAirStructures = 5;
	static constexpr int32 ExpectedTotalLots = 453;
	static constexpr int32 ExpectedRooms = 854;
	static constexpr int32 ExpectedStandingByDistrict[DistrictCount] = {71, 105, 60, 66, 112, 34};
	static constexpr int32 ExpectedTotalLotsByDistrict[DistrictCount] = {74, 107, 60, 66, 112, 34};
	static constexpr int32 ExpectedRoomsByDistrict[DistrictCount] = {126, 200, 122, 132, 208, 66};
	static constexpr int32 ExpectedOpenStorefrontsByDistrict[DistrictCount] = {34, 62, 18, 38, 15, 12};
	static constexpr int32 ExpectedWorkingDoorsByDistrict[DistrictCount] = {67, 96, 60, 64, 109, 34};
	static constexpr int32 ExpectedGroundLinksByDistrict[DistrictCount] = {23, 24, 7, 7, 11, 10};
	static constexpr int32 ExpectedConnectivesByDistrict[DistrictCount] = {19, 30, 21, 20, 25, 16};
	static constexpr int32 ExpectedStallsByDistrict[DistrictCount] = {46, 112, 32, 52, 28, 20};
	static constexpr int32 ExpectedScenesByDistrict[DistrictCount] = {36, 63, 36, 41, 50, 24};
	static constexpr int32 ExpectedCoverBoxesByDistrict[DistrictCount] = {81, 116, 68, 78, 114, 39};
	static constexpr int32 ExpectedOpenStorefronts = 179;
	static constexpr int32 ExpectedWorkingDoors = 430;
	static constexpr int32 ExpectedGroundLinks = 82;
	static constexpr int32 ExpectedConnectives = 131;
	static constexpr int32 ExpectedUniqueConnectiveDesigns = 68;
	static constexpr int32 ExpectedStalls = 290;
	static constexpr int32 ExpectedScenes = 250;
	static constexpr int32 ExpectedCoverBoxes = 496;
	static constexpr int32 ExpectedMotionCategories = 16;
	static constexpr int32 MaxCoverBoxes = 4096;
	static constexpr double MaxCorridorGapCm = 3500.0;
	static constexpr double MaxD3CorridorGapCm = 1500.0;

	// District 2 (Canal Market & Arch Bridges) v0.2.18a targets
	static constexpr int32 ExpectedD2StandingBuildings = ExpectedStandingByDistrict[1];
	static constexpr int32 ExpectedD2TotalLots = ExpectedTotalLotsByDistrict[1];
	static constexpr int32 ExpectedD2Rooms = ExpectedRoomsByDistrict[1];
	static constexpr int32 ExpectedD2OpenStorefronts = ExpectedOpenStorefrontsByDistrict[1];
	static constexpr int32 ExpectedD2WorkingDoors = ExpectedWorkingDoorsByDistrict[1];
	static constexpr int32 ExpectedD2GroundLinks = ExpectedGroundLinksByDistrict[1];
	static constexpr int32 ExpectedD2Connectives = ExpectedConnectivesByDistrict[1];
	static constexpr int32 ExpectedD2Stalls = ExpectedStallsByDistrict[1];
	static constexpr int32 ExpectedD2Scenes = ExpectedScenesByDistrict[1];
	static constexpr int32 ExpectedD2CoverBoxes = ExpectedCoverBoxesByDistrict[1];

	// District 3 (Guild & Maritime Customs Quarter) v0.2.16 targets (DEC-151..154)
	static constexpr int32 ExpectedD3StandingBuildings = ExpectedStandingByDistrict[2];
	static constexpr int32 ExpectedD3TotalLots = ExpectedTotalLotsByDistrict[2];
	static constexpr int32 ExpectedD3Rooms = ExpectedRoomsByDistrict[2];
	static constexpr int32 ExpectedD3OpenStorefronts = ExpectedOpenStorefrontsByDistrict[2];
	static constexpr int32 ExpectedD3WorkingDoors = ExpectedWorkingDoorsByDistrict[2];
	static constexpr int32 ExpectedD3GroundLinks = ExpectedGroundLinksByDistrict[2];
	static constexpr int32 ExpectedD3Connectives = ExpectedConnectivesByDistrict[2];
	static constexpr int32 ExpectedD3Stalls = ExpectedStallsByDistrict[2];
	static constexpr int32 ExpectedD3Scenes = ExpectedScenesByDistrict[2];
	static constexpr int32 ExpectedD3CoverBoxes = ExpectedCoverBoxesByDistrict[2];

	// District 5 (Terraced Residential Lanes) v0.2.16 targets
	static constexpr int32 ExpectedD5StandingBuildings = ExpectedStandingByDistrict[4];
	static constexpr int32 ExpectedD5TotalLots = ExpectedTotalLotsByDistrict[4];
	static constexpr int32 ExpectedD5Rooms = ExpectedRoomsByDistrict[4];
	static constexpr int32 ExpectedD5OpenStorefronts = ExpectedOpenStorefrontsByDistrict[4];
	static constexpr int32 ExpectedD5WorkingDoors = ExpectedWorkingDoorsByDistrict[4];
	static constexpr int32 ExpectedD5GroundLinks = ExpectedGroundLinksByDistrict[4];
	static constexpr int32 ExpectedD5Connectives = ExpectedConnectivesByDistrict[4];
	static constexpr int32 ExpectedD5Stalls = ExpectedStallsByDistrict[4];
	static constexpr int32 ExpectedD5Scenes = ExpectedScenesByDistrict[4];
	static constexpr int32 ExpectedD5CoverBoxes = ExpectedCoverBoxesByDistrict[4];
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
	int32 TotalLotsByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 RoomsByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 OpenStorefrontsByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 WorkingDoorsByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 GroundLinksByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 ConnectivesByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 StallsByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 ScenesByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 CoverBoxesByDistrict[6] = {0, 0, 0, 0, 0, 0};
	int32 OpenStorefrontCount = 0;
	int32 WorkingDoorCount = 0;
	int32 GroundLinkCount = 0;
	int32 ConnectiveCount = 0;
	int32 UniqueConnectiveDesignCount = 0;
	int32 StallCount = 0;
	int32 SceneCount = 0;
	int32 CoverBoxCount = 0;
	int32 MotionCategoryCount = 16;
};

/**
 * Pure deterministic v0.2.16 city data validator (T-CORE-19): verifies all-six-district census counts, <= 64 KiB JSON
 * page envelopes & SHA-256 digests, open-storefront non-door aperture exclusion, street corridor gap bounds (including
 * D3 <= 15 m), and continuous yaw placement.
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
