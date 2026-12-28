#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimDistrictModel.h"
#include "MurimDoorStateModel.h"
#include <limits>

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

	return !HasAnyErrors();
}

// T-CORE-16: District config/reset contracts, Y-axis & exact +-150 cm hysteresis, 4-side out-of-bounds fallback, display names.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDistrictContractsT16Test,
                                 "MurimCore.District.T_CORE_16_FallbacksBoundariesAndAccessors",
                                 GMurimDistrictDoorTestFlags)

bool FMurimDistrictContractsT16Test::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();
	const double Inf = std::numeric_limits<double>::infinity();

	// 1. Default ctor, GetConfig, HasCurrentDistrict, GetCurrentDistrict
	FMurimDistrictModel DefaultModel;
	TestEqual(TEXT("T-CORE-16 Default SchemaVersion == 1"), DefaultModel.GetConfig().SchemaVersion, 1);
	TestEqual(TEXT("T-CORE-16 Default hysteresis == 150 cm"), DefaultModel.GetConfig().DistrictHysteresisCm, 150.0);
	TestEqual(TEXT("T-CORE-16 Default has 6 districts"), DefaultModel.GetConfig().Districts.Num(), 6);
	TestFalse(TEXT("T-CORE-16 Initial HasCurrentDistrict == false"), DefaultModel.HasCurrentDistrict());
	TestEqual(TEXT("T-CORE-16 Initial GetCurrentDistrict == D1"),
	          static_cast<uint8>(DefaultModel.GetCurrentDistrict()),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));

	// Stateless query must not mutate HasCurrentDistrict or GetCurrentDistrict
	TestEqual(TEXT("T-CORE-16 Stateless D4 lookup"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(10000.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D4_LanternTeahouse));
	TestFalse(TEXT("T-CORE-16 Stateless leaves HasCurrentDistrict false"), DefaultModel.HasCurrentDistrict());
	TestEqual(TEXT("T-CORE-16 Stateless leaves GetCurrentDistrict D1"),
	          static_cast<uint8>(DefaultModel.GetCurrentDistrict()),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));

	// Stateful query updates CurrentDistrict and HasCurrentDistrict
	TestEqual(TEXT("T-CORE-16 Stateful D4 resolve"),
	          static_cast<uint8>(DefaultModel.ResolveDistrict(10000.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D4_LanternTeahouse));
	TestTrue(TEXT("T-CORE-16 HasCurrentDistrict true after ResolveDistrict"), DefaultModel.HasCurrentDistrict());
	TestEqual(TEXT("T-CORE-16 GetCurrentDistrict == D4"),
	          static_cast<uint8>(DefaultModel.GetCurrentDistrict()),
	          static_cast<uint8>(EMurimDistrictId::D4_LanternTeahouse));
	// Stateless lookup after stateful resolve still preserves CurrentDistrict
	TestEqual(TEXT("T-CORE-16 Stateless D6 preserves stateful D4"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(0.0, 22000.0)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	TestEqual(TEXT("T-CORE-16 CurrentDistrict remains D4 after stateless"),
	          static_cast<uint8>(DefaultModel.GetCurrentDistrict()),
	          static_cast<uint8>(EMurimDistrictId::D4_LanternTeahouse));

	// ResetToSessionStart clears HasCurrentDistrict so next resolve ignores prior hysteresis
	DefaultModel.ResetToSessionStart();
	TestFalse(TEXT("T-CORE-16 Reset clears HasCurrentDistrict"), DefaultModel.HasCurrentDistrict());
	TestEqual(TEXT("T-CORE-16 Reset restores CurrentDistrict D1"),
	          static_cast<uint8>(DefaultModel.GetCurrentDistrict()),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	// Idempotent second reset
	DefaultModel.ResetToSessionStart();
	TestFalse(TEXT("T-CORE-16 Double reset keeps HasCurrentDistrict false"), DefaultModel.HasCurrentDistrict());
	// Point (-7900, 0) is inside D2; because HasCurrentDistrict is false, it resolves immediately to D2 (not held in D1)
	TestEqual(TEXT("T-CORE-16 First resolve after reset skips D1 hysteresis"),
	          static_cast<uint8>(DefaultModel.ResolveDistrict(-7900.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));

	// 2. Custom valid config via ctor & Configure, plus invalid config fallbacks
	FMurimDistrictsConfig CustomCfg = FMurimDistrictsConfig::MakeCompiledDefaults();
	CustomCfg.DistrictHysteresisCm = 250.0;
	CustomCfg.Districts[1].DisplayName = TEXT("Custom Canal Market");
	FMurimDistrictModel CustomModel(CustomCfg);
	TestEqual(TEXT("T-CORE-16 Ctor preserves custom hysteresis"), CustomModel.GetConfig().DistrictHysteresisCm, 250.0);
	TestEqual(TEXT("T-CORE-16 Ctor preserves custom display name"),
	          CustomModel.GetDistrictDisplayName(EMurimDistrictId::D2_CanalMarket),
	          FString(TEXT("Custom Canal Market")));

	FMurimDistrictsConfig BadCfg;
	BadCfg.SchemaVersion = 99;
	BadCfg.DistrictHysteresisCm = -50.0;
	FMurimDistrictModel FallbackCtorModel(BadCfg);
	TestEqual(TEXT("T-CORE-16 Invalid ctor config falls back to 150 cm"),
	          FallbackCtorModel.GetConfig().DistrictHysteresisCm, 150.0);
	TestEqual(TEXT("T-CORE-16 Invalid ctor config restores 6 districts"),
	          FallbackCtorModel.GetConfig().Districts.Num(), 6);

	// Configure resets active state and validates bad configs
	CustomModel.ResolveDistrict(19000.0, 0.0);
	TestTrue(TEXT("T-CORE-16 CustomModel active before Configure"), CustomModel.HasCurrentDistrict());
	FMurimDistrictsConfig CustomCfg2 = FMurimDistrictsConfig::MakeCompiledDefaults();
	CustomCfg2.DistrictHysteresisCm = 300.0;
	CustomModel.Configure(CustomCfg2);
	TestFalse(TEXT("T-CORE-16 Configure clears HasCurrentDistrict"), CustomModel.HasCurrentDistrict());
	TestEqual(TEXT("T-CORE-16 Configure updates hysteresis to 300 cm"), CustomModel.GetConfig().DistrictHysteresisCm,
	          300.0);

	FMurimDistrictsConfig DupIdCfg = FMurimDistrictsConfig::MakeCompiledDefaults();
	DupIdCfg.DistrictHysteresisCm = 400.0;
	DupIdCfg.Districts[2].Id = DupIdCfg.Districts[0].Id;
	CustomModel.Configure(DupIdCfg);
	TestEqual(TEXT("T-CORE-16 Invalid Configure falls back to 150 cm"), CustomModel.GetConfig().DistrictHysteresisCm,
	          150.0);

	FMurimDistrictsConfig NegHystCfg = FMurimDistrictsConfig::MakeCompiledDefaults();
	NegHystCfg.DistrictHysteresisCm = -50.0;
	CustomModel.Configure(NegHystCfg);
	TestEqual(TEXT("T-CORE-16 Negative hysteresis Configure falls back to 150 cm"),
	          CustomModel.GetConfig().DistrictHysteresisCm, 150.0);

	// 3. Exact +-150 cm X-axis and Y-axis hysteresis boundaries
	FMurimDistrictModel Hyst;
	// X-axis: D1 [-25500, -8000] <-> D2 [-8000, 6500]
	TestEqual(TEXT("T-CORE-16 Enter D1"), static_cast<uint8>(Hyst.ResolveDistrict(-10000.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Exact +150 cm X stays D1"),
	          static_cast<uint8>(Hyst.ResolveDistrict(-7850.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Past +150 cm X switches to D2"),
	          static_cast<uint8>(Hyst.ResolveDistrict(-7849.9, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Exact -150 cm X stays D2"),
	          static_cast<uint8>(Hyst.ResolveDistrict(-8150.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Past -150 cm X switches back to D1"),
	          static_cast<uint8>(Hyst.ResolveDistrict(-8150.1, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));

	// Y-axis: D2 [-14500, 16000] <-> D6 [16000, 28000] and D2 <-> D3 [-28000, -14500]
	Hyst.ResetToSessionStart();
	TestEqual(TEXT("T-CORE-16 Enter D2 for Y hysteresis"), static_cast<uint8>(Hyst.ResolveDistrict(0.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Exact +150 cm Y north stays D2"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, 16150.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Past +150 cm Y north switches to D6"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, 16150.1)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	TestEqual(TEXT("T-CORE-16 Exact -150 cm Y south stays D6"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, 15850.0)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	TestEqual(TEXT("T-CORE-16 Past -150 cm Y south switches to D2"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, 15849.9)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Exact -150 cm Y into D3 stays D2"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, -14650.0)),
	          static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));
	TestEqual(TEXT("T-CORE-16 Past -150 cm Y enters D3"),
	          static_cast<uint8>(Hyst.ResolveDistrict(0.0, -14650.1)),
	          static_cast<uint8>(EMurimDistrictId::D3_GuildCustoms));

	// 4. Out-of-bounds nearest-centroid fallback on all 4 sides + corners + shared border + NaN/Inf
	TestEqual(TEXT("T-CORE-16 Far West fallback -> D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(-40000.0, -6000.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Far East fallback -> D5"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(40000.0, -6000.0)),
	          static_cast<uint8>(EMurimDistrictId::D5_TerracedResidential));
	TestEqual(TEXT("T-CORE-16 Far North fallback -> D6"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(-1000.0, 40000.0)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	TestEqual(TEXT("T-CORE-16 Far South fallback -> D3"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(3500.0, -40000.0)),
	          static_cast<uint8>(EMurimDistrictId::D3_GuildCustoms));
	// Stateful resolve out-of-bounds escapes hysteresis and selects nearest centroid
	Hyst.ResetToSessionStart();
	Hyst.ResolveDistrict(-16000.0, 0.0);
	TestEqual(TEXT("T-CORE-16 Stateful far East fallback -> D5"),
	          static_cast<uint8>(Hyst.ResolveDistrict(40000.0, -6000.0)),
	          static_cast<uint8>(EMurimDistrictId::D5_TerracedResidential));
	// Shared border tie-break (config order: D1 checked before D2)
	TestEqual(TEXT("T-CORE-16 Shared D1/D2 border resolves to D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(-8000.0, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	// Exact outer corners of playable rect + D6 MinX boundary where nearest-centroid fallback would pick D1
	TestEqual(TEXT("T-CORE-16 D6 exact MinXCm boundary resolves inclusively to D6 (not D1 fallback)"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(-25500.0, 16001.0)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	TestEqual(TEXT("T-CORE-16 SW corner -> D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(-25500.0, -28000.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 SE corner -> D5"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(23500.0, -28000.0)),
	          static_cast<uint8>(EMurimDistrictId::D5_TerracedResidential));
	TestEqual(TEXT("T-CORE-16 NE corner -> D6"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(23500.0, 28000.0)),
	          static_cast<uint8>(EMurimDistrictId::D6_HarborShrine));
	// NaN and Inf fallback safely to D1
	TestEqual(TEXT("T-CORE-16 Stateless NaN X -> D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(Nan, 0.0)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Stateless NaN Y -> D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(0.0, Nan)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Stateless +Inf -> D1"),
	          static_cast<uint8>(DefaultModel.ResolveDistrictStateless(Inf, Inf)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));
	TestEqual(TEXT("T-CORE-16 Stateful NaN escapes hysteresis -> D1"),
	          static_cast<uint8>(Hyst.ResolveDistrict(Nan, Nan)),
	          static_cast<uint8>(EMurimDistrictId::D1_TwinFordWharves));

	// 5. Exact display names for all 6 valid IDs + invalid enum fallbacks (Count / 99)
	const TPair<EMurimDistrictId, const TCHAR*> ExpectedNames[6] = {
	    {EMurimDistrictId::D1_TwinFordWharves, TEXT("Twin-Ford Wharves & Timber Docks")},
	    {EMurimDistrictId::D2_CanalMarket, TEXT("Canal Market & Arch Bridges")},
	    {EMurimDistrictId::D3_GuildCustoms, TEXT("Guild & Maritime Customs Quarter")},
	    {EMurimDistrictId::D4_LanternTeahouse, TEXT("Lantern & Grand Teahouse Street")},
	    {EMurimDistrictId::D5_TerracedResidential, TEXT("Terraced Residential Lanes")},
	    {EMurimDistrictId::D6_HarborShrine, TEXT("Harbor Shrine & Signal Tower")},
	};
	for (const TPair<EMurimDistrictId, const TCHAR*>& Entry : ExpectedNames)
	{
		TestEqual(TEXT("T-CORE-16 Exact district display name"), DefaultModel.GetDistrictDisplayName(Entry.Key),
		          FString(Entry.Value));
	}
	TestEqual(TEXT("T-CORE-16 Invalid enum Count display name fallback"),
	          DefaultModel.GetDistrictDisplayName(EMurimDistrictId::Count),
	          FString(TEXT("Twin-Ford Wharves & Timber Docks")));
	TestEqual(TEXT("T-CORE-16 Invalid enum 99 display name fallback"),
	          DefaultModel.GetDistrictDisplayName(static_cast<EMurimDistrictId>(99)),
	          FString(TEXT("Twin-Ford Wharves & Timber Docks")));

	return !HasAnyErrors();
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
		TestEqual(TEXT("T-CORE-17 Variant matches ctor"), static_cast<uint8>(Door.GetVariant()),
		          static_cast<uint8>(Variants[Idx]));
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

	return !HasAnyErrors();
}

// T-CORE-17: Full contract & edge coverage for all 16 FMurimDoorStateModel public methods.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimDoorContractsT17Test,
                                 "MurimCore.Door.T_CORE_17_ContractsKinematicsAndEdges",
                                 GMurimDistrictDoorTestFlags)

bool FMurimDoorContractsT17Test::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();

	// 1. SetTargetState, IsMoving (opening >1e-6 & closing <-1e-6), IsFullyClosed/IsFullyOpen endpoint-target guard
	FMurimDoorStateModel Door(EMurimDoorVariant::SingleHinged);
	TestFalse(TEXT("T-CORE-17 Closed door not moving"), Door.IsMoving());
	TestTrue(TEXT("T-CORE-17 Closed door IsFullyClosed"), Door.IsFullyClosed());
	TestFalse(TEXT("T-CORE-17 Closed door not IsFullyOpen"), Door.IsFullyOpen());

	// Setting target Open while OpenAmount == 0: NOT IsFullyClosed, IS IsMoving (>1e-6)
	Door.SetTargetState(EMurimDoorTargetState::Open);
	TestEqual(TEXT("T-CORE-17 SetTargetState Open"), static_cast<uint8>(Door.GetTargetState()),
	          static_cast<uint8>(EMurimDoorTargetState::Open));
	TestEqual(TEXT("T-CORE-17 Prompt verb after SetTargetState Open"), FString(Door.GetPromptVerb()),
	          FString(TEXT("Close Door")));
	TestFalse(TEXT("T-CORE-17 OpenAmount==0 with Target==Open is NOT IsFullyClosed"), Door.IsFullyClosed());
	TestTrue(TEXT("T-CORE-17 Opening from 0 reports IsMoving true"), Door.IsMoving());

	// Step dt<=0, NaN, and paused: no movement, finite
	Door.Step(0.0, false);
	Door.Step(-0.05, false);
	Door.Step(Nan, false);
	Door.Step(0.05, true);
	TestEqual(TEXT("T-CORE-17 Zero/neg/NaN/paused dt keeps OpenAmount == 0"), Door.GetOpenAmount01(), 0.0);

	// Step dt > 0.10 MUST clamp to 0.10 s (single step opens by 0.10 / 0.55, not 1.0)
	Door.Step(1.0, false);
	const double ExpectedClampedStep = 0.10 / 0.55;
	TestTrue(TEXT("T-CORE-17 dt > 0.10 clamped to 0.10 s"),
	         FMath::IsNearlyEqual(Door.GetOpenAmount01(), ExpectedClampedStep, 1e-9));
	TestTrue(TEXT("T-CORE-17 Mid-opening reports IsMoving true"), Door.IsMoving());
	TestFalse(TEXT("T-CORE-17 Mid-opening not IsFullyOpen"), Door.IsFullyOpen());
	TestFalse(TEXT("T-CORE-17 Mid-opening not IsFullyClosed"), Door.IsFullyClosed());

	// Idempotent SetTargetState(Open) preserves mid-swing progress
	Door.SetTargetState(EMurimDoorTargetState::Open);
	TestTrue(TEXT("T-CORE-17 Idempotent SetTargetState preserves OpenAmount"),
	         FMath::IsNearlyEqual(Door.GetOpenAmount01(), ExpectedClampedStep, 1e-9));

	// Finish opening & verify saturation clamp to 1.0 under excess steps
	for (int32 S = 0; S < 20; ++S)
	{
		Door.Step(0.10, false);
	}
	TestEqual(TEXT("T-CORE-17 Fully open clamped to exact 1.0"), Door.GetOpenAmount01(), 1.0);
	TestTrue(TEXT("T-CORE-17 Fully open IsFullyOpen"), Door.IsFullyOpen());
	TestFalse(TEXT("T-CORE-17 Fully open not IsMoving"), Door.IsMoving());

	// Setting target Closed while OpenAmount == 1.0: NOT IsFullyOpen, IS IsMoving (Diff == -1.0 < -1e-6)
	Door.SetTargetState(EMurimDoorTargetState::Closed);
	TestFalse(TEXT("T-CORE-17 OpenAmount==1 with Target==Closed is NOT IsFullyOpen"), Door.IsFullyOpen());
	TestTrue(TEXT("T-CORE-17 Closing from 1.0 reports IsMoving true (<-1e-6)"), Door.IsMoving());
	TestEqual(TEXT("T-CORE-17 Prompt verb after SetTargetState Closed"), FString(Door.GetPromptVerb()),
	          FString(TEXT("Open Door")));

	// Mid-closing checks
	Door.Step(0.10, false);
	TestTrue(TEXT("T-CORE-17 Mid-closing reports IsMoving true"), Door.IsMoving());
	TestFalse(TEXT("T-CORE-17 Mid-closing not IsFullyClosed"), Door.IsFullyClosed());

	// Rapid double-toggle before stepping returns target to Closed
	Door.ResetToClosed();
	Door.Toggle();
	Door.Toggle();
	TestTrue(TEXT("T-CORE-17 Rapid double-toggle stays IsFullyClosed"), Door.IsFullyClosed());
	TestFalse(TEXT("T-CORE-17 Rapid double-toggle not moving"), Door.IsMoving());
	// Idempotent ResetToClosed & SetTargetState(Closed)
	Door.SetTargetState(EMurimDoorTargetState::Closed);
	Door.ResetToClosed();
	TestTrue(TEXT("T-CORE-17 Idempotent ResetToClosed"), Door.IsFullyClosed());

	// 2. ShouldBlockCollision exact 0.85 boundary (< 0.85 blocks, >= 0.85 passes)
	FMurimDoorConfig UnitDurCfg;
	UnitDurCfg.Variants[0].DurationSec = 1.0;
	FMurimDoorStateModel CollDoor(EMurimDoorVariant::SingleHinged, UnitDurCfg);
	TestTrue(TEXT("T-CORE-17 Closed door blocks collision (0.0)"), CollDoor.ShouldBlockCollision());
	CollDoor.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 8; ++S)
	{
		CollDoor.Step(0.10, false); // 0.80
	}
	CollDoor.Step(0.049, false); // 0.849
	TestTrue(TEXT("T-CORE-17 OpenAmount 0.849 < 0.85 blocks collision"), CollDoor.ShouldBlockCollision());
	CollDoor.Step(0.001, false); // 0.850
	TestFalse(TEXT("T-CORE-17 OpenAmount 0.850 >= 0.85 clears collision"), CollDoor.ShouldBlockCollision());
	for (int32 S = 0; S < 5; ++S)
	{
		CollDoor.Step(0.10, false); // 1.0
	}
	TestFalse(TEXT("T-CORE-17 Fully open 1.0 clears collision"), CollDoor.ShouldBlockCollision());

	// 3. GetCurrentYawOffsetDeg & GetCurrentSlideOffsetCm across hinged, gate, sliding, and invalid enum
	// SingleHinged: 105 deg yaw, 0 cm slide
	FMurimDoorStateModel Single(EMurimDoorVariant::SingleHinged);
	TestEqual(TEXT("T-CORE-17 Closed SingleHinged yaw == 0"), Single.GetCurrentYawOffsetDeg(), 0.0);
	TestEqual(TEXT("T-CORE-17 Closed SingleHinged slide == 0"), Single.GetCurrentSlideOffsetCm(), 0.0);
	Single.SetTargetState(EMurimDoorTargetState::Open);
	Single.Step(0.055, false); // 0.10 open
	TestTrue(TEXT("T-CORE-17 SingleHinged 10% yaw == 10.5 deg"),
	         FMath::IsNearlyEqual(Single.GetCurrentYawOffsetDeg(), 10.5, 1e-6));
	TestEqual(TEXT("T-CORE-17 SingleHinged slide stays 0"), Single.GetCurrentSlideOffsetCm(), 0.0);
	for (int32 S = 0; S < 10; ++S)
	{
		Single.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 SingleHinged open yaw == 105 deg"),
	         FMath::IsNearlyEqual(Single.GetCurrentYawOffsetDeg(), 105.0, 1e-6));

	// CourtyardGate: 100 deg yaw, 0 cm slide
	FMurimDoorStateModel Gate(EMurimDoorVariant::CourtyardGate);
	Gate.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 10; ++S)
	{
		Gate.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 CourtyardGate open yaw == 100 deg"),
	         FMath::IsNearlyEqual(Gate.GetCurrentYawOffsetDeg(), 100.0, 1e-6));
	TestEqual(TEXT("T-CORE-17 CourtyardGate slide == 0"), Gate.GetCurrentSlideOffsetCm(), 0.0);

	// SlidingLattice: 0 deg yaw, 165 cm slide (82.5 cm at half open)
	FMurimDoorStateModel Slider(EMurimDoorVariant::SlidingLattice);
	Slider.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 3; ++S)
	{
		Slider.Step(0.075, false); // 0.225 / 0.45 = 0.50
	}
	TestEqual(TEXT("T-CORE-17 SlidingLattice yaw == 0"), Slider.GetCurrentYawOffsetDeg(), 0.0);
	TestTrue(TEXT("T-CORE-17 SlidingLattice half slide == 82.5 cm"),
	         FMath::IsNearlyEqual(Slider.GetCurrentSlideOffsetCm(), 82.5, 1e-6));
	for (int32 S = 0; S < 5; ++S)
	{
		Slider.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 SlidingLattice full slide == 165 cm"),
	         FMath::IsNearlyEqual(Slider.GetCurrentSlideOffsetCm(), 165.0, 1e-6));

	// 4. Configure switches variant, resets open door to Closed, validates custom & invalid configs
	FMurimDoorConfig CustomDoorCfg;
	CustomDoorCfg.Variants[2].DurationSec = 0.80;
	CustomDoorCfg.Variants[2].SlideDistanceCm = 200.0;
	Single.Configure(EMurimDoorVariant::SlidingLattice, CustomDoorCfg);
	TestEqual(TEXT("T-CORE-17 Configure switches variant to SlidingLattice"), static_cast<uint8>(Single.GetVariant()),
	          static_cast<uint8>(EMurimDoorVariant::SlidingLattice));
	TestEqual(TEXT("T-CORE-17 Configure resets GetTargetState to Closed"), static_cast<uint8>(Single.GetTargetState()),
	          static_cast<uint8>(EMurimDoorTargetState::Closed));
	TestTrue(TEXT("T-CORE-17 Configure resets open door to Closed"), Single.IsFullyClosed());
	Single.SetTargetState(EMurimDoorTargetState::Open);
	TestEqual(TEXT("T-CORE-17 SetTargetState(Open) reflected by GetTargetState"),
	          static_cast<uint8>(Single.GetTargetState()), static_cast<uint8>(EMurimDoorTargetState::Open));
	Single.Toggle();
	TestEqual(TEXT("T-CORE-17 Toggle(Open->Closed) reflected by GetTargetState"),
	          static_cast<uint8>(Single.GetTargetState()), static_cast<uint8>(EMurimDoorTargetState::Closed));
	Single.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 10; ++S)
	{
		Single.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 Custom Configure slide == 200 cm"),
	         FMath::IsNearlyEqual(Single.GetCurrentSlideOffsetCm(), 200.0, 1e-6));

	FMurimDoorConfig InvalidCfg;
	InvalidCfg.SchemaVersion = 99;
	InvalidCfg.Variants[2].SlideDistanceCm = 400.0;
	Single.Configure(EMurimDoorVariant::SlidingLattice, InvalidCfg);
	Single.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 10; ++S)
	{
		Single.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 Invalid Configure restores default 165 cm slide"),
	         FMath::IsNearlyEqual(Single.GetCurrentSlideOffsetCm(), 165.0, 1e-6));

	// Second distinct invalid Configure (ClearWidthCm out of range + out-of-range variant) resets cleanly
	const EMurimDoorVariant BadVariant = static_cast<EMurimDoorVariant>(99);
	FMurimDoorConfig BadWidthCfg;
	BadWidthCfg.Variants[0].ClearWidthCm = 10.0;
	Single.Configure(BadVariant, BadWidthCfg);
	TestEqual(TEXT("T-CORE-17 Out-of-range Configure variant stored"), static_cast<uint8>(Single.GetVariant()),
	          static_cast<uint8>(99));
	TestTrue(TEXT("T-CORE-17 Out-of-range Configure resets to Closed"), Single.IsFullyClosed());
	Single.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 10; ++S)
	{
		Single.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 Invalid ClearWidth Configure falls back to 105 deg yaw"),
	         FMath::IsNearlyEqual(Single.GetCurrentYawOffsetDeg(), 105.0, 1e-6));

	// Invalid enum variant in ctor falls back to Variants[0] (SingleHinged: 105 deg yaw, 0 cm slide)
	FMurimDoorConfig BadCtorCfg;
	BadCtorCfg.Variants[0].ClearWidthCm = 100.0; // invalid < 160 -> resets to defaults
	FMurimDoorStateModel BadEnumDoor(BadVariant, BadCtorCfg);
	TestEqual(TEXT("T-CORE-17 Out-of-range variant preserved by GetVariant"),
	          static_cast<uint8>(BadEnumDoor.GetVariant()), static_cast<uint8>(99));
	BadEnumDoor.SetTargetState(EMurimDoorTargetState::Open);
	for (int32 S = 0; S < 10; ++S)
	{
		BadEnumDoor.Step(0.10, false);
	}
	TestTrue(TEXT("T-CORE-17 Out-of-range variant uses slot 0 yaw == 105 deg"),
	         FMath::IsNearlyEqual(BadEnumDoor.GetCurrentYawOffsetDeg(), 105.0, 1e-6));
	TestEqual(TEXT("T-CORE-17 Out-of-range variant uses slot 0 slide == 0"), BadEnumDoor.GetCurrentSlideOffsetCm(), 0.0);

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
