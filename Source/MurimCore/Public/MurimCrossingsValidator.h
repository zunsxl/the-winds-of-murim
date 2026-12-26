#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"
#include "MurimShelterGrid.h"

/** The census fixed by the Study 02 drawing (DEC-165): 213 footprints in six districts. */
struct MURIMCORE_API FMurimCrossingsCensus
{
	static constexpr int32 DistrictCount = 6;
	static constexpr int32 Lots = 213;
	static constexpr int32 LotsByDistrict[DistrictCount] = {9, 24, 52, 50, 44, 34};
	static constexpr int32 LotsByStoreys[3] = {85, 126, 2};
	static constexpr int32 Storeys = 343;
	static constexpr int32 LandmarkLots = 8;
	static constexpr int32 Courts = 9;
	static constexpr int32 Crossings = 2;
	static constexpr double MinEntranceCm = 160.0;
	static constexpr double MaxEntranceOffsetCm = 400.0; // Porches and recessed fronts stay within this of the footprint.
};

struct MURIMCORE_API FMurimCrossingsLot
{
	FString Id;
	EMurimDistrictId District = EMurimDistrictId::D1_TwinFordWharves;
	int32 Storeys = 0;
	bool bLandmark = false;
	bool bOpenAir = false;
	double CenterXCm = 0.0;
	double CenterYCm = 0.0;
	double FloorZCm = 0.0;
	double YawDeg = 0.0;
	double HalfWidthCm = 0.0;
	double HalfDepthCm = 0.0;
};

struct MURIMCORE_API FMurimCrossingsDoor
{
	FString Id;
	FString LotId;
	double XCm = 0.0;
	double YCm = 0.0;
	double ZCm = 0.0;
	double ClearOpeningCm = 0.0;
};

/** Pure checks of the shipped city data. Every failed rule adds one warning that names the lot or door. */
namespace MurimCrossingsValidator
{
/** Census, unique IDs, districts, storeys, landmarks, and footprints that do not overlap a neighbour's centre. */
MURIMCORE_API FMurimConfigValidationResult ValidateLots(const TArray<FMurimCrossingsLot>& Lots);

/** Every lot has at least one cover box over the middle of its ground floor, and no box exceeds the shelter domain. */
MURIMCORE_API FMurimConfigValidationResult ValidateCover(const TArray<FMurimCrossingsLot>& Lots,
                                                         const TArray<FMurimCoverBox>& Cover);

/**
 * Doors have unique IDs, belong to a real lot, stand at its walls or inside it, and give each lot one entrance wide
 * enough to walk through. Open-air sheds need none. LotsWithoutEntrance reports how far the building work has come.
 */
MURIMCORE_API FMurimConfigValidationResult ValidateDoors(const TArray<FMurimCrossingsLot>& Lots,
                                                         const TArray<FMurimCrossingsDoor>& Doors,
                                                         TArray<FString>& OutLotsWithoutEntrance);
} // namespace MurimCrossingsValidator
