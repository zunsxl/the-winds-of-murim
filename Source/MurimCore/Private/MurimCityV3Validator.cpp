#include "MurimCityV3Validator.h"
#include "Containers/Map.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
void AppendError(FMurimConfigValidationResult& Out, const FString& Msg)
{
	Out.bValid = false;
	Out.Warnings.Add(Msg);
}

bool IsAxisAligned90Deg(double YawDeg)
{
	const double Wrapped = MurimCoreMath::WrapAngle360(YawDeg);
	const double Mod90 = FMath::Fmod(Wrapped, 90.0);
	return Mod90 < 0.5 || (90.0 - Mod90) < 0.5;
}

double ComputeMaxCorridorGapCm(double TotalLengthCm, const TArray<TPair<double, double>>& RawSpans)
{
	if (RawSpans.IsEmpty() || TotalLengthCm <= 0.0)
	{
		return TotalLengthCm;
	}
	TArray<TPair<double, double>> Spans = RawSpans;
	Spans.Sort([](const TPair<double, double>& A, const TPair<double, double>& B)
	           { return A.Key != B.Key ? A.Key < B.Key : A.Value < B.Value; });

	double CurStart = Spans[0].Key;
	double CurEnd = Spans[0].Value;
	double MaxGap = CurStart;
	for (int32 Idx = 1; Idx < Spans.Num(); ++Idx)
	{
		const double S0 = Spans[Idx].Key;
		const double S1 = Spans[Idx].Value;
		if (S0 > CurEnd)
		{
			MaxGap = FMath::Max(MaxGap, S0 - CurEnd);
			CurStart = S0;
			CurEnd = S1;
		}
		else
		{
			CurEnd = FMath::Max(CurEnd, S1);
		}
	}
	MaxGap = FMath::Max(MaxGap, FMath::Max(0.0, TotalLengthCm - CurEnd));
	return MaxGap;
}
struct FLotStatsAccum
{
	int32 DistrictCounts[FMurimCityV3CountsConfig::DistrictCount] = {0, 0, 0, 0, 0, 0};
	int32 OpenByDistrict[FMurimCityV3CountsConfig::DistrictCount] = {};
	TMap<FString, int32> DistrictByLot;
	TSet<FString> OpenStorefrontIds;
	int32 ModularCount = 0;
	int32 NonAxisYawCount = 0;
	TMap<FString, TArray<TPair<double, double>>> SpansByCorridor;
};

// A published census is exact. Check its city and district minimums at
// compile time so an edit to one expected total cannot rebalance another.
constexpr bool ValidCityCensus(int32 Total, int32 Minimum,
                               const int32 (&Districts)[FMurimCityV3CountsConfig::DistrictCount],
                               const int32 (&Minimums)[FMurimCityV3CountsConfig::DistrictCount])
{
	int32 Sum = 0;
	int32 Floor = 0;
	for (int32 Index = 0; Index < FMurimCityV3CountsConfig::DistrictCount; ++Index)
	{
		if (Districts[Index] < Minimums[Index])
		{
			return false;
		}
		Sum += Districts[Index];
		Floor += Minimums[Index];
	}
	return Total == Sum && Minimum == Floor && Total >= Minimum;
}

using FCityCounts = FMurimCityV3CountsConfig;
static_assert(ValidCityCensus(FCityCounts::ExpectedStandingBuildings, FCityCounts::MinStandingBuildings,
                               FCityCounts::ExpectedStandingByDistrict, FCityCounts::MinStandingByDistrict));
static_assert(ValidCityCensus(FCityCounts::ExpectedTotalLots, FCityCounts::MinTotalLots,
                               FCityCounts::ExpectedTotalLotsByDistrict, FCityCounts::MinTotalLotsByDistrict));
static_assert(ValidCityCensus(FCityCounts::ExpectedRooms, FCityCounts::MinRooms,
                               FCityCounts::ExpectedRoomsByDistrict, FCityCounts::MinRoomsByDistrict));
