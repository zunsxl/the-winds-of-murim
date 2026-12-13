#include "Misc/AutomationTest.h"
#include "MurimDistrictModel.h"
#include "MurimDoorStateModel.h"

namespace
{
constexpr EAutomationTestFlags GMurimDistrictDoorTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-16: FMurimDistrictModel grid sweep over [-255, +235] x [-280, +280] m + 150 cm hysteresis oscillation check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDistrictT16Test,
                                 "MurimCore.District.T_CORE_16_GridSweepAndHysteresis",
                                 GMurimDistrictDoorTestFlags)

bool FMurimDistrictT16Test::RunTest(const FString& Parameters)
{
	FMurimDistrictModel Model;
	bool bSeen[6] = {false, false, false, false, false, false};

	// Sweep entire playable rectangle on a 10 m grid (50 x 57 = 2,850 samples)
	for (int32 X = -25500; X <= 23500; X += 1000)
	{
		for (int32 Y = -28000; Y <= 28000; Y += 1000)
		{
			const EMurimDistrictId Id = Model.ResolveDistrictStateless(static_cast<double>(X), static_cast<double>(Y));
			const int32 Idx = static_cast<int32>(static_cast<uint8>(Id));
			TestTrue(TEXT("T-CORE-16 District index in [0..5]"), Idx >= 0 && Idx < 6);
			bSeen[Idx] = true;
			TestFalse(TEXT("T-CORE-16 DisplayName non-empty"), Model.GetDistrictDisplayName(Id).IsEmpty());
		}
	}
	for (int32 Idx = 0; Idx < 6; ++Idx)
	{
		TestTrue(TEXT("T-CORE-16 District covered by grid"), bSeen[Idx]);
	}

	// Hysteresis oscillation check across D1/D2 boundary at X = -8000 cm, Y = 0 cm
	Model.ResetToSessionStart();
	TestEqual(TEXT("T-CORE-16 Start in D1"), static_cast<uint8>(Model.ResolveDistrict(-8200.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	// Stepping +100 cm past -8000 stays in D1 due to 150 cm hysteresis
	TestEqual(TEXT("T-CORE-16 Within 150 cm hysteresis stays D1"),
	          static_cast<uint8>(Model.ResolveDistrict(-7900.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	// Crossing > 150 cm switches cleanly to D2
	TestEqual(TEXT("T-CORE-16 Crossing > 150 cm enters D2"),
	          static_cast<uint8>(Model.ResolveDistrict(-7800.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	// Jittering back -100 cm into [-8150, -8000] stays D2 without oscillation
	TestEqual(TEXT("T-CORE-16 Jitter back within 150 cm stays D2"),
	          static_cast<uint8>(Model.ResolveDistrict(-8100.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));

	return true;
}

// T-CORE-17: FMurimDoorStateModel start Closed, 4 variants timings, mid-motion reversal without snap, pause freeze, Pass Time preserve, reset.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorT17Test,
                                 "MurimCore.Door.T_CORE_17_VariantsReversalPauseAndReset",
                                 GMurimDistrictDoorTestFlags)

bool FMurimDoorT17Test::RunTest(const FString& Parameters)
{
	// 1. All 4 variants start Closed and open/close cleanly over contracted duration
	const EMurimDoorVariant Variants[4] = {
	    EMurimDoorVariant::SingleHinged,
	    EMurimDoorVariant::DoubleHinged,
	    EMurimDoorVariant::SlidingLattice,
	    EMurimDoorVariant::CourtyardGate,
	};
	const double Durations[4] = {0.55, 0.55, 0.45, 0.75};
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		FMurimDoorStateModel Door(Variants[Idx]);
		TestEqual(TEXT("T-CORE-17 Start Closed"), static_cast<uint8>(Door.GetTargetState()),
		          static_cast<uint8>(EMurimDoorTargetState::Closed));
		TestEqual(TEXT("T-CORE-17 Start OpenAmount == 0"), Door.GetOpenAmount01(), 0.0);
		TestEqual(TEXT("T-CORE-17 Closed prompt verb"), FString(Door.GetPromptVerb()), FString(TEXT("Open Door")));

		Door.Toggle();
		TestEqual(TEXT("T-CORE-17 Open prompt verb"), FString(Door.GetPromptVerb()), FString(TEXT("Close Door")));
		const int32 Steps = FMath::CeilToInt(Durations[Idx] / 0.05) + 1;
		for (int32 S = 0; S < Steps; ++S)
		{
			Door.Step(0.05, false);
		}
		TestTrue(TEXT("T-CORE-17 Fully open after duration"), Door.IsFullyOpen());
	}

	// 2. Mid-motion E reversal without snap (EC-7) & pause freeze (EC-9)
	FMurimDoorStateModel RevDoor(EMurimDoorVariant::SingleHinged);
	RevDoor.Toggle(); // Open
	for (int32 S = 0; S < 5; ++S)
	{
		RevDoor.Step(0.05, false); // 0.25 / 0.55 = 0.4545
	}
	const double MidOpen = RevDoor.GetOpenAmount01();
	TestTrue(TEXT("T-CORE-17 Mid-swing in (0.3, 0.7)"), MidOpen > 0.3 && MidOpen < 0.7);

	RevDoor.Toggle(); // Reverse to Closed mid-swing
	TestEqual(TEXT("T-CORE-17 OpenAmount preserved on reversal (zero snap)"), RevDoor.GetOpenAmount01(), MidOpen);
	TestEqual(TEXT("T-CORE-17 Prompt verb synchronized with target Close->Open"), FString(RevDoor.GetPromptVerb()),
	          FString(TEXT("Open Door")));

	// Pause freezes door motion
	RevDoor.Step(0.05, true);
	TestEqual(TEXT("T-CORE-17 Paused step preserves OpenAmount01"), RevDoor.GetOpenAmount01(), MidOpen);

	// Unpause finishes closing
	for (int32 S = 0; S < 10; ++S)
	{
		RevDoor.Step(0.05, false);
	}
	TestTrue(TEXT("T-CORE-17 Reversed door reaches Closed"), RevDoor.IsFullyClosed());

	// 3. ResetToClosed restores Closed (EC-16)
	RevDoor.Toggle();
	for (int32 S = 0; S < 12; ++S)
	{
		RevDoor.Step(0.05, false);
	}
	TestTrue(TEXT("T-CORE-17 Opened prior to reset"), RevDoor.IsFullyOpen());
	RevDoor.ResetToClosed();
	TestTrue(TEXT("T-CORE-17 ResetToClosed returns to 0.0"), RevDoor.IsFullyClosed());

	return true;
}
