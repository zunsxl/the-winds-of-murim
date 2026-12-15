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

void ValidateV3SummaryCounts(const FMurimV3DatasetSummary& Summary, int32 LotCount,
                             FMurimConfigValidationResult& OutResult)
{
	if (Summary.SchemaVersion != FMurimCityV3CountsConfig::SchemaVersion)
	{
		AppendError(OutResult, FString::Printf(TEXT("Expected schemaVersion 3, got %d"), Summary.SchemaVersion));
	}
	if (Summary.StandingCount != FMurimCityV3CountsConfig::ExpectedStandingBuildings)
	{
		AppendError(OutResult, FString::Printf(TEXT("StandingCount %d != 340"), Summary.StandingCount));
	}
	if (LotCount != FMurimCityV3CountsConfig::ExpectedStandingBuildings)
	{
		AppendError(OutResult, FString::Printf(TEXT("StandingLots.Num() %d != 340"), LotCount));
	}
	if (Summary.OpenStorefrontCount < FMurimCityV3CountsConfig::MinOpenStorefronts)
	{
		AppendError(OutResult, FString::Printf(TEXT("OpenStorefrontCount %d < 110"), Summary.OpenStorefrontCount));
	}
	if (Summary.ConnectiveCount != FMurimCityV3CountsConfig::ExpectedConnectives)
	{
		AppendError(OutResult, FString::Printf(TEXT("ConnectiveCount %d != 60"), Summary.ConnectiveCount));
	}
	if (Summary.StallCount != FMurimCityV3CountsConfig::ExpectedStalls)
	{
		AppendError(OutResult, FString::Printf(TEXT("StallCount %d != 204"), Summary.StallCount));
	}
	if (Summary.SceneCount != FMurimCityV3CountsConfig::ExpectedScenes)
	{
		AppendError(OutResult, FString::Printf(TEXT("SceneCount %d != 130"), Summary.SceneCount));
	}
	if (Summary.MotionCategoryCount != FMurimCityV3CountsConfig::ExpectedMotionCategories)
	{
		AppendError(OutResult, FString::Printf(TEXT("MotionCategoryCount %d != 16"), Summary.MotionCategoryCount));
	}
	if (Summary.CoverBoxCount < 1 || Summary.CoverBoxCount > FMurimCityV3CountsConfig::MaxCoverBoxes)
	{
		AppendError(OutResult, FString::Printf(TEXT("CoverBoxCount %d outside [1, 4096]"), Summary.CoverBoxCount));
	}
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
	if (Stats.OpenStorefrontIds.Num() < FMurimCityV3CountsConfig::MinOpenStorefronts)
	{
		AppendError(OutResult,
		            FString::Printf(TEXT("Lot OpenStorefront count %d < 110"), Stats.OpenStorefrontIds.Num()));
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
	ValidateV3SummaryCounts(Summary, StandingLots.Num(), Result);

	FLotStatsAccum Stats;
	CollectLotStatsAndSpans(StandingLots, Stats);
	ValidateLotDistrictsAndYaw(Summary, Stats, Result);
	ValidateWorkingDoorsAgainstStorefronts(WorkingDoors, Stats.OpenStorefrontIds, Result);
	ValidateCorridorGapBounds(Corridors, Stats.SpansByCorridor, Result);
	return Result;
}