static_assert(ValidCityCensus(FCityCounts::ExpectedOpenStorefronts, FCityCounts::MinOpenStorefronts,
                               FCityCounts::ExpectedOpenStorefrontsByDistrict, FCityCounts::MinOpenStorefrontsByDistrict));
static_assert(ValidCityCensus(FCityCounts::ExpectedWorkingDoors, FCityCounts::MinWorkingDoors,
                               FCityCounts::ExpectedWorkingDoorsByDistrict, FCityCounts::MinWorkingDoorsByDistrict));
static_assert(ValidCityCensus(FCityCounts::ExpectedCoverBoxes, FCityCounts::MinCoverBoxes,
                               FCityCounts::ExpectedCoverBoxesByDistrict, FCityCounts::MinCoverBoxesByDistrict));
static_assert(FCityCounts::ExpectedStandingBuildings + FCityCounts::ExpectedOpenAirStructures ==
              FCityCounts::ExpectedTotalLots);

void CheckExactCount(FMurimConfigValidationResult& OutResult, const TCHAR* Label, int32 Actual, int32 Expected)
{
	if (Actual != Expected)
	{
		AppendError(OutResult, FString::Printf(TEXT("%s %d != %d"), Label, Actual, Expected));
	}
}

void ValidateV3SummaryCounts(const FMurimV3DatasetSummary& Summary, int32 LotCount, int32 DoorCount,
                             FMurimConfigValidationResult& OutResult)
{
	using Cfg = FMurimCityV3CountsConfig;
	auto CheckFloor = [&](const TCHAR* Name, int32 Count, int32 Minimum)
	{
		if (Count < Minimum)
		{
			AppendError(OutResult, FString::Printf(TEXT("%s %d below minimum %d"), Name, Count, Minimum));
		}
	};
	CheckFloor(TEXT("StandingCount"), Summary.StandingCount, Cfg::MinStandingBuildings);
	CheckFloor(TEXT("TotalLotCount"), Summary.TotalLotCount, Cfg::MinTotalLots);
	CheckFloor(TEXT("RoomCount"), Summary.RoomCount, Cfg::MinRooms);
	CheckFloor(TEXT("OpenStorefrontCount"), Summary.OpenStorefrontCount, Cfg::MinOpenStorefronts);
	CheckFloor(TEXT("WorkingDoorCount"), Summary.WorkingDoorCount, Cfg::MinWorkingDoors);
	CheckFloor(TEXT("GroundLinkCount"), Summary.GroundLinkCount, Cfg::MinGroundLinks);
	CheckFloor(TEXT("ConnectiveCount"), Summary.ConnectiveCount, Cfg::MinConnectives);
	CheckFloor(TEXT("StallCount"), Summary.StallCount, Cfg::MinStalls);
	CheckFloor(TEXT("SceneCount"), Summary.SceneCount, Cfg::MinScenes);
	CheckFloor(TEXT("CoverBoxCount"), Summary.CoverBoxCount, Cfg::MinCoverBoxes);
	CheckExactCount(OutResult, TEXT("SchemaVersion"), Summary.SchemaVersion, Cfg::SchemaVersion);
	CheckExactCount(OutResult, TEXT("StandingCount"), Summary.StandingCount, Cfg::ExpectedStandingBuildings);
	CheckExactCount(OutResult, TEXT("StandingLots.Num()"), LotCount, Cfg::ExpectedStandingBuildings);
	CheckExactCount(OutResult, TEXT("TotalLotCount"), Summary.TotalLotCount, Cfg::ExpectedTotalLots);
	CheckExactCount(OutResult, TEXT("RoomCount"), Summary.RoomCount, Cfg::ExpectedRooms);
	CheckExactCount(OutResult, TEXT("OpenStorefrontCount"), Summary.OpenStorefrontCount, Cfg::ExpectedOpenStorefronts);
	CheckExactCount(OutResult, TEXT("WorkingDoorCount"), Summary.WorkingDoorCount, Cfg::ExpectedWorkingDoors);
	CheckExactCount(OutResult, TEXT("WorkingDoors.Num()"), DoorCount, Cfg::ExpectedWorkingDoors);
	CheckExactCount(OutResult, TEXT("GroundLinkCount"), Summary.GroundLinkCount, Cfg::ExpectedGroundLinks);
	CheckExactCount(OutResult, TEXT("ConnectiveCount"), Summary.ConnectiveCount, Cfg::ExpectedConnectives);
	CheckExactCount(OutResult, TEXT("UniqueConnectiveDesignCount"), Summary.UniqueConnectiveDesignCount,
	                Cfg::ExpectedUniqueConnectiveDesigns);
	CheckExactCount(OutResult, TEXT("StallCount"), Summary.StallCount, Cfg::ExpectedStalls);
	CheckExactCount(OutResult, TEXT("SceneCount"), Summary.SceneCount, Cfg::ExpectedScenes);
	CheckExactCount(OutResult, TEXT("MotionCategoryCount"), Summary.MotionCategoryCount, Cfg::ExpectedMotionCategories);
	if (Summary.CoverBoxCount != Cfg::ExpectedCoverBoxes || Summary.CoverBoxCount < 1 ||
	    Summary.CoverBoxCount > Cfg::MaxCoverBoxes)
	{
		AppendError(OutResult, FString::Printf(TEXT("CoverBoxCount %d != %d (cap %d)"), Summary.CoverBoxCount,
		                                       Cfg::ExpectedCoverBoxes, Cfg::MaxCoverBoxes));
	}
}

