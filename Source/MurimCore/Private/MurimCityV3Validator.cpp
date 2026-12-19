#include "MurimCityV3Validator.h"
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
	TSet<FString> OpenStorefrontIds;
	int32 ModularCount = 0;
	int32 NonAxisYawCount = 0;
	TMap<FString, TArray<TPair<double, double>>> SpansByCorridor;
};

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
	CheckExactCount(OutResult, TEXT("SchemaVersion"), Summary.SchemaVersion, Cfg::SchemaVersion);
	CheckExactCount(OutResult, TEXT("StandingCount"), Summary.StandingCount, Cfg::ExpectedStandingBuildings);
	CheckExactCount(OutResult, TEXT("StandingLots.Num()"), LotCount, Cfg::ExpectedStandingBuildings);
	CheckExactCount(OutResult, TEXT("TotalLotCount"), Summary.TotalLotCount, Cfg::ExpectedTotalLots);
	CheckExactCount(OutResult, TEXT("RoomCount"), Summary.RoomCount, Cfg::ExpectedRooms);
	CheckExactCount(OutResult, TEXT("OpenStorefrontCount"), Summary.OpenStorefrontCount, Cfg::ExpectedOpenStorefronts);
	CheckExactCount(OutResult, TEXT("WorkingDoorCount"), Summary.WorkingDoorCount, Cfg::ExpectedWorkingDoors);
	CheckExactCount(OutResult, TEXT("WorkingDoors.Num()"), DoorCount, Cfg::ExpectedWorkingDoors);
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

void ValidateV3D2SummaryCounts(const FMurimV3DatasetSummary& Summary, FMurimConfigValidationResult& OutResult)
{
	using Cfg = FMurimCityV3CountsConfig;
	CheckExactCount(OutResult, TEXT("D2TotalLotCount"), Summary.D2TotalLotCount, Cfg::ExpectedD2TotalLots);
	CheckExactCount(OutResult, TEXT("D2RoomCount"), Summary.D2RoomCount, Cfg::ExpectedD2Rooms);
	CheckExactCount(OutResult, TEXT("D2OpenStorefrontCount"), Summary.D2OpenStorefrontCount,
	                Cfg::ExpectedD2OpenStorefronts);
	CheckExactCount(OutResult, TEXT("D2WorkingDoorCount"), Summary.D2WorkingDoorCount, Cfg::ExpectedD2WorkingDoors);
	CheckExactCount(OutResult, TEXT("D2GroundLinkCount"), Summary.D2GroundLinkCount, Cfg::ExpectedD2GroundLinks);
	CheckExactCount(OutResult, TEXT("D2ConnectiveCount"), Summary.D2ConnectiveCount, Cfg::ExpectedD2Connectives);
	CheckExactCount(OutResult, TEXT("D2StallCount"), Summary.D2StallCount, Cfg::ExpectedD2Stalls);
	CheckExactCount(OutResult, TEXT("D2SceneCount"), Summary.D2SceneCount, Cfg::ExpectedD2Scenes);
	CheckExactCount(OutResult, TEXT("D2CoverBoxCount"), Summary.D2CoverBoxCount, Cfg::ExpectedD2CoverBoxes);
}

void ValidateV3D5SummaryCounts(const FMurimV3DatasetSummary& Summary, FMurimConfigValidationResult& OutResult)
{
	using Cfg = FMurimCityV3CountsConfig;
	CheckExactCount(OutResult, TEXT("D5TotalLotCount"), Summary.D5TotalLotCount, Cfg::ExpectedD5TotalLots);
	CheckExactCount(OutResult, TEXT("D5RoomCount"), Summary.D5RoomCount, Cfg::ExpectedD5Rooms);
	CheckExactCount(OutResult, TEXT("D5OpenStorefrontCount"), Summary.D5OpenStorefrontCount,
	                Cfg::ExpectedD5OpenStorefronts);
	CheckExactCount(OutResult, TEXT("D5WorkingDoorCount"), Summary.D5WorkingDoorCount, Cfg::ExpectedD5WorkingDoors);
	CheckExactCount(OutResult, TEXT("D5GroundLinkCount"), Summary.D5GroundLinkCount, Cfg::ExpectedD5GroundLinks);
	CheckExactCount(OutResult, TEXT("D5ConnectiveCount"), Summary.D5ConnectiveCount, Cfg::ExpectedD5Connectives);
	CheckExactCount(OutResult, TEXT("D5StallCount"), Summary.D5StallCount, Cfg::ExpectedD5Stalls);
	CheckExactCount(OutResult, TEXT("D5SceneCount"), Summary.D5SceneCount, Cfg::ExpectedD5Scenes);
	CheckExactCount(OutResult, TEXT("D5CoverBoxCount"), Summary.D5CoverBoxCount, Cfg::ExpectedD5CoverBoxes);
}

void CollectLotStatsAndSpans(const TArray<FMurimV3LotRecord>& StandingLots, FLotStatsAccum& OutStats)
{
	for (const FMurimV3LotRecord& Lot : StandingLots)
	{
		const int32 DIdx = static_cast<int32>(Lot.DistrictId);
		if (DIdx >= 0 && DIdx < FMurimCityV3CountsConfig::DistrictCount)
		{
			++OutStats.DistrictCounts[DIdx];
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
		if (Summary.StandingByDistrict[DIdx] != ExpectedD || Stats.DistrictCounts[DIdx] != ExpectedD)
		{
			AppendError(OutResult,
			            FString::Printf(TEXT("D%d count mismatch: sum=%d computed=%d exp=%d"), DIdx + 1,
			                            Summary.StandingByDistrict[DIdx], Stats.DistrictCounts[DIdx], ExpectedD));
		}
	}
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

void ValidateWorkingDoorsAgainstStorefronts(const TArray<FMurimV3DoorRecord>& WorkingDoors,
                                            const TSet<FString>& OpenStorefrontIds,
                                            FMurimConfigValidationResult& OutResult)
{
	for (const FMurimV3DoorRecord& Door : WorkingDoors)
	{
		if (MurimCityV3Validator::IsDoorTargetingOpenStorefrontPrimaryBay(Door, OpenStorefrontIds))
		{
			AppendError(OutResult, FString::Printf(TEXT("Working door %s targets OpenStorefront %s"), *Door.DoorId,
			                                       *Door.BuildingId));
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
		if (MaxGap > FMurimCityV3CountsConfig::MaxCorridorGapCm)
		{
			AppendError(OutResult,
			            FString::Printf(TEXT("Corridor %s max gap %.1f cm > 3500 cm"), *Corr.CorridorId, MaxGap));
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
	ValidateV3D2SummaryCounts(Summary, Result);
	ValidateV3D5SummaryCounts(Summary, Result);

	FLotStatsAccum Stats;
	CollectLotStatsAndSpans(StandingLots, Stats);
	ValidateLotDistrictsAndYaw(Summary, Stats, Result);
	ValidateWorkingDoorsAgainstStorefronts(WorkingDoors, Stats.OpenStorefrontIds, Result);
	ValidateCorridorGapBounds(Corridors, Stats.SpansByCorridor, Result);
	return Result;
}
