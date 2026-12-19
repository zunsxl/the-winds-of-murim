#include "Misc/AutomationTest.h"
#include "MurimCityV3Validator.h"

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
namespace
{
constexpr EAutomationTestFlags GMurimV3CoreTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

void PopulateValidV3Summary(FMurimV3DatasetSummary& OutSummary)
{
	using Cfg = FMurimCityV3CountsConfig;
	OutSummary = FMurimV3DatasetSummary{};
	OutSummary.SchemaVersion = Cfg::SchemaVersion;
	OutSummary.StandingCount = Cfg::ExpectedStandingBuildings;
	OutSummary.TotalLotCount = Cfg::ExpectedTotalLots;
	OutSummary.RoomCount = Cfg::ExpectedRooms;
	for (int32 DIdx = 0; DIdx < Cfg::DistrictCount; ++DIdx)
	{
		OutSummary.StandingByDistrict[DIdx] = Cfg::ExpectedStandingByDistrict[DIdx];
	}
	OutSummary.OpenStorefrontCount = Cfg::ExpectedOpenStorefronts;
	OutSummary.WorkingDoorCount = Cfg::ExpectedWorkingDoors;
	OutSummary.ConnectiveCount = Cfg::ExpectedConnectives;
	OutSummary.UniqueConnectiveDesignCount = Cfg::ExpectedUniqueConnectiveDesigns;
	OutSummary.StallCount = Cfg::ExpectedStalls;
	OutSummary.SceneCount = Cfg::ExpectedScenes;
	OutSummary.CoverBoxCount = Cfg::ExpectedCoverBoxes;
	OutSummary.MotionCategoryCount = Cfg::ExpectedMotionCategories;
	OutSummary.D2TotalLotCount = Cfg::ExpectedD2TotalLots;
	OutSummary.D2RoomCount = Cfg::ExpectedD2Rooms;
	OutSummary.D2OpenStorefrontCount = Cfg::ExpectedD2OpenStorefronts;
	OutSummary.D2WorkingDoorCount = Cfg::ExpectedD2WorkingDoors;
	OutSummary.D2GroundLinkCount = Cfg::ExpectedD2GroundLinks;
	OutSummary.D2ConnectiveCount = Cfg::ExpectedD2Connectives;
	OutSummary.D2StallCount = Cfg::ExpectedD2Stalls;
	OutSummary.D2SceneCount = Cfg::ExpectedD2Scenes;
	OutSummary.D2CoverBoxCount = Cfg::ExpectedD2CoverBoxes;
	OutSummary.D5TotalLotCount = Cfg::ExpectedD5TotalLots;
	OutSummary.D5RoomCount = Cfg::ExpectedD5Rooms;
	OutSummary.D5OpenStorefrontCount = Cfg::ExpectedD5OpenStorefronts;
	OutSummary.D5WorkingDoorCount = Cfg::ExpectedD5WorkingDoors;
	OutSummary.D5GroundLinkCount = Cfg::ExpectedD5GroundLinks;
	OutSummary.D5ConnectiveCount = Cfg::ExpectedD5Connectives;
	OutSummary.D5StallCount = Cfg::ExpectedD5Stalls;
	OutSummary.D5SceneCount = Cfg::ExpectedD5Scenes;
	OutSummary.D5CoverBoxCount = Cfg::ExpectedD5CoverBoxes;
}

void BuildValidV3Fixture(FMurimV3DatasetSummary& OutSummary, TArray<FMurimV3LotRecord>& OutLots,
                         TArray<FMurimV3DoorRecord>& OutDoors, TArray<FMurimV3CorridorSpanRecord>& OutCorridors)
{
	using Cfg = FMurimCityV3CountsConfig;
	PopulateValidV3Summary(OutSummary);

	OutLots.Reset();
	OutLots.Reserve(Cfg::ExpectedStandingBuildings);
	OutDoors.Reset();
	OutDoors.Reserve(Cfg::ExpectedWorkingDoors);

	const int32 StorefrontsByDistrict[Cfg::DistrictCount] = {22, 57, 4, 30, 14, 6};
	const int32 WorkingDoorLots = Cfg::ExpectedStandingBuildings - Cfg::ExpectedOpenStorefronts;
	int32 RemainingUpperSfDoors = Cfg::ExpectedWorkingDoors - WorkingDoorLots;
	int32 GlobalIdx = 0;
	for (int32 DIdx = 0; DIdx < Cfg::DistrictCount; ++DIdx)
	{
		const int32 DCount = Cfg::ExpectedStandingByDistrict[DIdx];
		int32 RemainingSf = StorefrontsByDistrict[DIdx];
		for (int32 k = 0; k < DCount; ++k)
		{
			FMurimV3LotRecord Lot;
			Lot.Id = FString::Printf(TEXT("BLD_D%d_%03d"), DIdx + 1, k + 1);
			Lot.DistrictId = static_cast<EMurimDistrictId>(DIdx);
			Lot.bModular = true;
			Lot.bOpenStorefront = (RemainingSf > 0);
			if (Lot.bOpenStorefront)
			{
				--RemainingSf;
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
			else if (RemainingUpperSfDoors > 0)
			{
				// Upper-floor working door on multi-floor OpenStorefront (never targets primary bay)
				FMurimV3DoorRecord UpperDoor;
				UpperDoor.DoorId = Lot.Id + TEXT("_UpperDoor_01");
				UpperDoor.BuildingId = Lot.Id;
				UpperDoor.FromSpace = Lot.Id + TEXT("_Sp_01");
				UpperDoor.ToSpace = Lot.Id + TEXT("_Sp_02");
				OutDoors.Add(UpperDoor);
				--RemainingUpperSfDoors;
			}
			++GlobalIdx;
		}
	}

	FMurimV3CorridorSpanRecord Corr;
	Corr.CorridorId = TEXT("CORR_Main");
	Corr.TotalLengthCm = static_cast<double>(Cfg::ExpectedStandingBuildings - 1) * 500.0;
	OutCorridors = {Corr};
}

void VerifyCountRejectionsT19(FAutomationTestBase& Test, const FMurimV3DatasetSummary& Summary,
                              const TArray<FMurimV3LotRecord>& Lots, const TArray<FMurimV3DoorRecord>& Doors,
                              const TArray<FMurimV3CorridorSpanRecord>& Corridors)
{
	auto RejectMutated = [&](const TCHAR* Desc, auto Mutator)
	{
		FMurimV3DatasetSummary Bad = Summary;
		Mutator(Bad);
		Test.TestFalse(Desc, MurimCityV3Validator::ValidateDataset(Bad, Lots, Doors, Corridors).bValid);
	};

	RejectMutated(TEXT("T-CORE-19 District D2 standing != 98 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[1] = 82; });
	RejectMutated(TEXT("T-CORE-19 District D5 standing != 110 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[4] = 92; });
	RejectMutated(TEXT("T-CORE-19 TotalLotCount != 379 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.TotalLotCount = 361; });
	RejectMutated(TEXT("T-CORE-19 RoomCount != 724 rejected"), [](FMurimV3DatasetSummary& S) { S.RoomCount = 690; });
	RejectMutated(TEXT("T-CORE-19 OpenStorefrontCount != 133 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.OpenStorefrontCount = 123; });
	RejectMutated(TEXT("T-CORE-19 WorkingDoorCount != 369 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.WorkingDoorCount = 353; });
	RejectMutated(TEXT("T-CORE-19 ConnectiveCount != 84 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ConnectiveCount = 70; });
	RejectMutated(TEXT("T-CORE-19 UniqueConnectiveDesignCount != 63 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.UniqueConnectiveDesignCount = 61; });
	RejectMutated(TEXT("T-CORE-19 StallCount != 230 rejected"), [](FMurimV3DatasetSummary& S) { S.StallCount = 220; });
	RejectMutated(TEXT("T-CORE-19 SceneCount != 162 rejected"), [](FMurimV3DatasetSummary& S) { S.SceneCount = 142; });
	RejectMutated(TEXT("T-CORE-19 CoverBoxCount != 414 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxCount = 394; });
	RejectMutated(TEXT("T-CORE-19 CoverBoxCount > 4096 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxCount = 4097; });
	RejectMutated(TEXT("T-CORE-19 D2 ground links != 24 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D2GroundLinkCount = 18; });
	RejectMutated(TEXT("T-CORE-19 D2 scenes != 44 rejected"), [](FMurimV3DatasetSummary& S) { S.D2SceneCount = 32; });
	RejectMutated(TEXT("T-CORE-19 D2 cover boxes != 109 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D2CoverBoxCount = 90; });
	RejectMutated(TEXT("T-CORE-19 D5 total lots != 110 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5TotalLotCount = 92; });
	RejectMutated(TEXT("T-CORE-19 D5 rooms != 206 rejected"), [](FMurimV3DatasetSummary& S) { S.D5RoomCount = 172; });
	RejectMutated(TEXT("T-CORE-19 D5 open storefronts != 14 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5OpenStorefrontCount = 4; });
	RejectMutated(TEXT("T-CORE-19 D5 working doors != 108 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5WorkingDoorCount = 92; });
	RejectMutated(TEXT("T-CORE-19 D5 ground links != 11 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5GroundLinkCount = 3; });
	RejectMutated(TEXT("T-CORE-19 D5 connectives != 22 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5ConnectiveCount = 8; });
	RejectMutated(TEXT("T-CORE-19 D5 stalls != 24 rejected"), [](FMurimV3DatasetSummary& S) { S.D5StallCount = 14; });
	RejectMutated(TEXT("T-CORE-19 D5 scenes != 44 rejected"), [](FMurimV3DatasetSummary& S) { S.D5SceneCount = 24; });
	RejectMutated(TEXT("T-CORE-19 D5 cover boxes != 112 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.D5CoverBoxCount = 92; });
}
} // namespace

// T-CORE-19: v0.2.13 schemaVersion 3 city counts, <= 64 KiB page cap, SHA-256, open-storefront exclusion, and yaw.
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
	TestTrue(TEXT("T-CORE-19 Valid v0.2.13 374/379/724/133/369/84/63/230/162/414 dataset passes"), OkRes.bValid);

	// 1. Page envelope validation (SP-5 <= 65536 B, schemaVersion 3, SHA-256 hex digest).
	const FString ValidSha(TEXT("b767d5e8b37f095f50ec98fb80deadeaf9da502f75df0f3e6c80bd905a232807"));
	TestTrue(TEXT("T-CORE-19 65536 B schemaVersion 3 SHA-256 page passes"),
	         MurimCityV3Validator::ValidatePageEnvelope(65536, 3, ValidSha).bValid);
	TestFalse(TEXT("T-CORE-19 Oversized 65537 B page rejected (SP-5)"),
	          MurimCityV3Validator::ValidatePageEnvelope(65537, 3, ValidSha).bValid);
	TestFalse(TEXT("T-CORE-19 Wrong schemaVersion 2 page rejected"),
	          MurimCityV3Validator::ValidatePageEnvelope(1024, 2, ValidSha).bValid);
	TestFalse(TEXT("T-CORE-19 Invalid SHA-256 digest rejected"),
	          MurimCityV3Validator::ValidatePageEnvelope(1024, 3, TEXT("not-a-sha256")).bValid);

	// 2. Reject working door targeting OpenStorefront primary bay.
	TArray<FMurimV3DoorRecord> BadDoors = Doors;
	BadDoors[0].DoorId = TEXT("Illegal_SF_Door");
	BadDoors[0].BuildingId = Lots[0].Id; // OpenStorefront
	BadDoors[0].FromSpace = TEXT("PUB_Market");
	BadDoors[0].ToSpace = Lots[0].Id + TEXT("_Sp_01");
	TestFalse(TEXT("T-CORE-19 Door targeting OpenStorefront primary bay rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, BadDoors, Corridors).bValid);

	// 3. Reject corridor gap > 3500 cm.
	TArray<FMurimV3CorridorSpanRecord> BadCorridors = Corridors;
	BadCorridors[0].TotalLengthCm += 5000.0;
	TestFalse(TEXT("T-CORE-19 Street corridor unbuilt gap > 3500 cm rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, Doors, BadCorridors).bValid);

	// 4. Reject cyclic 90-deg axis-aligned rows.
	TArray<FMurimV3LotRecord> AxisLots = Lots;
	for (int32 i = 0; i < AxisLots.Num(); ++i)
	{
		AxisLots[i].YawDeg = static_cast<double>((i % 4) * 90);
	}
	TestFalse(TEXT("T-CORE-19 Cyclic 90-deg modular grid rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, AxisLots, Doors, Corridors).bValid);

	// 5. Reject city-wide and D2 census / cover cap violations.
	VerifyCountRejectionsT19(*this, Summary, Lots, Doors, Corridors);

	return !HasAnyErrors();
}
#endif