void ValidateV3DistrictSummaryCounts(const FMurimV3DatasetSummary& Summary, FMurimConfigValidationResult& OutResult)
{
	using Cfg = FMurimCityV3CountsConfig;
	auto CheckDistrictArray = [&](const TCHAR* FieldName, const int32 (&Actual)[Cfg::DistrictCount],
	                              const int32 (&Expected)[Cfg::DistrictCount],
	                              const int32 (&Minimum)[Cfg::DistrictCount])
	{
		for (int32 DIdx = 0; DIdx < Cfg::DistrictCount; ++DIdx)
		{
			if (Actual[DIdx] < Minimum[DIdx])
			{
				AppendError(OutResult, FString::Printf(TEXT("D%d %s %d below minimum %d"), DIdx + 1, FieldName,
				                                       Actual[DIdx], Minimum[DIdx]));
			}
			if (Actual[DIdx] != Expected[DIdx])
			{
				AppendError(OutResult, FString::Printf(TEXT("D%d %s %d != %d"), DIdx + 1, FieldName, Actual[DIdx],
				                                       Expected[DIdx]));
			}
		}
	};
	CheckDistrictArray(TEXT("Standing"), Summary.StandingByDistrict,
	                   Cfg::ExpectedStandingByDistrict, Cfg::MinStandingByDistrict);
	CheckDistrictArray(TEXT("TotalLots"), Summary.TotalLotsByDistrict,
	                   Cfg::ExpectedTotalLotsByDistrict, Cfg::MinTotalLotsByDistrict);
	CheckDistrictArray(TEXT("Rooms"), Summary.RoomsByDistrict,
	                   Cfg::ExpectedRoomsByDistrict, Cfg::MinRoomsByDistrict);
	CheckDistrictArray(TEXT("OpenStorefronts"), Summary.OpenStorefrontsByDistrict,
	                   Cfg::ExpectedOpenStorefrontsByDistrict, Cfg::MinOpenStorefrontsByDistrict);
	CheckDistrictArray(TEXT("WorkingDoors"), Summary.WorkingDoorsByDistrict,
	                   Cfg::ExpectedWorkingDoorsByDistrict, Cfg::MinWorkingDoorsByDistrict);
	CheckDistrictArray(TEXT("GroundLinks"), Summary.GroundLinksByDistrict,
	                   Cfg::ExpectedGroundLinksByDistrict, Cfg::MinGroundLinksByDistrict);
	CheckDistrictArray(TEXT("Connectives"), Summary.ConnectivesByDistrict,
	                   Cfg::ExpectedConnectivesByDistrict, Cfg::MinConnectivesByDistrict);
	CheckDistrictArray(TEXT("Stalls"), Summary.StallsByDistrict,
	                   Cfg::ExpectedStallsByDistrict, Cfg::MinStallsByDistrict);
	CheckDistrictArray(TEXT("Scenes"), Summary.ScenesByDistrict,
	                   Cfg::ExpectedScenesByDistrict, Cfg::MinScenesByDistrict);
	CheckDistrictArray(TEXT("CoverBoxes"), Summary.CoverBoxesByDistrict,
	                   Cfg::ExpectedCoverBoxesByDistrict, Cfg::MinCoverBoxesByDistrict);
}

