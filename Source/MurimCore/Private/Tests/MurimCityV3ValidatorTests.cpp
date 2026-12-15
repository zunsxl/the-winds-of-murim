#include "Misc/AutomationTest.h"
#include "MurimCityV3Validator.h"

namespace
{
constexpr EAutomationTestFlags GMurimV3CoreTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

void BuildValidV3Fixture(FMurimV3DatasetSummary& OutSummary, TArray<FMurimV3LotRecord>& OutLots,
                         TArray<FMurimV3DoorRecord>& OutDoors, TArray<FMurimV3CorridorSpanRecord>& OutCorridors)
{
	OutSummary = FMurimV3DatasetSummary{};
	OutSummary.SchemaVersion = 3;
	OutSummary.StandingCount = 340;
	for (int32 DIdx = 0; DIdx < 6; ++DIdx)
	{
		OutSummary.StandingByDistrict[DIdx] = FMurimCityV3CountsConfig::ExpectedStandingByDistrict[DIdx];
	}
	OutSummary.OpenStorefrontCount = 114;
	OutSummary.ConnectiveCount = 60;
	OutSummary.StallCount = 204;
	OutSummary.SceneCount = 130;
	OutSummary.CoverBoxCount = 960;
	OutSummary.MotionCategoryCount = 16;

	OutLots.Reset();
	OutLots.Reserve(340);
	OutDoors.Reset();

	int32 RemainingStorefronts = 114;
	int32 GlobalIdx = 0;
	for (int32 DIdx = 0; DIdx < 6; ++DIdx)
	{
		const int32 DCount = FMurimCityV3CountsConfig::ExpectedStandingByDistrict[DIdx];
		for (int32 k = 0; k < DCount; ++k)
		{
			FMurimV3LotRecord Lot;
			Lot.Id = FString::Printf(TEXT("BLD_D%d_%03d"), DIdx + 1, k + 1);
			Lot.DistrictId = static_cast<EMurimDistrictId>(DIdx);
			Lot.bModular = true;
			Lot.bOpenStorefront = (RemainingStorefronts > 0);
			if (Lot.bOpenStorefront)
			{
				--RemainingStorefronts;
			}
			// Continuous street-facing yaw (never 90-deg axis grid)
			Lot.YawDeg = 12.5 + static_cast<double>((GlobalIdx % 7) * 11);
			Lot.HalfLengthCm = 400.0;
			Lot.StreetCorridorId = TEXT("CORR_Main");
			Lot.CorridorProjCm = static_cast<double>(GlobalIdx) * 500.0;
			OutLots.Add(Lot);

			if (!Lot.bOpenStorefront)
			{
				FMurimV3DoorRecord Door;
				Door.DoorId = Lot.Id + TEXT("_Door_01");
				Door.BuildingId = Lot.Id;
				Door.FromSpace = TEXT("PUB_Street");
				Door.ToSpace = Lot.Id + TEXT("_Sp_01");
				OutDoors.Add(Door);
			}
			++GlobalIdx;
		}
	}

	FMurimV3CorridorSpanRecord Corr;
	Corr.CorridorId = TEXT("CORR_Main");
	Corr.TotalLengthCm = 339.0 * 500.0;
	OutCorridors = {Corr};
}
} // namespace

// T-CORE-19: v0.2.2 schemaVersion 3 city counts, open-storefront exclusion, <= 35 m gap, and continuous yaw.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCityV3T19Test,
                                 "MurimCore.City.T_CORE_19_V3CountsOpenStorefrontsConnectivesAndCorridors",
                                 GMurimV3CoreTestFlags)

bool FMurimCityV3T19Test::RunTest(const FString& Parameters)
{
	FMurimV3DatasetSummary Summary;
	TArray<FMurimV3LotRecord> Lots;
	TArray<FMurimV3DoorRecord> Doors;
	TArray<FMurimV3CorridorSpanRecord> Corridors;
	BuildValidV3Fixture(Summary, Lots, Doors, Corridors);

	const FMurimConfigValidationResult OkRes = MurimCityV3Validator::ValidateDataset(Summary, Lots, Doors, Corridors);
	TestTrue(TEXT("T-CORE-19 Valid 340/114/60/204/130/16 v3 dataset passes"), OkRes.bValid);

	// 1. Reject working door targeting OpenStorefront primary bay.
	TArray<FMurimV3DoorRecord> BadDoors = Doors;
	FMurimV3DoorRecord IllegalSfDoor;
	IllegalSfDoor.DoorId = TEXT("Illegal_SF_Door");
	IllegalSfDoor.BuildingId = Lots[0].Id; // OpenStorefront
	IllegalSfDoor.FromSpace = TEXT("PUB_Market");
	IllegalSfDoor.ToSpace = Lots[0].Id + TEXT("_Sp_01");
	BadDoors.Add(IllegalSfDoor);
	TestFalse(TEXT("T-CORE-19 Door targeting OpenStorefront primary bay rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, BadDoors, Corridors).bValid);

	// 2. Reject corridor gap > 3500 cm.
	TArray<FMurimV3CorridorSpanRecord> BadCorridors = Corridors;
	BadCorridors[0].TotalLengthCm += 5000.0;
	TestFalse(TEXT("T-CORE-19 Street corridor unbuilt gap > 3500 cm rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, Doors, BadCorridors).bValid);

	// 3. Reject cyclic 90-deg axis-aligned rows.
	TArray<FMurimV3LotRecord> AxisLots = Lots;
	for (int32 i = 0; i < AxisLots.Num(); ++i)
	{
		AxisLots[i].YawDeg = static_cast<double>((i % 4) * 90);
	}
	TestFalse(TEXT("T-CORE-19 Cyclic 90-deg modular grid rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, AxisLots, Doors, Corridors).bValid);

	// 4. Reject district census / connective / stall / scene / cover cap violations.
	FMurimV3DatasetSummary BadSummary = Summary;
	BadSummary.StandingByDistrict[0] = 53;
	TestFalse(TEXT("T-CORE-19 District census mismatch rejected"),
	          MurimCityV3Validator::ValidateDataset(BadSummary, Lots, Doors, Corridors).bValid);

	BadSummary = Summary;
	BadSummary.ConnectiveCount = 48;
	TestFalse(TEXT("T-CORE-19 Connective count != 60 rejected"),
	          MurimCityV3Validator::ValidateDataset(BadSummary, Lots, Doors, Corridors).bValid);

	BadSummary = Summary;
	BadSummary.StallCount = 200;
	TestFalse(TEXT("T-CORE-19 Stall count != 204 rejected"),
	          MurimCityV3Validator::ValidateDataset(BadSummary, Lots, Doors, Corridors).bValid);

	BadSummary = Summary;
	BadSummary.SceneCount = 72;
	TestFalse(TEXT("T-CORE-19 Scene count != 130 rejected"),
	          MurimCityV3Validator::ValidateDataset(BadSummary, Lots, Doors, Corridors).bValid);

	BadSummary = Summary;
	BadSummary.CoverBoxCount = 4097;
	TestFalse(TEXT("T-CORE-19 CoverBoxCount > 4096 rejected"),
	          MurimCityV3Validator::ValidateDataset(BadSummary, Lots, Doors, Corridors).bValid);

	return !HasAnyErrors();
}
