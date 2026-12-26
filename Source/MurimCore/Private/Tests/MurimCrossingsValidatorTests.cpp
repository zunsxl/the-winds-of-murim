#include "Misc/AutomationTest.h"
#include "MurimCrossingsValidator.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags CrossingsCoreFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

/** A synthetic city with the drawing's census, laid out on a wide grid. */
TArray<FMurimCrossingsLot> MakeLots()
{
	using FCensus = FMurimCrossingsCensus;
	TArray<FMurimCrossingsLot> Lots;
	for (int32 District = 0; District < FCensus::DistrictCount; ++District)
	{
		for (int32 Idx = 0; Idx < FCensus::LotsByDistrict[District]; ++Idx)
		{
			const int32 Serial = Lots.Num();
			FMurimCrossingsLot Lot;
			Lot.Id = FString::Printf(TEXT("D%d-%02d"), District + 1, Idx + 1);
			Lot.District = static_cast<EMurimDistrictId>(District);
			Lot.Storeys = Serial < FCensus::LotsByStoreys[0] ? 1
			              : Serial < FCensus::LotsByStoreys[0] + FCensus::LotsByStoreys[1] ? 2 : 3;
			Lot.bLandmark = Serial < FCensus::LandmarkLots;
			Lot.CenterXCm = -15000.0 + 2000.0 * (Serial % 16);
			Lot.CenterYCm = -15000.0 + 2000.0 * (Serial / 16);
			Lot.FloorZCm = 400.0;
			Lot.YawDeg = 7.0 * (Serial % 5);
			Lot.HalfWidthCm = 500.0;
			Lot.HalfDepthCm = 600.0;
			Lots.Add(MoveTemp(Lot));
		}
	}
	return Lots;
}

TArray<FMurimCoverBox> MakeCover(const TArray<FMurimCrossingsLot>& Lots)
{
	TArray<FMurimCoverBox> Cover;
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		Cover.Add(FMurimCoverBox{Lot.CenterXCm - 300.0, Lot.CenterYCm - 300.0, 390.0, Lot.CenterXCm + 300.0,
		                         Lot.CenterYCm + 300.0, 800.0});
	}
	return Cover;
}

TArray<FMurimCrossingsDoor> MakeDoors(const TArray<FMurimCrossingsLot>& Lots)
{
	TArray<FMurimCrossingsDoor> Doors;
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		Doors.Add(FMurimCrossingsDoor{Lot.Id + TEXT("_Door_01"), Lot.Id, Lot.CenterXCm, Lot.CenterYCm + 590.0,
		                              Lot.FloorZCm, 180.0});
	}
	return Doors;
}
} // namespace

// T-CORE-20: census, cover and door rules of the crossings city.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsCensusTest, "MurimCore.City.T_CORE_20_CrossingsCensusCoverAndDoors",
                                 CrossingsCoreFlags)
bool FMurimCrossingsCensusTest::RunTest(const FString& Parameters)
{
	const TArray<FMurimCrossingsLot> Good = MakeLots();
	TestTrue(TEXT("The drawing's census passes"), MurimCrossingsValidator::ValidateLots(Good).bValid);

	TArray<FMurimCrossingsLot> Lots = Good;
	Lots.Pop();
	TestFalse(TEXT("A missing lot fails"), MurimCrossingsValidator::ValidateLots(Lots).bValid);
	Lots = Good;
	Lots[5].Id = Lots[6].Id;
	TestFalse(TEXT("A repeated ID fails"), MurimCrossingsValidator::ValidateLots(Lots).bValid);
	Lots = Good;
	Lots[0].District = EMurimDistrictId::D6_HarborShrine;
	TestFalse(TEXT("A lot in the wrong district fails"), MurimCrossingsValidator::ValidateLots(Lots).bValid);
	Lots = Good;
	Lots[1].CenterXCm = Lots[0].CenterXCm + 100.0;
	Lots[1].CenterYCm = Lots[0].CenterYCm;
	TestFalse(TEXT("Stacked buildings fail"), MurimCrossingsValidator::ValidateLots(Lots).bValid);
	Lots = Good;
	Lots[0].Storeys = 2;
	TestFalse(TEXT("An extra storey fails"), MurimCrossingsValidator::ValidateLots(Lots).bValid);

	TArray<FMurimCoverBox> Cover = MakeCover(Good);
	TestTrue(TEXT("Covered lots pass"), MurimCrossingsValidator::ValidateCover(Good, Cover).bValid);
	Cover.RemoveAt(40);
	TestFalse(TEXT("A roofless lot fails"), MurimCrossingsValidator::ValidateCover(Good, Cover).bValid);

	TArray<FString> Closed;
	TArray<FMurimCrossingsDoor> Doors = MakeDoors(Good);
	TestTrue(TEXT("One door each passes"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	TestEqual(TEXT("Every lot can be entered"), Closed.Num(), 0);
	Doors[3].ClearOpeningCm = 120.0;
	MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed);
	TestTrue(TEXT("A narrow door is no entrance"), Closed.Num() == 1 && Closed[0] == Good[3].Id);
	FMurimCrossingsDoor Pair = Doors[3];
	Pair.Id = Good[3].Id + TEXT("_Door_02");
	Pair.XCm += 120.0;
	Doors.Add(Pair);
	MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed);
	TestEqual(TEXT("Two sliding panels side by side make one wide entrance"), Closed.Num(), 0);
	Doors.Pop();
	Doors[3].XCm += 5000.0;
	TestFalse(TEXT("A door away from its lot fails"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	Doors = MakeDoors(Good);
	Doors[8].Id = Doors[9].Id;
	TestFalse(TEXT("A repeated door ID fails"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	Doors = MakeDoors(Good);
	Doors[8].LotId = TEXT("D9-01");
	TestFalse(TEXT("A door on no lot fails"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	return true;
}

#endif