void CollectLotStatsAndSpans(const TArray<FMurimV3LotRecord>& StandingLots, FLotStatsAccum& OutStats)
{
	for (const FMurimV3LotRecord& Lot : StandingLots)
	{
		const int32 DIdx = static_cast<int32>(Lot.DistrictId);
		if (DIdx >= 0 && DIdx < FMurimCityV3CountsConfig::DistrictCount)
		{
			++OutStats.DistrictCounts[DIdx];
			if (!Lot.Id.IsEmpty())
			{
				OutStats.DistrictByLot.Add(Lot.Id, DIdx);
			}
			if (Lot.bOpenStorefront)
			{
				++OutStats.OpenByDistrict[DIdx];
			}
		}
		if (Lot.bOpenStorefront)
		{
			OutStats.OpenStorefrontIds.Add(Lot.Id);
		}
		if (Lot.bModular)
		{
			++OutStats.ModularCount;
			if (!IsAxisAligned90Deg(Lot.YawDeg))
			{
				++OutStats.NonAxisYawCount;
			}
		}
		const bool bValidSpan = !Lot.StreetCorridorId.IsEmpty() && MurimCoreMath::IsFiniteDouble(Lot.CorridorProjCm) &&
		                        MurimCoreMath::IsFiniteDouble(Lot.HalfLengthCm);
		if (bValidSpan)
		{
			const double Hx = FMath::Max(100.0, Lot.HalfLengthCm);
			OutStats.SpansByCorridor.FindOrAdd(Lot.StreetCorridorId)
			    .Add(TPair<double, double>(Lot.CorridorProjCm - Hx, Lot.CorridorProjCm + Hx));
		}
	}
}

void ValidateLotDistrictsAndYaw(const FMurimV3DatasetSummary& Summary, const FLotStatsAccum& Stats,
                                FMurimConfigValidationResult& OutResult)
{
	for (int32 DIdx = 0; DIdx < FMurimCityV3CountsConfig::DistrictCount; ++DIdx)
	{
		const int32 ExpectedD = FMurimCityV3CountsConfig::ExpectedStandingByDistrict[DIdx];
		if (Stats.OpenByDistrict[DIdx] != Summary.OpenStorefrontsByDistrict[DIdx])
		{
			AppendError(OutResult,
			            FString::Printf(TEXT("D%d storefront records %d != summary %d"), DIdx + 1,
			                            Stats.OpenByDistrict[DIdx], Summary.OpenStorefrontsByDistrict[DIdx]));
		}
		if (Summary.StandingByDistrict[DIdx] != ExpectedD || Stats.DistrictCounts[DIdx] != ExpectedD)
		{
			AppendError(OutResult,
			            FString::Printf(TEXT("D%d count mismatch: sum=%d computed=%d exp=%d"), DIdx + 1,
			                            Summary.StandingByDistrict[DIdx], Stats.DistrictCounts[DIdx], ExpectedD));
		}
	}
	CheckExactCount(OutResult, TEXT("Unique standing lot IDs"), Stats.DistrictByLot.Num(), Summary.StandingCount);
	if (Stats.OpenStorefrontIds.Num() != FMurimCityV3CountsConfig::ExpectedOpenStorefronts)
	{
		AppendError(OutResult,
		            FString::Printf(TEXT("Lot OpenStorefront count %d != %d"), Stats.OpenStorefrontIds.Num(),
		                            FMurimCityV3CountsConfig::ExpectedOpenStorefronts));
	}
	if (Stats.ModularCount > 0 && Stats.NonAxisYawCount < static_cast<int32>(Stats.ModularCount * 0.9))
	{
		AppendError(OutResult, FString::Printf(TEXT("Continuous street yaw check failed: %d/%d non-axis"),
		                                       Stats.NonAxisYawCount, Stats.ModularCount));
	}
}

