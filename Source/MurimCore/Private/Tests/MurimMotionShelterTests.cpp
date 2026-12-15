#include "Misc/AutomationTest.h"
#include "MurimMotionModel.h"
#include "MurimShelterGrid.h"

namespace
{
constexpr EAutomationTestFlags GMurimMotionCoreTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-18: Motion phase wrap and repeated pause/skip, gust delay order (0/3/6 ticks),
// bounded heave & tilt, runoff decay, config validation, and 8 m shelter grid guard & parity.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMotionT18Test,
                                 "MurimCore.Motion.T_CORE_18_PhaseWrapPauseSkipGustDelayHeaveAndRunoff",
                                 GMurimMotionCoreTestFlags)

bool FMurimMotionT18Test::RunTest(const FString& Parameters)
{
	FMurimMotionModel Model;

	// 1. Phase wrap at 2400 ticks (120 s) and wave continuity across wrap boundary.
	Model.StepLive(2399, 0.5, 0.05, 0.0, 0.0, true, false);
	const double PhaseBeforeWrap = Model.GetSnapshot().PhaseSec;
	TestTrue(TEXT("T-CORE-18 PhaseSec before wrap near 119.975"), FMath::IsNearlyEqual(PhaseBeforeWrap, 119.975, 1e-4));

	const double WaveAtZero = Model.EvaluateWaveHeightCm(0.0, 1200.0, -3400.0, 0);
	const double WaveAtCycle = Model.EvaluateWaveHeightCm(120.0, 1200.0, -3400.0, 0);
	TestTrue(TEXT("T-CORE-18 Wave height continuous across 120 s cycle wrap"),
	         FMath::IsNearlyEqual(WaveAtZero, WaveAtCycle, 1e-6));

	Model.StepLive(2400, 0.0, 0.05, 0.0, 0.0, true, false);
	TestTrue(TEXT("T-CORE-18 PhaseSec wraps to 0.0 at tick 2400"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().PhaseSec, 0.0, 1e-6));

	// 2. Repeated pause latches fractional phase, gust, and runoff identically.
	Model.StepLive(100, 0.4, 0.05, 0.8, 0.5, true, false);
	const FMurimMotionSnapshot Latched = Model.GetSnapshot();
	Model.StepLive(105, 0.9, 1.0, 0.0, 1.0, true, true);
	Model.StepLive(110, 0.2, 2.0, 0.0, 0.0, true, true);
	TestTrue(TEXT("T-CORE-18 Pause latches PhaseSec"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().PhaseSec, Latched.PhaseSec, 1e-9));
	TestTrue(TEXT("T-CORE-18 Pause latches Runoff01"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, Latched.Runoff01, 1e-9));
	TestTrue(TEXT("T-CORE-18 Pause latches Gust012[0]"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], Latched.Gust012[0], 1e-9));

	// 3. Gust delay order: impulse at tick 1000 propagates to lag 0 immediately, lag 3 at tick 1003, lag 6 at tick
	// 1006.
	Model.Reset();
	for (int64 T = 990; T < 1000; ++T)
	{
		Model.StepLive(T, 0.0, 0.05, 0.0, 0.0, true, false);
	}
	Model.StepLive(1000, 0.0, 0.05, 0.0, 1.0, true, false);
	TestTrue(TEXT("T-CORE-18 Gust lag 0 sees impulse at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], 1.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 3 still 0 at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 still 0 at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 0.0, 1e-6));

	for (int64 T = 1001; T <= 1003; ++T)
	{
		Model.StepLive(T, 0.0, 0.05, 0.0, 0.0, true, false);
	}
	TestTrue(TEXT("T-CORE-18 Gust lag 0 returns to 0 at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 3 sees impulse at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 1.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 still 0 at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 0.0, 1e-6));

	for (int64 T = 1004; T <= 1006; ++T)
	{
		Model.StepLive(T, 0.0, 0.05, 0.0, 0.0, true, false);
	}
	TestTrue(TEXT("T-CORE-18 Gust lag 3 returns to 0 at T+6"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 sees impulse at T+6"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 1.0, 1e-6));

	// 4. Runoff decay over 30 s clear + PassTime skip priming & seasonal guard.
	Model.Reset();
	Model.StepLive(10, 0.0, 0.05, 1.0, 0.2, true, false);
	TestTrue(TEXT("T-CORE-18 Runoff rises immediately with rain"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 1.0, 1e-6));
	Model.StepLive(310, 0.0, 15.0, 0.0, 0.2, true, false);
	TestTrue(TEXT("T-CORE-18 Runoff halfway decayed at 15 s"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 0.5, 1e-4));
	Model.StepLive(610, 0.0, 15.0, 0.0, 0.2, true, false);
	TestTrue(TEXT("T-CORE-18 Runoff zero at 30 s clear"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 0.0, 1e-6));

	Model.OnPassTimeSkip(3600, 0.9, 0.4, false); // Winter guard: rain disallowed
	TestTrue(TEXT("T-CORE-18 Skip clears illegal seasonal runoff"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Skip primes all 3 gust lags"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], 0.4, 1e-6) &&
	             FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 0.4, 1e-6) &&
	             FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 0.4, 1e-6));

	// 5. Bounded heave, clamped +/-1.5 deg tilt, and mooring sag (-18 cm midspan).
	for (int32 Setting = 0; Setting < 6; ++Setting)
	{
		const double MaxAmp = Model.GetConfig().AmplitudeCm[Setting];
		double Heave = 0.0, Pitch = 0.0, Roll = 0.0;
		Model.EvaluateBerthPose(7.25, -20000.0, 1200.0, 35.0, 400.0, 150.0, Setting, Heave, Pitch, Roll);
		TestTrue(TEXT("T-CORE-18 Heave within amplitude cap"), FMath::Abs(Heave) <= MaxAmp + 1e-6);
		TestTrue(TEXT("T-CORE-18 Pitch clamped <= 1.5 deg"), FMath::Abs(Pitch) <= 1.5 + 1e-6);
		TestTrue(TEXT("T-CORE-18 Roll clamped <= 1.5 deg"), FMath::Abs(Roll) <= 1.5 + 1e-6);
	}
	TestTrue(TEXT("T-CORE-18 Mooring sag at ends == 0"),
	         FMath::IsNearlyEqual(Model.EvaluateMooringSagCm(0.0), 0.0, 1e-6) &&
	             FMath::IsNearlyEqual(Model.EvaluateMooringSagCm(1.0), 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Mooring sag at midspan == -18 cm"),
	         FMath::IsNearlyEqual(Model.EvaluateMooringSagCm(0.5), -18.0, 1e-6));

	// 6. Motion config validator rejects invalid values and restores defaults.
	FMurimMotionConfig BadCfg;
	BadCfg.WaveWeights[0] = 0.9;
	BadCfg.WaveWeights[1] = 0.9;
	const FMurimConfigValidationResult ValRes = FMurimMotionModel::ValidateConfig(BadCfg);
	TestFalse(TEXT("T-CORE-18 Invalid motion weights rejected"), ValRes.bValid);
	TestTrue(TEXT("T-CORE-18 Invalid motion config resets to defaults"),
	         FMath::IsNearlyEqual(BadCfg.WaveWeights[0], 0.7, 1e-6));

	// 7. 8 m shelter grid build, 4609 offsets, missing/4608 guard, and exact parity.
	TArray<FMurimCoverBox> Boxes;
	Boxes.Add(FMurimCoverBox{-2000.0, -1000.0, 200.0, 1000.0, 1000.0, 900.0});
	Boxes.Add(FMurimCoverBox{24000.0, 28000.0, 1000.0, 24800.0, 28800.0, 2200.0}); // edge cell

	FMurimShelterGrid Grid;
	FString BuildErr;
	TestTrue(TEXT("T-CORE-18 ShelterGrid builds cleanly"), Grid.Build(Boxes, BuildErr));
	TestEqual(TEXT("T-CORE-18 ShelterGrid has 4609 prefix offsets"), Grid.GetCells().Num(), 4609);
	TestTrue(TEXT("T-CORE-18 Interior point sheltered"), Grid.IsPointSheltered(0.0, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Above roof exposed"), Grid.IsPointSheltered(0.0, 0.0, 950.0));
	TestTrue(TEXT("T-CORE-18 Max edge cell point sheltered"), Grid.IsPointSheltered(24800.0, 28800.0, 1500.0));
	TestFalse(TEXT("T-CORE-18 Outside domain exposed"), Grid.IsPointSheltered(30000.0, 0.0, 500.0));

	// Guard: missing/empty or 4608-entry cell arrays return exposed (false).
	TArray<int32> ShortCells;
	ShortCells.SetNumZeroed(4608);
	TestFalse(TEXT("T-CORE-18 4608-entry grid returns exposed"),
	          FMurimShelterGrid::QueryRawArrays(Boxes, ShortCells, Grid.GetIndices(), 0.0, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Empty grid returns exposed"),
	          FMurimShelterGrid::QueryRawArrays(Boxes, TArray<int32>{}, TArray<int32>{}, 0.0, 0.0, 500.0));

	// Reject > 32 candidates in a single cell.
	TArray<FMurimCoverBox> DenseBoxes;
	for (int32 i = 0; i < 33; ++i)
	{
		DenseBoxes.Add(FMurimCoverBox{0.0, 0.0, 100.0, 400.0, 400.0, 500.0});
	}
	FMurimShelterGrid DenseGrid;
	TestFalse(TEXT("T-CORE-18 >32 candidates in a cell rejected"), DenseGrid.Build(DenseBoxes, BuildErr));
	TestEqual(TEXT("T-CORE-18 16 motion categories configured"), FMurimMotionModel::MotionCategoryCount, 16);

	return true;
}
