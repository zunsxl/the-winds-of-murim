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
		OutSummary.TotalLotsByDistrict[DIdx] = Cfg::ExpectedTotalLotsByDistrict[DIdx];
		OutSummary.RoomsByDistrict[DIdx] = Cfg::ExpectedRoomsByDistrict[DIdx];
		OutSummary.OpenStorefrontsByDistrict[DIdx] = Cfg::ExpectedOpenStorefrontsByDistrict[DIdx];
		OutSummary.WorkingDoorsByDistrict[DIdx] = Cfg::ExpectedWorkingDoorsByDistrict[DIdx];
		OutSummary.GroundLinksByDistrict[DIdx] = Cfg::ExpectedGroundLinksByDistrict[DIdx];
		OutSummary.ConnectivesByDistrict[DIdx] = Cfg::ExpectedConnectivesByDistrict[DIdx];
		OutSummary.StallsByDistrict[DIdx] = Cfg::ExpectedStallsByDistrict[DIdx];
		OutSummary.ScenesByDistrict[DIdx] = Cfg::ExpectedScenesByDistrict[DIdx];
		OutSummary.CoverBoxesByDistrict[DIdx] = Cfg::ExpectedCoverBoxesByDistrict[DIdx];
	}
	OutSummary.OpenStorefrontCount = Cfg::ExpectedOpenStorefronts;
	OutSummary.WorkingDoorCount = Cfg::ExpectedWorkingDoors;
	OutSummary.GroundLinkCount = Cfg::ExpectedGroundLinks;
	OutSummary.ConnectiveCount = Cfg::ExpectedConnectives;
	OutSummary.UniqueConnectiveDesignCount = Cfg::ExpectedUniqueConnectiveDesigns;
	OutSummary.StallCount = Cfg::ExpectedStalls;
	OutSummary.SceneCount = Cfg::ExpectedScenes;
	OutSummary.CoverBoxCount = Cfg::ExpectedCoverBoxes;
	OutSummary.MotionCategoryCount = Cfg::ExpectedMotionCategories;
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

	int32 GlobalIdx = 0;
	for (int32 DIdx = 0; DIdx < Cfg::DistrictCount; ++DIdx)
	{
		const int32 DCount = Cfg::ExpectedStandingByDistrict[DIdx];
		int32 RemainingSf = Cfg::ExpectedOpenStorefrontsByDistrict[DIdx];
		const int32 WorkingDoorLots = DCount - RemainingSf;
		int32 RemainingUpperSfDoors = Cfg::ExpectedWorkingDoorsByDistrict[DIdx] - WorkingDoorLots;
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

	// A page at the historical floor is still stale for this release.
	RejectMutated(TEXT("T-CORE-19 D3 at previous room minimum rejected"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              S.RoomsByDistrict[2] = FMurimCityV3CountsConfig::MinRoomsByDistrict[2];
	              });
	RejectMutated(TEXT("T-CORE-19 D4 pre-court doorway count rejected"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              S.WorkingDoorsByDistrict[3] = FMurimCityV3CountsConfig::MinWorkingDoorsByDistrict[3];
	              });
	RejectMutated(TEXT("T-CORE-19 D4 room moved to D3 without changing city total rejected"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              --S.RoomsByDistrict[3];
		              ++S.RoomsByDistrict[2];
	              });
	RejectMutated(TEXT("T-CORE-19 Unregistered surplus door rejected"),
	              [](FMurimV3DatasetSummary& S) { ++S.WorkingDoorCount; });
	RejectMutated(TEXT("T-CORE-19 D3 lot moved to D4 without changing city total rejected"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              --S.TotalLotsByDistrict[2];
		              ++S.TotalLotsByDistrict[3];
	              });
	FMurimV3DatasetSummary Short = Summary;
	Short.RoomsByDistrict[2] = FMurimCityV3CountsConfig::MinRoomsByDistrict[2] - 1;
	Short.RoomCount = FMurimCityV3CountsConfig::MinRooms - 1;
	const auto Result = MurimCityV3Validator::ValidateDataset(Short, Lots, Doors, Corridors);
	Test.TestTrue(TEXT("T-CORE-19 D3 room minimum checked independently"),
	              Result.Warnings.ContainsByPredicate([](const FString& W)
	                                                  { return W.Contains(TEXT("D3 Rooms 121 below minimum 122")); }));
	Test.TestTrue(TEXT("T-CORE-19 City room minimum checked independently"),
	              Result.Warnings.ContainsByPredicate([](const FString& W)
	                                                  { return W.Contains(TEXT("RoomCount 843 below minimum 844")); }));

	RejectMutated(TEXT("T-CORE-19 Prior census still meets the floor but misses the cartway rooms"),
	              [](FMurimV3DatasetSummary& S) { S.RoomCount = 844; });
	RejectMutated(TEXT("T-CORE-19 Older layout without the shipyard streets rejected above the floor"),
	              [](FMurimV3DatasetSummary& S) { S.GroundLinkCount = 81; });
	RejectMutated(TEXT("T-CORE-19 A surplus elsewhere cannot cover a district room deficit"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              S.RoomsByDistrict[0] -= 7;
		              S.RoomsByDistrict[1] += 7;
	              });
	RejectMutated(TEXT("T-CORE-19 Unissued extra D2 door rejected above the floor"),
	              [](FMurimV3DatasetSummary& S) { ++S.WorkingDoorsByDistrict[1]; });
	RejectMutated(TEXT("T-CORE-19 District D1 standing != 71 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[0] = 54; });
	RejectMutated(TEXT("T-CORE-19 District D2 standing != 105 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[1] = 98; });
	RejectMutated(TEXT("T-CORE-19 District D3 standing != 65 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[2] = 52; });
	RejectMutated(TEXT("T-CORE-19 District D4 standing != 72 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[3] = 54; });
	RejectMutated(TEXT("T-CORE-19 District D5 standing != 112 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[4] = 110; });
	RejectMutated(TEXT("T-CORE-19 District D6 standing != 38 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StandingByDistrict[5] = 20; });
	RejectMutated(TEXT("T-CORE-19 TotalLotCount != 536 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.TotalLotCount = 437; });
	RejectMutated(TEXT("T-CORE-19 RoomCount != 987 rejected"), [](FMurimV3DatasetSummary& S) { S.RoomCount = 828; });
	RejectMutated(TEXT("T-CORE-19 OpenStorefrontCount != 237 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.OpenStorefrontCount = 167; });
	RejectMutated(TEXT("T-CORE-19 WorkingDoorCount != 485 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.WorkingDoorCount = 419; });
	RejectMutated(TEXT("T-CORE-19 GroundLinkCount != 87 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.GroundLinkCount = 64; });
	RejectMutated(TEXT("T-CORE-19 ConnectiveCount != 134 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ConnectiveCount = 127; });
	RejectMutated(TEXT("T-CORE-19 UniqueConnectiveDesignCount != 69 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.UniqueConnectiveDesignCount = 63; });
	RejectMutated(TEXT("T-CORE-19 StallCount != 290 rejected"), [](FMurimV3DatasetSummary& S) { S.StallCount = 284; });
	RejectMutated(TEXT("T-CORE-19 SceneCount != 250 rejected"), [](FMurimV3DatasetSummary& S) { S.SceneCount = 242; });
	RejectMutated(TEXT("T-CORE-19 CoverBoxCount != 582 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxCount = 479; });
	RejectMutated(TEXT("T-CORE-19 CoverBoxCount > 4096 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxCount = 4097; });
	RejectMutated(TEXT("T-CORE-19 D1 ground links != 28 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.GroundLinksByDistrict[0] = 17; });
	RejectMutated(TEXT("T-CORE-19 D2 scenes != 63 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ScenesByDistrict[1] = 44; });
	RejectMutated(TEXT("T-CORE-19 D2 cover boxes != 116 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxesByDistrict[1] = 109; });
	RejectMutated(TEXT("T-CORE-19 D3 rooms != 130 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.RoomsByDistrict[2] = 106; });
	RejectMutated(TEXT("T-CORE-19 D3 open storefronts != 20 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.OpenStorefrontsByDistrict[2] = 12; });
	RejectMutated(TEXT("T-CORE-19 D3 working doors != 64 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.WorkingDoorsByDistrict[2] = 53; });
	RejectMutated(TEXT("T-CORE-19 D3 connectives != 21 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ConnectivesByDistrict[2] = 17; });
	RejectMutated(TEXT("T-CORE-19 D3 stalls != 32 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StallsByDistrict[2] = 26; });
	RejectMutated(TEXT("T-CORE-19 D3 scenes != 36 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ScenesByDistrict[2] = 28; });
	RejectMutated(TEXT("T-CORE-19 D3 cover boxes != 73 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.CoverBoxesByDistrict[2] = 59; });
	RejectMutated(TEXT("T-CORE-19 D4 open storefronts != 41 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.OpenStorefrontsByDistrict[3] = 30; });
	RejectMutated(TEXT("T-CORE-19 D5 total lots != 112 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.TotalLotsByDistrict[4] = 110; });
	RejectMutated(TEXT("T-CORE-19 D5 connectives != 25 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.ConnectivesByDistrict[4] = 22; });
	RejectMutated(TEXT("T-CORE-19 D6 working doors != 36 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.WorkingDoorsByDistrict[5] = 21; });
	RejectMutated(TEXT("T-CORE-19 At-floor summary cannot replace the published room count"),
	              [](FMurimV3DatasetSummary& S) { S.RoomCount = FMurimCityV3CountsConfig::MinRooms; });
	RejectMutated(TEXT("T-CORE-19 Unrecorded surplus D6 cover rejected"),
	              [](FMurimV3DatasetSummary& S) { ++S.CoverBoxesByDistrict[5]; });
	RejectMutated(TEXT("T-CORE-19 Moving a room out of D6 leaves the city total unchanged but is rejected"),
	              [](FMurimV3DatasetSummary& S)
	              {
		              --S.RoomsByDistrict[5];
		              ++S.RoomsByDistrict[4];
	              });
	RejectMutated(TEXT("T-CORE-19 D6 stalls != 20 rejected"),
	              [](FMurimV3DatasetSummary& S) { S.StallsByDistrict[5] = 12; });
}
} // namespace

// T-CORE-19: SJ0221 schemaVersion 3 all-six-district city counts, <= 64 KiB page cap, SHA-256, open-storefront
// exclusion, D3 corridor gap <= 15 m, and yaw.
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
	TestTrue(TEXT("T-CORE-19 Valid Shuangjin 531/536/987/237/485/87/134/69/290/250/582 dataset passes"), OkRes.bValid);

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

	// Preserve the summary and the city totals while changing the underlying records.
	BadDoors = Doors;
	BadDoors[0].BuildingId = Lots.Last().Id;
	const auto MovedDoor = MurimCityV3Validator::ValidateDataset(Summary, Lots, BadDoors, Corridors);
	TestFalse(TEXT("T-CORE-19 Working door moved across districts"), MovedDoor.bValid);
	TestTrue(TEXT("T-CORE-19 Computed door count mismatch"),
	         MovedDoor.Warnings.ContainsByPredicate(
	             [](const FString& W) { return W.Contains(TEXT("D1 door records")); }));
	BadDoors = Doors;
	BadDoors[0].DoorId = Doors.Last().DoorId;
	TestFalse(TEXT("T-CORE-19 Repeated door ID"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, BadDoors, Corridors).bValid);

	TArray<FMurimV3LotRecord> BadLots = Lots;
	BadLots[0].bOpenStorefront = false;
	BadLots.Last().bOpenStorefront = true;
	const auto MovedFront = MurimCityV3Validator::ValidateDataset(Summary, BadLots, Doors, Corridors);
	TestFalse(TEXT("T-CORE-19 Open storefront moved across districts"), MovedFront.bValid);
	TestTrue(TEXT("T-CORE-19 Computed storefront count mismatch"),
	         MovedFront.Warnings.ContainsByPredicate(
	             [](const FString& W) { return W.Contains(TEXT("D1 storefront records")); }));
	BadLots = Lots;
	BadLots.Last().Id = Lots[Lots.Num() - 2].Id;
	TestFalse(TEXT("T-CORE-19 Repeated lot ID"),
	          MurimCityV3Validator::ValidateDataset(Summary, BadLots, Doors, Corridors).bValid);

	// 3. Reject corridor gap > 3500 cm and D3 corridor gap > 1500 cm.
	TArray<FMurimV3CorridorSpanRecord> BadCorridors = Corridors;
	BadCorridors[0].TotalLengthCm += 5000.0;
	TestFalse(TEXT("T-CORE-19 Street corridor unbuilt gap > 3500 cm rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, Lots, Doors, BadCorridors).bValid);

	TArray<FMurimV3LotRecord> D3GapLots = Lots;
	for (FMurimV3LotRecord& Lot : D3GapLots)
	{
		if (Lot.DistrictId == EMurimDistrictId::D3_GuildCustoms)
		{
			Lot.StreetCorridorId = TEXT("LNK_D3_GuildWestCross");
		}
	}
	TArray<FMurimV3CorridorSpanRecord> D3BadCorridors = Corridors;
	FMurimV3CorridorSpanRecord D3Corr;
	D3Corr.CorridorId = TEXT("LNK_D3_GuildWestCross");
	D3Corr.TotalLengthCm = D3GapLots.Last().CorridorProjCm + 2500.0;
	D3BadCorridors.Add(D3Corr);
	const FMurimConfigValidationResult D3GapRes =
	    MurimCityV3Validator::ValidateDataset(Summary, D3GapLots, Doors, D3BadCorridors);
	TestFalse(TEXT("T-CORE-19 D3 street corridor unbuilt gap > 1500 cm rejected"), D3GapRes.bValid);
	TestTrue(TEXT("T-CORE-19 D3 corridor gap warning cites LNK_D3_GuildWestCross > 1500 cm"),
	         D3GapRes.Warnings.ContainsByPredicate([](const FString& W)
	                                               { return W.Contains(TEXT("LNK_D3_GuildWestCross")) &&
	                                                        W.Contains(TEXT("1500 cm")); }));

	// 4. Reject cyclic 90-deg axis-aligned rows.
	TArray<FMurimV3LotRecord> AxisLots = Lots;
	for (int32 i = 0; i < AxisLots.Num(); ++i)
	{
		AxisLots[i].YawDeg = static_cast<double>((i % 4) * 90);
	}
	TestFalse(TEXT("T-CORE-19 Cyclic 90-deg modular grid rejected"),
	          MurimCityV3Validator::ValidateDataset(Summary, AxisLots, Doors, Corridors).bValid);

	// 5. Reject city-wide and D1-D6 census / cover cap violations.
	VerifyCountRejectionsT19(*this, Summary, Lots, Doors, Corridors);

	return !HasAnyErrors();
}
#endif