void ValidateWorkingDoors(const FMurimV3DatasetSummary& Summary, const TArray<FMurimV3DoorRecord>& WorkingDoors,
                          const FLotStatsAccum& Stats, FMurimConfigValidationResult& OutResult)
{
	int32 ByDistrict[FMurimCityV3CountsConfig::DistrictCount] = {};
	TSet<FString> DoorIds;
	for (const FMurimV3DoorRecord& Door : WorkingDoors)
	{
		if (!Door.DoorId.IsEmpty())
		{
			DoorIds.Add(Door.DoorId);
		}
		if (const int32* DIdx = Stats.DistrictByLot.Find(Door.BuildingId))
		{
			++ByDistrict[*DIdx];
		}
		else
		{
			AppendError(OutResult, FString::Printf(TEXT("Unknown building %s for door %s"), *Door.BuildingId,
			                                       *Door.DoorId));
		}
		if (MurimCityV3Validator::IsDoorTargetingOpenStorefrontPrimaryBay(Door, Stats.OpenStorefrontIds))
		{
			AppendError(OutResult, FString::Printf(TEXT("Working door %s targets OpenStorefront %s"), *Door.DoorId,
			                                       *Door.BuildingId));
		}
	}
	CheckExactCount(OutResult, TEXT("Unique working door IDs"), DoorIds.Num(), Summary.WorkingDoorCount);
	for (int32 DIdx = 0; DIdx < FMurimCityV3CountsConfig::DistrictCount; ++DIdx)
	{
		if (ByDistrict[DIdx] != Summary.WorkingDoorsByDistrict[DIdx])
		{
			AppendError(OutResult, FString::Printf(TEXT("D%d door records %d != summary %d"), DIdx + 1,
			                                       ByDistrict[DIdx], Summary.WorkingDoorsByDistrict[DIdx]));
		}
	}
}

void ValidateCorridorGapBounds(const TArray<FMurimV3CorridorSpanRecord>& Corridors,
                               const TMap<FString, TArray<TPair<double, double>>>& SpansByCorridor,
                               FMurimConfigValidationResult& OutResult)
{
	for (const FMurimV3CorridorSpanRecord& Corr : Corridors)
	{
		if (!MurimCoreMath::IsFiniteDouble(Corr.TotalLengthCm) || Corr.TotalLengthCm <= 0.0)
		{
			AppendError(OutResult, FString::Printf(TEXT("Corridor %s invalid length"), *Corr.CorridorId));
			continue;
		}
		const TArray<TPair<double, double>>* Raw = SpansByCorridor.Find(Corr.CorridorId);
		if (!Raw || Raw->IsEmpty())
		{
			AppendError(OutResult, FString::Printf(TEXT("Corridor %s has no lots"), *Corr.CorridorId));
			continue;
		}
		TArray<TPair<double, double>> Clamped;
		Clamped.Reserve(Raw->Num());
		for (const TPair<double, double>& S : *Raw)
		{
			Clamped.Add(TPair<double, double>(FMath::Clamp(S.Key, 0.0, Corr.TotalLengthCm),
			                                  FMath::Clamp(S.Value, 0.0, Corr.TotalLengthCm)));
		}
		const double MaxGap = ComputeMaxCorridorGapCm(Corr.TotalLengthCm, Clamped);
		const double AllowedGapCm = Corr.CorridorId.StartsWith(TEXT("LNK_D3_"))
		                                ? FMurimCityV3CountsConfig::MaxD3CorridorGapCm
		                                : FMurimCityV3CountsConfig::MaxCorridorGapCm;
		if (MaxGap > AllowedGapCm)
		{
			AppendError(OutResult, FString::Printf(TEXT("Corridor %s max gap %.1f cm > %.0f cm"), *Corr.CorridorId,
			                                       MaxGap, AllowedGapCm));
		}
	}
}
} // namespace

