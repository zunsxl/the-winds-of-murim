#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimCrossingsValidator.h"
#include <limits>

namespace MurimCrossingsValidatorTests
{
constexpr EAutomationTestFlags CrossingsCoreFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

// A synthetic city with the drawing's census, laid out on a wide grid.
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
			              : Serial < FCensus::LotsByStoreys[0] + FCensus::LotsByStoreys[1] ? 2
			                                                                              : 3;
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
} // namespace MurimCrossingsValidatorTests

// T-CORE-20: census, cover and door rules of the crossings city.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsCensusTest, "MurimCore.City.T_CORE_20_CrossingsCensusCoverAndDoors",
                                 MurimCrossingsValidatorTests::CrossingsCoreFlags)

bool FMurimCrossingsCensusTest::RunTest(const FString& Parameters)
{
	using namespace MurimCrossingsValidatorTests;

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
	TestFalse(TEXT("A door away from its lot fails"),
	          MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	Doors = MakeDoors(Good);
	Doors[8].Id = Doors[9].Id;
	TestFalse(TEXT("A repeated door ID fails"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	Doors = MakeDoors(Good);
	Doors[8].LotId = TEXT("D9-01");
	TestFalse(TEXT("A door on no lot fails"), MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCrossingsEdgeAndBoundaryTest,
                                 "MurimCore.City.CrossingsValidatorEdgeAndBoundaryBranches",
                                 MurimCrossingsValidatorTests::CrossingsCoreFlags)

bool FMurimCrossingsEdgeAndBoundaryTest::RunTest(const FString& Parameters)
{
	using namespace MurimCrossingsValidatorTests;
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const TArray<FMurimCrossingsLot> Good = MakeLots();

	// 1. ValidateLots: empty array, all 6 impossible geometry/district terms, landmark count, ID prefix mismatch,
	// rotated overlap, and exact touching DistanceToFootprint == 0 boundary.
	TestFalse(TEXT("ValidateLots rejects empty lot list"), MurimCrossingsValidator::ValidateLots({}).bValid);

	auto RejectImpossible = [&](const TCHAR* Desc, auto Mutator)
	{
		TArray<FMurimCrossingsLot> Mut = Good;
		Mutator(Mut[0]);
		const FMurimConfigValidationResult Res = MurimCrossingsValidator::ValidateLots(Mut);
		TestFalse(Desc, Res.bValid);
		TestTrue(*FString::Printf(TEXT("%s emits impossible size/floor/district warning"), Desc),
		         Res.Warnings.ContainsByPredicate(
		             [](const FString& W) { return W.Contains(TEXT("impossible size, floor or district")); }));
	};
	RejectImpossible(TEXT("District >= Count rejected"),
	                 [](FMurimCrossingsLot& L) { L.District = EMurimDistrictId::Count; });
	RejectImpossible(TEXT("Storeys == 0 rejected"), [](FMurimCrossingsLot& L) { L.Storeys = 0; });
	RejectImpossible(TEXT("Storeys == 4 rejected"), [](FMurimCrossingsLot& L) { L.Storeys = 4; });
	RejectImpossible(TEXT("HalfWidthCm == 0 rejected"), [](FMurimCrossingsLot& L) { L.HalfWidthCm = 0.0; });
	RejectImpossible(TEXT("HalfWidthCm < 0 rejected"), [](FMurimCrossingsLot& L) { L.HalfWidthCm = -10.0; });
	RejectImpossible(TEXT("HalfDepthCm == 0 rejected"), [](FMurimCrossingsLot& L) { L.HalfDepthCm = 0.0; });
	RejectImpossible(TEXT("HalfDepthCm < 0 rejected"), [](FMurimCrossingsLot& L) { L.HalfDepthCm = -10.0; });
	RejectImpossible(TEXT("FloorZCm == 0 rejected"), [](FMurimCrossingsLot& L) { L.FloorZCm = 0.0; });
	RejectImpossible(TEXT("FloorZCm < 0 rejected"), [](FMurimCrossingsLot& L) { L.FloorZCm = -5.0; });

	// Landmark count mismatch (7 and 9 != 8).
	TArray<FMurimCrossingsLot> FewerLandmarks = Good;
	FewerLandmarks[0].bLandmark = false;
	const FMurimConfigValidationResult FewLmRes = MurimCrossingsValidator::ValidateLots(FewerLandmarks);
	TestFalse(TEXT("7 landmarks fails"), FewLmRes.bValid);
	TestTrue(TEXT("Landmark count warning emitted"),
	         FewLmRes.Warnings.ContainsByPredicate([](const FString& W) { return W.Contains(TEXT("Landmark lots")); }));

	TArray<FMurimCrossingsLot> ExtraLandmarks = Good;
	ExtraLandmarks[8].bLandmark = true;
	TestFalse(TEXT("9 landmarks fails"), MurimCrossingsValidator::ValidateLots(ExtraLandmarks).bValid);

	// ID prefix mismatch alone (counts & uniqueness stay valid).
	TArray<FMurimCrossingsLot> BadPrefix = Good;
	BadPrefix[0].Id = TEXT("X1-01");
	const FMurimConfigValidationResult PrefixRes = MurimCrossingsValidator::ValidateLots(BadPrefix);
	TestFalse(TEXT("Lot ID prefix mismatch fails"), PrefixRes.bValid);
	TestTrue(TEXT("District filing warning emitted"),
	         PrefixRes.Warnings.ContainsByPredicate(
	             [](const FString& W) { return W.Contains(TEXT("filed under district 1")); }));

	// Rotated footprint overlap (YawDeg = 90 rotates HalfWidth=800 onto world Y and HalfDepth=200 onto world X).
	TArray<FMurimCrossingsLot> RotLots = Good;
	RotLots[0].YawDeg = 90.0;
	RotLots[0].HalfWidthCm = 800.0;
	RotLots[0].HalfDepthCm = 200.0;
	RotLots[1].YawDeg = 0.0;
	RotLots[1].HalfWidthCm = 100.0;
	RotLots[1].HalfDepthCm = 100.0;
	RotLots[1].CenterXCm = RotLots[0].CenterXCm;
	RotLots[1].CenterYCm = RotLots[0].CenterYCm + 500.0; // Inside rotated long axis (500 < 800)
	const FMurimConfigValidationResult RotOverlapRes = MurimCrossingsValidator::ValidateLots(RotLots);
	TestFalse(TEXT("Rotated footprint overlap detected"), RotOverlapRes.bValid);
	TestTrue(TEXT("Overlap warning emitted"),
	         RotOverlapRes.Warnings.ContainsByPredicate([](const FString& W) { return W.Contains(TEXT("covers the centre")); }));

	// Same distance along unrotated X axis (500 > 200) does NOT overlap when YawDeg == 90.
	RotLots[1].CenterXCm = RotLots[0].CenterXCm + 500.0;
	RotLots[1].CenterYCm = RotLots[0].CenterYCm;
	TestTrue(TEXT("Rotated footprint non-overlap along short axis accepted"),
	         MurimCrossingsValidator::ValidateLots(RotLots).bValid);

	// Exact touching boundary DistanceToFootprint == 0.0 passes; -0.1 fails.
	TArray<FMurimCrossingsLot> TouchLots = Good;
	TouchLots[0].YawDeg = 0.0;
	TouchLots[0].HalfWidthCm = 500.0;
	TouchLots[0].HalfDepthCm = 600.0;
	TouchLots[1].YawDeg = 0.0;
	TouchLots[1].HalfWidthCm = 500.0;
	TouchLots[1].HalfDepthCm = 600.0;
	TouchLots[1].CenterXCm = TouchLots[0].CenterXCm + 500.0; // Distance == 0.0
	TouchLots[1].CenterYCm = TouchLots[0].CenterYCm;
	TestTrue(TEXT("Touching boundary DistanceToFootprint == 0.0 passes"),
	         MurimCrossingsValidator::ValidateLots(TouchLots).bValid);
	TouchLots[1].CenterXCm = TouchLots[0].CenterXCm + 499.9; // Distance == -0.1 < 0
	TestFalse(TEXT("DistanceToFootprint == -0.1 fails"), MurimCrossingsValidator::ValidateLots(TouchLots).bValid);

	// 2. ValidateCover: Grid.Build failure paths (empty, NaN, inverted, RoofZ>6000) and exact FloorZ+160 eye boundary.
	const FMurimConfigValidationResult EmptyCoverRes = MurimCrossingsValidator::ValidateCover(Good, {});
	TestFalse(TEXT("ValidateCover rejects empty cover list"), EmptyCoverRes.bValid);
	TestTrue(TEXT("ValidateCover reports Grid.Build rejection"),
	         EmptyCoverRes.Warnings.ContainsByPredicate(
	             [](const FString& W) { return W.Contains(TEXT("Shelter grid rejected")); }));

	TArray<FMurimCoverBox> BadCover = MakeCover(Good);
	BadCover[0].MaxXCm = QuietNaN;
	TestFalse(TEXT("ValidateCover rejects NaN cover box via Grid.Build"),
	          MurimCrossingsValidator::ValidateCover(Good, BadCover).bValid);

	BadCover = MakeCover(Good);
	BadCover[0].MinXCm = BadCover[0].MaxXCm + 10.0;
	TestFalse(TEXT("ValidateCover rejects inverted cover box via Grid.Build"),
	          MurimCrossingsValidator::ValidateCover(Good, BadCover).bValid);

	BadCover = MakeCover(Good);
	BadCover[0].RoofZCm = 6001.0;
	TestFalse(TEXT("ValidateCover rejects RoofZ > 6000 via Grid.Build"),
	          MurimCrossingsValidator::ValidateCover(Good, BadCover).bValid);

	// Exact EyeAboveFloorCm (FloorZ + 160.0 = 560.0) boundary.
	TArray<FMurimCoverBox> EyeCover = MakeCover(Good);
	EyeCover[0].FloorZCm = 390.0;
	EyeCover[0].RoofZCm = Good[0].FloorZCm + 160.0; // 560.0 inclusive -> passes
	TestTrue(TEXT("ValidateCover passes at exact RoofZ == FloorZ + 160.0"),
	         MurimCrossingsValidator::ValidateCover(Good, EyeCover).bValid);
	EyeCover[0].RoofZCm = Good[0].FloorZCm + 159.9; // 559.9 < 560.0 -> fails
	TestFalse(TEXT("ValidateCover fails at RoofZ == FloorZ + 159.9"),
	          MurimCrossingsValidator::ValidateCover(Good, EyeCover).bValid);
	EyeCover[0].FloorZCm = Good[0].FloorZCm + 160.1;
	EyeCover[0].RoofZCm = 800.0;
	TestFalse(TEXT("ValidateCover fails when Cover.FloorZ > Lot.FloorZ + 160.0"),
	          MurimCrossingsValidator::ValidateCover(Good, EyeCover).bValid);

	// 3. ValidateDoors: pre-dirty OutLotsWithoutEntrance reset, empty Door.Id, bOpenAir exemption, exact 160/400
	// boundaries, paired door ZCm and 12.0/12.1 gap boundaries.
	TArray<FString> Closed = {TEXT("STALE_ENTRY")};
	TArray<FMurimCrossingsDoor> Doors = MakeDoors(Good);
	TestTrue(TEXT("ValidateDoors valid resets pre-dirty OutLotsWithoutEntrance"),
	         MurimCrossingsValidator::ValidateDoors(Good, Doors, Closed).bValid);
	TestEqual(TEXT("OutLotsWithoutEntrance cleared from stale entry"), Closed.Num(), 0);

	// Empty Door.Id rejected.
	TArray<FMurimCrossingsDoor> EmptyIdDoors = Doors;
	EmptyIdDoors[0].Id.Empty();
	const FMurimConfigValidationResult EmptyIdRes = MurimCrossingsValidator::ValidateDoors(Good, EmptyIdDoors, Closed);
	TestFalse(TEXT("Empty Door.Id rejected"), EmptyIdRes.bValid);
	TestTrue(TEXT("Empty Door.Id warning emitted"),
	         EmptyIdRes.Warnings.ContainsByPredicate([](const FString& W) { return W.Contains(TEXT("empty or repeated")); }));

	// bOpenAir exemption: open-air lot without any door is NOT reported in OutLotsWithoutEntrance.
	TArray<FMurimCrossingsLot> OpenAirLots = Good;
	OpenAirLots[2].bOpenAir = true;
	TArray<FMurimCrossingsDoor> OpenAirDoors = MakeDoors(OpenAirLots);
	OpenAirDoors.RemoveAt(2);
	TestTrue(TEXT("Open-air lot without door passes ValidateDoors"),
	         MurimCrossingsValidator::ValidateDoors(OpenAirLots, OpenAirDoors, Closed).bValid);
	TestEqual(TEXT("Open-air lot exempt from OutLotsWithoutEntrance"), Closed.Num(), 0);

	// Exact MinEntranceCm == 160.0 vs 159.9 boundary.
	TArray<FMurimCrossingsDoor> MinWidthDoors = MakeDoors(Good);
	MinWidthDoors[4].ClearOpeningCm = 160.0;
	MurimCrossingsValidator::ValidateDoors(Good, MinWidthDoors, Closed);
	TestEqual(TEXT("Door ClearOpeningCm == 160.0 counts as entrance"), Closed.Num(), 0);
	MinWidthDoors[4].ClearOpeningCm = 159.9;
	MurimCrossingsValidator::ValidateDoors(Good, MinWidthDoors, Closed);
	TestTrue(TEXT("Door ClearOpeningCm == 159.9 does not count as entrance"),
	         Closed.Num() == 1 && Closed[0] == Good[4].Id);

	// Exact MaxEntranceOffsetCm == 400.0 vs 400.1 boundary.
	TArray<FMurimCrossingsLot> AxisLots = Good;
	AxisLots[0].YawDeg = 0.0;
	AxisLots[0].HalfWidthCm = 500.0;
	AxisLots[0].HalfDepthCm = 600.0;
	TArray<FMurimCrossingsDoor> OffsetDoors = MakeDoors(AxisLots);
	OffsetDoors[0].XCm = AxisLots[0].CenterXCm + 900.0; // Distance = 900 - 500 = 400.0
	OffsetDoors[0].YCm = AxisLots[0].CenterYCm;
	TestTrue(TEXT("Door at exact MaxEntranceOffsetCm == 400.0 accepted"),
	         MurimCrossingsValidator::ValidateDoors(AxisLots, OffsetDoors, Closed).bValid);
	OffsetDoors[0].XCm = AxisLots[0].CenterXCm + 900.1; // Distance = 400.1 > 400.0
	TestFalse(TEXT("Door at MaxEntranceOffsetCm == 400.1 rejected"),
	          MurimCrossingsValidator::ValidateDoors(AxisLots, OffsetDoors, Closed).bValid);

	// Paired door PassageWidthCm: exact TouchCm == 12.0 vs 12.1 gap, and different ZCm rejection.
	TArray<FMurimCrossingsDoor> PairDoors = MakeDoors(AxisLots);
	PairDoors[0].XCm = AxisLots[0].CenterXCm;
	PairDoors[0].YCm = AxisLots[0].CenterYCm + 590.0;
	PairDoors[0].ClearOpeningCm = 90.0;
	FMurimCrossingsDoor Mate = PairDoors[0];
	Mate.Id = AxisLots[0].Id + TEXT("_Door_02");
	Mate.XCm = PairDoors[0].XCm + 102.0; // Gap = 102.0 - 0.5*(90+90) = 12.0 <= 12.0 -> 180 >= 160
	PairDoors.Add(Mate);
	MurimCrossingsValidator::ValidateDoors(AxisLots, PairDoors, Closed);
	TestEqual(TEXT("Paired doors at exact 12.0 cm gap combine to pass 160 cm"), Closed.Num(), 0);

	PairDoors.Last().XCm = PairDoors[0].XCm + 102.1; // Gap = 12.1 > 12.0 -> not combined
	MurimCrossingsValidator::ValidateDoors(AxisLots, PairDoors, Closed);
	TestTrue(TEXT("Paired doors at 12.1 cm gap do not combine"), Closed.Num() == 1 && Closed[0] == AxisLots[0].Id);

	PairDoors.Last().XCm = PairDoors[0].XCm + 90.0; // Gap = 0.0, but on a different floor ZCm
	PairDoors.Last().ZCm = PairDoors[0].ZCm + 300.0;
	MurimCrossingsValidator::ValidateDoors(AxisLots, PairDoors, Closed);
	TestTrue(TEXT("Paired doors on different ZCm do not combine"), Closed.Num() == 1 && Closed[0] == AxisLots[0].Id);

	return !HasAnyErrors();
}

#endif