bool MurimCityV3Validator::IsValidSha256Hex(const FString& HexDigest)
{
	if (HexDigest.Len() != 64)
	{
		return false;
	}
	for (const TCHAR Ch : HexDigest)
	{
		const bool bDigit = (Ch >= TEXT('0') && Ch <= TEXT('9'));
		const bool bLowerHex = (Ch >= TEXT('a') && Ch <= TEXT('f'));
		if (!bDigit && !bLowerHex)
		{
			return false;
		}
	}
	return true;
}

FMurimConfigValidationResult MurimCityV3Validator::ValidatePageEnvelope(int64 PageByteSize, int32 SchemaVersion,
                                                                        const FString& Sha256Hex)
{
	FMurimConfigValidationResult Result;
	if (PageByteSize <= 0 || PageByteSize > FMurimCityV3CountsConfig::MaxJsonPageBytes)
	{
		AppendError(Result, FString::Printf(TEXT("Page byte size %lld outside [1, %lld]"), PageByteSize,
		                                    FMurimCityV3CountsConfig::MaxJsonPageBytes));
	}
	if (SchemaVersion != FMurimCityV3CountsConfig::SchemaVersion)
	{
		AppendError(Result, FString::Printf(TEXT("Page schemaVersion %d != %d"), SchemaVersion,
		                                    FMurimCityV3CountsConfig::SchemaVersion));
	}
	if (!IsValidSha256Hex(Sha256Hex))
	{
		AppendError(Result, TEXT("Page SHA-256 digest invalid (expected 64 lowercase hex chars)"));
	}
	return Result;
}

bool MurimCityV3Validator::IsDoorTargetingOpenStorefrontPrimaryBay(const FMurimV3DoorRecord& Door,
                                                                   const TSet<FString>& OpenStorefrontBuildingIds)
{
	if (!OpenStorefrontBuildingIds.Contains(Door.BuildingId))
	{
		return false;
	}
	return Door.FromSpace.StartsWith(TEXT("PUB_")) || Door.ToSpace.EndsWith(TEXT("_Sp_01"));
}

FMurimConfigValidationResult MurimCityV3Validator::ValidateDataset(const FMurimV3DatasetSummary& Summary,
                                                                   const TArray<FMurimV3LotRecord>& StandingLots,
                                                                   const TArray<FMurimV3DoorRecord>& WorkingDoors,
                                                                   const TArray<FMurimV3CorridorSpanRecord>& Corridors)
{
	FMurimConfigValidationResult Result;
	ValidateV3SummaryCounts(Summary, StandingLots.Num(), WorkingDoors.Num(), Result);
	ValidateV3DistrictSummaryCounts(Summary, Result);

	FLotStatsAccum Stats;
	CollectLotStatsAndSpans(StandingLots, Stats);
	ValidateLotDistrictsAndYaw(Summary, Stats, Result);
	ValidateWorkingDoors(Summary, WorkingDoors, Stats, Result);
	ValidateCorridorGapBounds(Corridors, Stats.SpansByCorridor, Result);
	return Result;
}
