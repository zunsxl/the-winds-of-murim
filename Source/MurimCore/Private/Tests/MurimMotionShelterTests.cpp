#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimMotionModel.h"
#include "MurimShelterGrid.h"
#include <limits>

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
	Model.StepLive({2399, 0.5, 0.05, 0.0, 0.0, true, false});
	const double PhaseBeforeWrap = Model.GetSnapshot().PhaseSec;
	TestTrue(TEXT("T-CORE-18 PhaseSec before wrap near 119.975"), FMath::IsNearlyEqual(PhaseBeforeWrap, 119.975, 1e-4));

	const double WaveAtZero = Model.EvaluateWaveHeightCm(0.0, 1200.0, -3400.0, 0);
	const double WaveAtCycle = Model.EvaluateWaveHeightCm(120.0, 1200.0, -3400.0, 0);
	TestTrue(TEXT("T-CORE-18 Wave height continuous across 120 s cycle wrap"),
	         FMath::IsNearlyEqual(WaveAtZero, WaveAtCycle, 1e-6));

	Model.StepLive({2400, 0.0, 0.05, 0.0, 0.0, true, false});
	TestTrue(TEXT("T-CORE-18 PhaseSec wraps to 0.0 at tick 2400"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().PhaseSec, 0.0, 1e-6));

	// 2. Repeated pause latches fractional phase, gust, and runoff identically.
	Model.StepLive({100, 0.4, 0.05, 0.8, 0.5, true, false});
	const FMurimMotionSnapshot Latched = Model.GetSnapshot();
	Model.StepLive({105, 0.9, 1.0, 0.0, 1.0, true, true});
	Model.StepLive({110, 0.2, 2.0, 0.0, 0.0, true, true});
	TestTrue(TEXT("T-CORE-18 Pause latches PhaseSec"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().PhaseSec, Latched.PhaseSec, 1e-9));
	TestTrue(TEXT("T-CORE-18 Pause latches Runoff01"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, Latched.Runoff01, 1e-9));
	TestTrue(TEXT("T-CORE-18 Pause latches Gust012[0]"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], Latched.Gust012[0], 1e-9));

	// 3. Gust delay order: impulse at tick 1000 propagates to lag 0 immediately, lag 3 at tick 1003, lag 6 at tick 1006.
	Model.Reset();
	for (int64 T = 990; T < 1000; ++T)
	{
		Model.StepLive({T, 0.0, 0.05, 0.0, 0.0, true, false});
	}
	Model.StepLive({1000, 0.0, 0.05, 0.0, 1.0, true, false});
	TestTrue(TEXT("T-CORE-18 Gust lag 0 sees impulse at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], 1.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 3 still 0 at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 still 0 at T+0"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 0.0, 1e-6));

	for (int64 T = 1001; T <= 1003; ++T)
	{
		Model.StepLive({T, 0.0, 0.05, 0.0, 0.0, true, false});
	}
	TestTrue(TEXT("T-CORE-18 Gust lag 0 returns to 0 at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[0], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 3 sees impulse at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 1.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 still 0 at T+3"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 0.0, 1e-6));

	for (int64 T = 1004; T <= 1006; ++T)
	{
		Model.StepLive({T, 0.0, 0.05, 0.0, 0.0, true, false});
	}
	TestTrue(TEXT("T-CORE-18 Gust lag 3 returns to 0 at T+6"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[1], 0.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 Gust lag 6 sees impulse at T+6"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Gust012[2], 1.0, 1e-6));

	// 4. Runoff decay over 30 s clear + PassTime skip priming & seasonal guard.
	Model.Reset();
	Model.StepLive({10, 0.0, 0.05, 1.0, 0.2, true, false});
	TestTrue(TEXT("T-CORE-18 Runoff rises immediately with rain"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 1.0, 1e-6));
	Model.StepLive({310, 0.0, 15.0, 0.0, 0.2, true, false});
	TestTrue(TEXT("T-CORE-18 Runoff halfway decayed at 15 s"),
	         FMath::IsNearlyEqual(Model.GetSnapshot().Runoff01, 0.5, 1e-4));
	Model.StepLive({610, 0.0, 15.0, 0.0, 0.2, true, false});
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
		Model.EvaluateBerthPose(7.25, {-20000.0, 1200.0, 35.0, 400.0, 150.0, Setting}, Heave, Pitch, Roll);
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
	          FMurimShelterGrid::QueryRawArrays(Boxes, ShortCells, Grid.GetIndices(), {0.0, 0.0, 500.0}));
	TestFalse(TEXT("T-CORE-18 Empty grid returns exposed"),
	          FMurimShelterGrid::QueryRawArrays(Boxes, TArray<int32>{}, TArray<int32>{}, {0.0, 0.0, 500.0}));

	// Reject > 32 candidates in a single cell.
	TArray<FMurimCoverBox> DenseBoxes;
	for (int32 i = 0; i < 33; ++i)
	{
		DenseBoxes.Add(FMurimCoverBox{0.0, 0.0, 100.0, 400.0, 400.0, 500.0});
	}
	FMurimShelterGrid DenseGrid;
	TestFalse(TEXT("T-CORE-18 >32 candidates in a cell rejected"), DenseGrid.Build(DenseBoxes, BuildErr));
	TestEqual(TEXT("T-CORE-18 16 motion categories configured"), FMurimMotionModel::MotionCategoryCount, 16);

	return !HasAnyErrors();
}

// T-CORE-18: All 12 FMurimMotionModel public methods, all 12 ValidateConfig failure branches, saturation & edge inputs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMotionContractsT18Test,
                                 "MurimCore.Motion.T_CORE_18_ContractsValidationAndEdges",
                                 GMurimMotionCoreTestFlags)

bool FMurimMotionContractsT18Test::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();
	const double Inf = std::numeric_limits<double>::infinity();

	// 1. Config ctor & Configure (valid custom + invalid fallback + state reset)
	FMurimMotionConfig CustomCfg;
	CustomCfg.CycleSec = 60.0;
	CustomCfg.WavePeriodsSec[0] = 5.0;
	CustomCfg.WavePeriodsSec[1] = 3.0;
	CustomCfg.WaveWeights[0] = 0.6;
	CustomCfg.WaveWeights[1] = 0.4;
	CustomCfg.RopeSagCm = 24.0;
	CustomCfg.RunoffDecaySec = 40.0;
	CustomCfg.GustLagSec[0] = 0.0;
	CustomCfg.GustLagSec[1] = 0.05;
	CustomCfg.GustLagSec[2] = 0.20;

	FMurimMotionModel CustomModel(CustomCfg);
	TestEqual(TEXT("T-CORE-18 Config ctor preserves CycleSec"), CustomModel.GetConfig().CycleSec, 60.0);
	TestEqual(TEXT("T-CORE-18 Config ctor preserves RopeSagCm"), CustomModel.GetConfig().RopeSagCm, 24.0);
	TestEqual(TEXT("T-CORE-18 Config ctor starts zero PhaseSec"), CustomModel.GetSnapshot().PhaseSec, 0.0);

	// Advance state, then Configure with valid custom config and 2 distinct invalid configs -> validates & resets state
	CustomModel.StepLive({100, 0.5, 0.05, 0.9, 0.8, true, false});
	FMurimMotionConfig BadSchemaCfg;
	BadSchemaCfg.SchemaVersion = 2;
	BadSchemaCfg.RopeSagCm = 25.0;
	CustomModel.Configure(BadSchemaCfg);
	TestEqual(TEXT("T-CORE-18 Invalid Configure falls back CycleSec == 120"), CustomModel.GetConfig().CycleSec, 120.0);
	TestEqual(TEXT("T-CORE-18 Invalid Configure falls back RopeSagCm == 18"), CustomModel.GetConfig().RopeSagCm, 18.0);
	TestEqual(TEXT("T-CORE-18 Configure resets PhaseSec"), CustomModel.GetSnapshot().PhaseSec, 0.0);
	TestEqual(TEXT("T-CORE-18 Configure resets Runoff01"), CustomModel.GetSnapshot().Runoff01, 0.0);
	TestEqual(TEXT("T-CORE-18 Configure resets Gust012[0]"), CustomModel.GetSnapshot().Gust012[0], 0.0);

	// Happy-path Configure applies valid custom config cleanly
	CustomModel.Configure(CustomCfg);
	TestEqual(TEXT("T-CORE-18 Valid Configure applies CycleSec == 60"), CustomModel.GetConfig().CycleSec, 60.0);
	TestEqual(TEXT("T-CORE-18 Valid Configure applies RopeSagCm == 24"), CustomModel.GetConfig().RopeSagCm, 24.0);

	// Second distinct invalid Configure (non-finite RopeSagCm) falls back to compiled defaults
	FMurimMotionConfig NanRopeCfg = CustomCfg;
	NanRopeCfg.RopeSagCm = std::numeric_limits<double>::quiet_NaN();
	CustomModel.Configure(NanRopeCfg);
	TestEqual(TEXT("T-CORE-18 NaN RopeSagCm Configure falls back RopeSagCm == 18"), CustomModel.GetConfig().RopeSagCm,
	          18.0);
	TestEqual(TEXT("T-CORE-18 NaN RopeSagCm Configure falls back CycleSec == 120"), CustomModel.GetConfig().CycleSec,
	          120.0);

	// Idempotent Reset on clean default state preserves zero snapshot
	CustomModel.Reset();
	TestEqual(TEXT("T-CORE-18 Idempotent Reset keeps PhaseSec == 0"), CustomModel.GetSnapshot().PhaseSec, 0.0);
	TestEqual(TEXT("T-CORE-18 Idempotent Reset keeps Runoff01 == 0"), CustomModel.GetSnapshot().Runoff01, 0.0);

	// Invalid configs via config ctor (bad schema + non-finite RopeSagCm) also reset cleanly
	FMurimMotionModel BadCtorModel(BadSchemaCfg);
	TestEqual(TEXT("T-CORE-18 Invalid schema config ctor falls back RopeSagCm == 18"),
	          BadCtorModel.GetConfig().RopeSagCm, 18.0);
	FMurimMotionModel NanCtorModel(NanRopeCfg);
	TestEqual(TEXT("T-CORE-18 NaN RopeSagCm config ctor falls back RopeSagCm == 18"),
	          NanCtorModel.GetConfig().RopeSagCm, 18.0);
	TestEqual(TEXT("T-CORE-18 NaN RopeSagCm config ctor falls back CycleSec == 120"),
	          NanCtorModel.GetConfig().CycleSec, 120.0);
	TestEqual(TEXT("T-CORE-18 NaN RopeSagCm config ctor starts zero PhaseSec"), NanCtorModel.GetSnapshot().PhaseSec,
	          0.0);

	// 2. StepLive edge cases: TotalTicks<0, SubTickAlpha OOB/NaN, Phase>=CycleSec wrap, LiveDeltaSec<=0/NaN,
	//    bRainAllowedInSeason==false, SafeTicks<=LastProcessedTick, DeltaTicks>7, non-zero Rain decay floor
	FMurimMotionModel Live;
	Live.StepLive({-50, -0.5, 0.05, 0.5, 0.6, true, false});
	TestEqual(TEXT("T-CORE-18 Negative TotalTicks & alpha clamps PhaseSec to 0"), Live.GetSnapshot().PhaseSec, 0.0);
	TestEqual(TEXT("T-CORE-18 First tick pushes SafeGust"), Live.GetSnapshot().Gust012[0], 0.6);

	// SafeTicks <= LastProcessedTick (0 <= 0) does not push new gust sample
	Live.StepLive({0, 0.25, 0.05, 0.5, 0.1, true, false});
	TestEqual(TEXT("T-CORE-18 Same tick does not push gust"), Live.GetSnapshot().Gust012[0], 0.6);

	// SubTickAlpha > 1 at tick 2399 wraps PhaseSec >= 120.0 -> 0.0
	Live.StepLive({2399, 1.5, 0.05, 0.5, 0.2, true, false});
	TestEqual(TEXT("T-CORE-18 Tick 2399 + alpha 1.5 wraps PhaseSec to 0.0"), Live.GetSnapshot().PhaseSec, 0.0);

	// DeltaTicks > 7 fills entire gust ring buffer
	Live.StepLive({2450, 0.0, 0.05, 0.8, 0.75, true, false});
	TestTrue(TEXT("T-CORE-18 DeltaTicks > 7 saturates all 3 gust lags"),
	         FMath::IsNearlyEqual(Live.GetSnapshot().Gust012[0], 0.75, 1e-9) &&
	             FMath::IsNearlyEqual(Live.GetSnapshot().Gust012[1], 0.75, 1e-9) &&
	             FMath::IsNearlyEqual(Live.GetSnapshot().Gust012[2], 0.75, 1e-9));

	// LiveDeltaSec <= 0 and NaN freeze runoff decay; NaN SubTickAlpha/Rain/Gust stay finite
	Live.StepLive({2451, 0.0, 0.0, 0.0, 0.75, true, false});
	TestEqual(TEXT("T-CORE-18 LiveDeltaSec == 0 preserves Runoff01"), Live.GetSnapshot().Runoff01, 0.8);
	Live.StepLive({2452, 0.0, -10.0, 0.0, 0.75, true, false});
	TestEqual(TEXT("T-CORE-18 LiveDeltaSec < 0 preserves Runoff01"), Live.GetSnapshot().Runoff01, 0.8);
	Live.StepLive({2453, Nan, Nan, Nan, Nan, true, false});
	TestTrue(TEXT("T-CORE-18 NaN StepLive inputs stay finite"),
	         FMath::IsFinite(Live.GetSnapshot().PhaseSec) && FMath::IsFinite(Live.GetSnapshot().Runoff01) &&
	             FMath::IsFinite(Live.GetSnapshot().Gust012[0]));
	TestEqual(TEXT("T-CORE-18 NaN LiveDeltaSec preserves Runoff01"), Live.GetSnapshot().Runoff01, 0.8);
	TestEqual(TEXT("T-CORE-18 NaN Gust resolves to 0.0"), Live.GetSnapshot().Gust012[0], 0.0);

	// Non-zero Rain decay floor (decays down to Rain=0.40, not 0.0) & over-decay clamps to 0.0
	Live.StepLive({2454, 0.0, 30.0, 0.40, 0.0, true, false});
	TestTrue(TEXT("T-CORE-18 Runoff decay floors at non-zero Rain 0.40"),
	         FMath::IsNearlyEqual(Live.GetSnapshot().Runoff01, 0.40, 1e-6));
	Live.StepLive({2455, 0.0, 100.0, 0.0, 0.0, true, false});
	TestEqual(TEXT("T-CORE-18 Excess decay clamps Runoff01 to 0.0"), Live.GetSnapshot().Runoff01, 0.0);

	// bRainAllowedInSeason == false forces Runoff01 == 0.0 even under Rain == 1.0
	Live.StepLive({2456, 0.0, 0.05, 1.0, 0.0, true, false});
	TestEqual(TEXT("T-CORE-18 Rain allowed sets Runoff01 == 1.0"), Live.GetSnapshot().Runoff01, 1.0);
	Live.StepLive({2457, 0.0, 0.05, 1.0, 0.0, false, false});
	TestEqual(TEXT("T-CORE-18 Rain disallowed clears Runoff01 == 0.0"), Live.GetSnapshot().Runoff01, 0.0);

	// 3. OnPassTimeSkip: bRainAllowed=true, <0 ticks, NaN/OOB rain & gust
	FMurimMotionModel SkipModel;
	SkipModel.OnPassTimeSkip(3600, 0.7, 0.35, true);
	TestTrue(TEXT("T-CORE-18 OnPassTimeSkip PhaseSec == 60.0"),
	         FMath::IsNearlyEqual(SkipModel.GetSnapshot().PhaseSec, 60.0, 1e-6));
	TestTrue(TEXT("T-CORE-18 OnPassTimeSkip bRainAllowed=true sets Runoff01 == 0.7"),
	         FMath::IsNearlyEqual(SkipModel.GetSnapshot().Runoff01, 0.7, 1e-6));
	TestTrue(TEXT("T-CORE-18 OnPassTimeSkip primes gust lags to 0.35"),
	         FMath::IsNearlyEqual(SkipModel.GetSnapshot().Gust012[2], 0.35, 1e-6));

	SkipModel.OnPassTimeSkip(-100, Nan, Nan, true);
	TestEqual(TEXT("T-CORE-18 OnPassTimeSkip negative ticks -> PhaseSec 0"), SkipModel.GetSnapshot().PhaseSec, 0.0);
	TestEqual(TEXT("T-CORE-18 OnPassTimeSkip NaN rain -> Runoff 0"), SkipModel.GetSnapshot().Runoff01, 0.0);
	TestEqual(TEXT("T-CORE-18 OnPassTimeSkip NaN gust -> Gust 0"), SkipModel.GetSnapshot().Gust012[0], 0.0);

	SkipModel.OnPassTimeSkip(200, 2.5, -0.5, true);
	TestEqual(TEXT("T-CORE-18 OnPassTimeSkip clamps Rain > 1 to 1.0"), SkipModel.GetSnapshot().Runoff01, 1.0);
	TestEqual(TEXT("T-CORE-18 OnPassTimeSkip clamps Gust < 0 to 0.0"), SkipModel.GetSnapshot().Gust012[0], 0.0);

	// 4. EvaluateWaveHeightCm: negative phase, multi-cycle wrap, NaN/Inf phase, SettingIndex <0 and >5
	FMurimMotionModel Wave;
	const double WNeg = Wave.EvaluateWaveHeightCm(-10.0, 500.0, -300.0, 0);
	const double WPos = Wave.EvaluateWaveHeightCm(110.0, 500.0, -300.0, 0);
	const double WMulti = Wave.EvaluateWaveHeightCm(350.0, 500.0, -300.0, 0);
	TestTrue(TEXT("T-CORE-18 Negative phase -10s matches +110s"), FMath::IsNearlyEqual(WNeg, WPos, 1e-6));
	TestTrue(TEXT("T-CORE-18 Multi-cycle +350s matches +110s"), FMath::IsNearlyEqual(WMulti, WPos, 1e-6));
	const double WZero = Wave.EvaluateWaveHeightCm(0.0, 500.0, -300.0, 0);
	TestEqual(TEXT("T-CORE-18 NaN phase falls back to 0.0"), Wave.EvaluateWaveHeightCm(Nan, 500.0, -300.0, 0), WZero);
	TestEqual(TEXT("T-CORE-18 Inf phase falls back to 0.0"), Wave.EvaluateWaveHeightCm(Inf, 500.0, -300.0, 0), WZero);
	TestEqual(TEXT("T-CORE-18 SettingIndex < 0 clamps to 0"), Wave.EvaluateWaveHeightCm(3.0, 500.0, -300.0, -5),
	          Wave.EvaluateWaveHeightCm(3.0, 500.0, -300.0, 0));
	TestEqual(TEXT("T-CORE-18 SettingIndex > 5 clamps to 5"), Wave.EvaluateWaveHeightCm(3.0, 500.0, -300.0, 99),
	          Wave.EvaluateWaveHeightCm(3.0, 500.0, -300.0, 5));

	// 5. EvaluateBerthPose: HalfLen<=50 & HalfBeam<=50 clamps, exact saturation at +-1.5 deg pitch & roll
	double HSmall = 0.0, PSmall = 0.0, RSmall = 0.0;
	double HClamp = 0.0, PClamp = 0.0, RClamp = 0.0;
	Wave.EvaluateBerthPose(2.0, {100.0, 200.0, 15.0, 10.0, 5.0, 2}, HSmall, PSmall, RSmall);
	Wave.EvaluateBerthPose(2.0, {100.0, 200.0, 15.0, 50.0, 50.0, 2}, HClamp, PClamp, RClamp);
	TestEqual(TEXT("T-CORE-18 HalfLen/HalfBeam <= 50 clamps identically (Heave)"), HSmall, HClamp);
	TestEqual(TEXT("T-CORE-18 HalfLen/HalfBeam <= 50 clamps identically (Pitch)"), PSmall, PClamp);
	TestEqual(TEXT("T-CORE-18 HalfLen/HalfBeam <= 50 clamps identically (Roll)"), RSmall, RClamp);

	// Exact saturation at +1.5 deg and -1.5 deg on pitch and roll (Setting 0, Amp=12, Half=50, Phase=0, Root=0)
	double HS = 0.0, PS = 0.0, RS = 0.0;
	Wave.EvaluateBerthPose(0.0, {0.0, 0.0, 45.0, 50.0, 50.0, 0}, HS, PS, RS);
	TestEqual(TEXT("T-CORE-18 Berth pitch saturates at +1.5 deg"), PS, 1.5);
	Wave.EvaluateBerthPose(0.0, {0.0, 0.0, 225.0, 50.0, 50.0, 0}, HS, PS, RS);
	TestEqual(TEXT("T-CORE-18 Berth pitch saturates at -1.5 deg"), PS, -1.5);
	Wave.EvaluateBerthPose(0.0, {0.0, 0.0, -45.0, 50.0, 50.0, 0}, HS, PS, RS);
	TestEqual(TEXT("T-CORE-18 Berth roll saturates at +1.5 deg"), RS, 1.5);
	Wave.EvaluateBerthPose(0.0, {0.0, 0.0, 135.0, 50.0, 50.0, 0}, HS, PS, RS);
	TestEqual(TEXT("T-CORE-18 Berth roll saturates at -1.5 deg"), RS, -1.5);

	// 6. EvaluateMooringSagCm: <0, >1, NaN, symmetry
	TestEqual(TEXT("T-CORE-18 Mooring sag S<0 clamped to 0"), Wave.EvaluateMooringSagCm(-0.5), 0.0);
	TestEqual(TEXT("T-CORE-18 Mooring sag S>1 clamped to 0"), Wave.EvaluateMooringSagCm(1.5), 0.0);
	TestEqual(TEXT("T-CORE-18 Mooring sag S=NaN finite 0"), Wave.EvaluateMooringSagCm(Nan), 0.0);
	TestTrue(TEXT("T-CORE-18 Mooring sag symmetric at 0.25 and 0.75 (-13.5 cm)"),
	         FMath::IsNearlyEqual(Wave.EvaluateMooringSagCm(0.25), -13.5, 1e-6) &&
	             FMath::IsNearlyEqual(Wave.EvaluateMooringSagCm(0.75), -13.5, 1e-6));

	// 7. ValidateConfig: valid custom accepted + ALL 12 invalid branches rejected and reset to defaults
	FMurimMotionConfig ValidCustom = CustomCfg;
	const FMurimConfigValidationResult ValidRes = FMurimMotionModel::ValidateConfig(ValidCustom);
	TestTrue(TEXT("T-CORE-18 ValidateConfig accepts valid custom config"), ValidRes.bValid);
	TestTrue(TEXT("T-CORE-18 ValidateConfig valid has no warnings"), ValidRes.Warnings.IsEmpty());
	TestEqual(TEXT("T-CORE-18 ValidateConfig preserves custom RopeSagCm"), ValidCustom.RopeSagCm, 24.0);

	// Boundary acceptance check (min/max inclusive)
	FMurimMotionConfig MinEdgeCfg;
	MinEdgeCfg.WavePeriodsSec[0] = 1.0;
	MinEdgeCfg.WavePeriodsSec[1] = 10.0;
	for (int32 i = 0; i < 6; ++i)
	{
		MinEdgeCfg.SpeedCmSec[i] = (i % 2 == 0) ? 5.0 : 90.0;
		MinEdgeCfg.AmplitudeCm[i] = (i % 2 == 0) ? 1.0 : 15.0;
	}
	MinEdgeCfg.GustLagSec[0] = 0.0;
	MinEdgeCfg.GustLagSec[1] = 0.0;
	MinEdgeCfg.GustLagSec[2] = 0.5;
	MinEdgeCfg.RopeSagCm = 5.0;
	MinEdgeCfg.RunoffDecaySec = 10.0;
	TestTrue(TEXT("T-CORE-18 ValidateConfig accepts exact boundary values"),
	         FMurimMotionModel::ValidateConfig(MinEdgeCfg).bValid);

	auto AssertInvalidMotion = [this](const TCHAR* Label, FMurimMotionConfig Bad)
	{
		const FMurimConfigValidationResult Res = FMurimMotionModel::ValidateConfig(Bad);
		TestFalse(Label, Res.bValid);
		TestFalse(Label, Res.Warnings.IsEmpty());
		TestEqual(Label, Bad.SchemaVersion, 1);
		TestEqual(Label, Bad.CycleSec, 120.0);
		TestEqual(Label, Bad.RopeSagCm, 18.0);
		TestEqual(Label, Bad.RunoffDecaySec, 30.0);
	};

	// Branch 1: SchemaVersion != 1
	{
		FMurimMotionConfig C;
		C.SchemaVersion = 0;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects SchemaVersion!=1"), C);
	}
	// Branch 2: CycleSec <= 0 or NaN
	{
		FMurimMotionConfig C;
		C.CycleSec = 0.0;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects CycleSec<=0"), C);
		C = FMurimMotionConfig{};
		C.CycleSec = Nan;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects CycleSec=NaN"), C);
	}
	// Branch 3: WavePeriodsSec out of [1, 10]
	{
		FMurimMotionConfig C;
		C.WavePeriodsSec[0] = 0.5;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects WavePeriod<1"), C);
		C = FMurimMotionConfig{};
		C.WavePeriodsSec[1] = 12.0;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects WavePeriod>10"), C);
	}
	// Branch 4: WavePeriodsSec does not divide CycleSec
	{
		FMurimMotionConfig C;
		C.WavePeriodsSec[0] = 7.0; // 120 / 7 is non-integer
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects non-dividing WavePeriod"), C);
	}
	// Branch 5: WaveWeights <= 0 or NaN
	{
		FMurimMotionConfig C;
		C.WaveWeights[0] = 0.0;
		C.WaveWeights[1] = 1.0;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects WaveWeight<=0"), C);
		C = FMurimMotionConfig{};
		C.WaveWeights[1] = Nan;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects WaveWeight=NaN"), C);
	}
	// Branch 6: WaveWeights sum != 1
	{
		FMurimMotionConfig C;
		C.WaveWeights[0] = 0.4;
		C.WaveWeights[1] = 0.4;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects WaveWeight sum != 1"), C);
	}
	// Branch 7: SpeedCmSec out of [5, 90]
	{
		FMurimMotionConfig C;
		C.SpeedCmSec[3] = 4.9;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects SpeedCmSec<5"), C);
		C = FMurimMotionConfig{};
		C.SpeedCmSec[5] = 90.1;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects SpeedCmSec>90"), C);
	}
	// Branch 8: AmplitudeCm out of [1, 15]
	{
		FMurimMotionConfig C;
		C.AmplitudeCm[1] = 0.9;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects AmplitudeCm<1"), C);
		C = FMurimMotionConfig{};
		C.AmplitudeCm[0] = 15.1;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects AmplitudeCm>15"), C);
	}
	// Branch 9: GustLagSec out of [0, 0.5]
	{
		FMurimMotionConfig C;
		C.GustLagSec[0] = -0.01;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects GustLagSec<0"), C);
		C = FMurimMotionConfig{};
		C.GustLagSec[2] = 0.51;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects GustLagSec>0.5"), C);
	}
	// Branch 10: GustLagSec non-monotone
	{
		FMurimMotionConfig C;
		C.GustLagSec[0] = 0.0;
		C.GustLagSec[1] = 0.30;
		C.GustLagSec[2] = 0.15;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects non-monotone GustLagSec"), C);
	}
	// Branch 11: RopeSagCm out of [5, 30]
	{
		FMurimMotionConfig C;
		C.RopeSagCm = 4.9;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects RopeSagCm<5"), C);
		C = FMurimMotionConfig{};
		C.RopeSagCm = 30.1;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects RopeSagCm>30"), C);
	}
	// Branch 12: RunoffDecaySec out of [10, 60]
	{
		FMurimMotionConfig C;
		C.RunoffDecaySec = 9.9;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects RunoffDecaySec<10"), C);
		C = FMurimMotionConfig{};
		C.RunoffDecaySec = 60.1;
		AssertInvalidMotion(TEXT("T-CORE-18 ValidateConfig rejects RunoffDecaySec>60"), C);
	}

	return !HasAnyErrors();
}

// T-CORE-18: All 9 FMurimShelterGrid public methods, IsSegmentSheltered, ValidateCoverBox, exact 32/33 & 4096/4097, corrupt raw arrays.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShelterGridContractsT18Test,
                                 "MurimCore.Shelter.T_CORE_18_GridSegmentAndRawGuards",
                                 GMurimMotionCoreTestFlags)

bool FMurimShelterGridContractsT18Test::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();
	const double Inf = std::numeric_limits<double>::infinity();

	// 1. Default unbuilt grid: IsValidCompleteGrid, IsPointSheltered, IsSegmentSheltered, getters, Reset
	FMurimShelterGrid Grid;
	TestFalse(TEXT("T-CORE-18 Default grid invalid"), Grid.IsValidCompleteGrid());
	TestTrue(TEXT("T-CORE-18 Default GetBoxes empty"), Grid.GetBoxes().IsEmpty());
	TestTrue(TEXT("T-CORE-18 Default GetCells empty"), Grid.GetCells().IsEmpty());
	TestTrue(TEXT("T-CORE-18 Default GetIndices empty"), Grid.GetIndices().IsEmpty());
	TestFalse(TEXT("T-CORE-18 Unbuilt IsPointSheltered false"), Grid.IsPointSheltered(0.0, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Unbuilt IsSegmentSheltered false"),
	          Grid.IsSegmentSheltered(FMurimVec3{0.0, 0.0, 0.0}, FMurimVec3{0.0, 0.0, 500.0}));
	Grid.Reset();
	TestFalse(TEXT("T-CORE-18 Reset on empty grid remains invalid"), Grid.IsValidCompleteGrid());

	// 2. Build invalid inputs: empty, >4096, NaN, Inf, inverted X/Y/Z, RoofZ>6000
	FString Err;
	TestFalse(TEXT("T-CORE-18 Build rejects empty box list"), Grid.Build(TArray<FMurimCoverBox>{}, Err));
	TestFalse(TEXT("T-CORE-18 Empty error message populated"), Err.IsEmpty());

	TArray<FMurimCoverBox> TooMany;
	TooMany.SetNum(FMurimShelterGrid::MaxBoxes + 1);
	TestFalse(TEXT("T-CORE-18 Build rejects >4096 boxes"), Grid.Build(TooMany, Err));
	TestFalse(TEXT("T-CORE-18 >4096 error message populated"), Err.IsEmpty());

	auto CheckBadBox = [this](const TCHAR* Label, const FMurimCoverBox& BadBox)
	{
		FMurimShelterGrid G;
		FString BoxErr;
		TArray<FMurimCoverBox> One = {BadBox};
		TestFalse(Label, G.Build(One, BoxErr));
		TestFalse(Label, BoxErr.IsEmpty());
		TestFalse(Label, G.IsValidCompleteGrid());
		TestTrue(Label, G.GetBoxes().IsEmpty());
	};
	CheckBadBox(TEXT("T-CORE-18 Build rejects NaN coord"), FMurimCoverBox{Nan, 0.0, 0.0, 100.0, 100.0, 500.0});
	CheckBadBox(TEXT("T-CORE-18 Build rejects Inf coord"), FMurimCoverBox{0.0, 0.0, 0.0, Inf, 100.0, 500.0});
	CheckBadBox(TEXT("T-CORE-18 Build rejects inverted X"), FMurimCoverBox{500.0, 0.0, 0.0, 100.0, 100.0, 500.0});
	CheckBadBox(TEXT("T-CORE-18 Build rejects inverted Y"), FMurimCoverBox{0.0, 500.0, 0.0, 100.0, 100.0, 500.0});
	CheckBadBox(TEXT("T-CORE-18 Build rejects inverted Z"), FMurimCoverBox{0.0, 0.0, 600.0, 100.0, 100.0, 500.0});
	CheckBadBox(TEXT("T-CORE-18 Build rejects RoofZ > 6000"), FMurimCoverBox{0.0, 0.0, 0.0, 100.0, 100.0, 6000.1});

	// Exact RoofZ == 6000 passes
	{
		FMurimShelterGrid HighRoof;
		FString HighErr;
		TArray<FMurimCoverBox> HighBoxes = {FMurimCoverBox{0.0, 0.0, 100.0, 400.0, 400.0, 6000.0}};
		TestTrue(TEXT("T-CORE-18 Build accepts exact RoofZ == 6000"), HighRoof.Build(HighBoxes, HighErr));
		TestTrue(TEXT("T-CORE-18 Exact RoofZ == 6000 point sheltered"), HighRoof.IsPointSheltered(200.0, 200.0, 6000.0));
	}

	// Out-of-domain box skipped cleanly without failing Build; negative-straddling box hits FloorDivCell negative path
	{
		FMurimShelterGrid SpanGrid;
		FString SpanErr;
		TArray<FMurimCoverBox> SpanBoxes = {
		    FMurimCoverBox{-50000.0, -50000.0, 0.0, -40000.0, -40000.0, 500.0}, // wholly outside domain
		    FMurimCoverBox{-27000.0, -29000.0, 100.0, -26000.0, -28400.0, 500.0}, // straddles DomainMinX/Y
		};
		TestTrue(TEXT("T-CORE-18 Build handles out-of-domain + straddling boxes"), SpanGrid.Build(SpanBoxes, SpanErr));
		TestEqual(TEXT("T-CORE-18 GetBoxes stores all input boxes"), SpanGrid.GetBoxes().Num(), 2);
		TestTrue(TEXT("T-CORE-18 DomainMin corner of straddling box sheltered"),
		         SpanGrid.IsPointSheltered(-26400.0, -28800.0, 300.0));
		TestFalse(TEXT("T-CORE-18 Just outside DomainMin exposed"),
		          SpanGrid.IsPointSheltered(-26400.1, -28800.0, 300.0));
		TestFalse(TEXT("T-CORE-18 Out-of-domain box query returns exposed"),
		          SpanGrid.IsPointSheltered(-45000.0, -45000.0, 300.0));
	}

	// Exact 32 candidates/cell passes; 33 fails
	{
		TArray<FMurimCoverBox> Exact32;
		for (int32 i = 0; i < 32; ++i)
		{
			Exact32.Add(FMurimCoverBox{0.0, 0.0, 100.0, 400.0, 400.0, 500.0});
		}
		FMurimShelterGrid Grid32;
		FString Err32;
		TestTrue(TEXT("T-CORE-18 Exact 32 boxes/cell succeeds"), Grid32.Build(Exact32, Err32));
		TestTrue(TEXT("T-CORE-18 Grid32 IsValidCompleteGrid"), Grid32.IsValidCompleteGrid());
		TestEqual(TEXT("T-CORE-18 Grid32 GetBoxes == 32"), Grid32.GetBoxes().Num(), 32);
		TestEqual(TEXT("T-CORE-18 Grid32 GetIndices == 32"), Grid32.GetIndices().Num(), 32);
	}

	// 3. Valid build: 6 inclusive face boundaries, below FloorZ, NaN coords, getters, Reset
	TArray<FMurimCoverBox> Boxes;
	Boxes.Add(FMurimCoverBox{-2000.0, -1000.0, 200.0, 1000.0, 1000.0, 900.0});
	TestTrue(TEXT("T-CORE-18 Build valid box"), Grid.Build(Boxes, Err));
	TestTrue(TEXT("T-CORE-18 IsValidCompleteGrid true after Build"), Grid.IsValidCompleteGrid());
	TestEqual(TEXT("T-CORE-18 GetBoxes count == 1"), Grid.GetBoxes().Num(), 1);
	TestEqual(TEXT("T-CORE-18 GetCells count == 4609"), Grid.GetCells().Num(), 4609);
	TestEqual(TEXT("T-CORE-18 Prefix offsets start at 0"), Grid.GetCells()[0], 0);
	TestEqual(TEXT("T-CORE-18 Prefix end matches GetIndices.Num()"), Grid.GetCells()[4608], Grid.GetIndices().Num());
	TestTrue(TEXT("T-CORE-18 GetIndices non-empty"), !Grid.GetIndices().IsEmpty());

	// All 6 inclusive faces sheltered, 0.1 cm outside each face exposed
	TestTrue(TEXT("T-CORE-18 MinX face inclusive"), Grid.IsPointSheltered(-2000.0, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Outside MinX exposed"), Grid.IsPointSheltered(-2000.1, 0.0, 500.0));
	TestTrue(TEXT("T-CORE-18 MaxX face inclusive"), Grid.IsPointSheltered(1000.0, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Outside MaxX exposed"), Grid.IsPointSheltered(1000.1, 0.0, 500.0));
	TestTrue(TEXT("T-CORE-18 MinY face inclusive"), Grid.IsPointSheltered(0.0, -1000.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Outside MinY exposed"), Grid.IsPointSheltered(0.0, -1000.1, 500.0));
	TestTrue(TEXT("T-CORE-18 MaxY face inclusive"), Grid.IsPointSheltered(0.0, 1000.0, 500.0));
	TestFalse(TEXT("T-CORE-18 Outside MaxY exposed"), Grid.IsPointSheltered(0.0, 1000.1, 500.0));
	TestTrue(TEXT("T-CORE-18 FloorZ face inclusive"), Grid.IsPointSheltered(0.0, 0.0, 200.0));
	TestFalse(TEXT("T-CORE-18 Below FloorZ exposed"), Grid.IsPointSheltered(0.0, 0.0, 199.9));
	TestTrue(TEXT("T-CORE-18 RoofZ face inclusive"), Grid.IsPointSheltered(0.0, 0.0, 900.0));
	TestFalse(TEXT("T-CORE-18 Above RoofZ exposed"), Grid.IsPointSheltered(0.0, 0.0, 900.1));
	TestFalse(TEXT("T-CORE-18 NaN X exposed"), Grid.IsPointSheltered(Nan, 0.0, 500.0));
	TestFalse(TEXT("T-CORE-18 NaN Y exposed"), Grid.IsPointSheltered(0.0, Nan, 500.0));
	TestFalse(TEXT("T-CORE-18 NaN Z exposed"), Grid.IsPointSheltered(0.0, 0.0, Nan));

	// 4. IsSegmentSheltered: piercing mid-segment, exposed, zero-length, long segment (>16 steps)
	TestTrue(TEXT("T-CORE-18 Segment piercing cover mid-span is sheltered"),
	         Grid.IsSegmentSheltered(FMurimVec3{-2500.0, 0.0, 500.0}, FMurimVec3{1500.0, 0.0, 500.0}));
	TestTrue(TEXT("T-CORE-18 Vertical raindrop piercing roof is sheltered"),
	         Grid.IsSegmentSheltered(FMurimVec3{0.0, 0.0, 1200.0}, FMurimVec3{0.0, 0.0, 100.0}));
	TestFalse(TEXT("T-CORE-18 Exposed segment above roof returns false"),
	          Grid.IsSegmentSheltered(FMurimVec3{-2500.0, 0.0, 1100.0}, FMurimVec3{1500.0, 0.0, 1100.0}));
	TestTrue(TEXT("T-CORE-18 Zero-length segment inside box returns true"),
	         Grid.IsSegmentSheltered(FMurimVec3{0.0, 0.0, 500.0}, FMurimVec3{0.0, 0.0, 500.0}));
	TestFalse(TEXT("T-CORE-18 Zero-length segment outside box returns false"),
	          Grid.IsSegmentSheltered(FMurimVec3{5000.0, 0.0, 500.0}, FMurimVec3{5000.0, 0.0, 500.0}));
	TestTrue(TEXT("T-CORE-18 Long segment (>16 steps cap) crossing box returns true"),
	         Grid.IsSegmentSheltered(FMurimVec3{-10000.0, 0.0, 500.0}, FMurimVec3{10000.0, 0.0, 500.0}));
	TestFalse(TEXT("T-CORE-18 Long segment missing box returns false"),
	          Grid.IsSegmentSheltered(FMurimVec3{-10000.0, 5000.0, 500.0}, FMurimVec3{10000.0, 5000.0, 500.0}));

	// 5. QueryRawArrays guards: empty boxes w/ 4609 cells, corrupt Begin<0 / End<Begin / End>Indices, corrupt BoxIdx
	TArray<int32> ValidCells = Grid.GetCells();
	TArray<int32> ValidIndices = Grid.GetIndices();
	TestFalse(TEXT("T-CORE-18 QueryRawArrays empty boxes with 4609 cells -> false"),
	          FMurimShelterGrid::QueryRawArrays(TArray<FMurimCoverBox>{}, ValidCells, ValidIndices, {0.0, 0.0, 500.0}));

	// Locate cell index for (0, 0): Col = (0 - (-26400))/800 = 33, Row = (0 - (-28800))/800 = 36
	const int32 CenterCell = 36 * FMurimShelterGrid::GridCols + 33;
	{
		TArray<int32> NegBeginCells = ValidCells;
		NegBeginCells[CenterCell] = -1;
		TestFalse(TEXT("T-CORE-18 QueryRawArrays corrupt Begin<0 -> false"),
		          FMurimShelterGrid::QueryRawArrays(Boxes, NegBeginCells, ValidIndices, {0.0, 0.0, 500.0}));
	}
	{
		TArray<int32> InvSpanCells = ValidCells;
		InvSpanCells[CenterCell] = 2;
		InvSpanCells[CenterCell + 1] = 1;
		TestFalse(TEXT("T-CORE-18 QueryRawArrays corrupt End<Begin -> false"),
		          FMurimShelterGrid::QueryRawArrays(Boxes, InvSpanCells, ValidIndices, {0.0, 0.0, 500.0}));
	}
	{
		TArray<int32> OobEndCells = ValidCells;
		OobEndCells[CenterCell] = 0;
		OobEndCells[CenterCell + 1] = ValidIndices.Num() + 5;
		TestFalse(TEXT("T-CORE-18 QueryRawArrays corrupt End>Indices.Num -> false"),
		          FMurimShelterGrid::QueryRawArrays(Boxes, OobEndCells, ValidIndices, {0.0, 0.0, 500.0}));
	}
	{
		TArray<int32> MixedCells;
		MixedCells.SetNumZeroed(FMurimShelterGrid::PrefixOffsetCount);
		MixedCells[CenterCell] = 0;
		MixedCells[CenterCell + 1] = 3;
		TArray<int32> MixedIndices = {-1, 99, 0};
		TestTrue(TEXT("T-CORE-18 QueryRawArrays skips bad BoxIdx <0/>=Num and hits valid 0"),
		         FMurimShelterGrid::QueryRawArrays(Boxes, MixedCells, MixedIndices, {0.0, 0.0, 500.0}));
		TArray<int32> OnlyBadIndices = {-1, 99, -5};
		TestFalse(TEXT("T-CORE-18 QueryRawArrays all bad BoxIdx returns false"),
		          FMurimShelterGrid::QueryRawArrays(Boxes, MixedCells, OnlyBadIndices, {0.0, 0.0, 500.0}));
	}

	// 6. Reset clears a built grid completely and is idempotent on an already-empty grid
	Grid.Reset();
	TestFalse(TEXT("T-CORE-18 Reset invalidates grid"), Grid.IsValidCompleteGrid());
	TestTrue(TEXT("T-CORE-18 Reset clears Boxes"), Grid.GetBoxes().IsEmpty());
	TestTrue(TEXT("T-CORE-18 Reset clears Cells"), Grid.GetCells().IsEmpty());
	TestTrue(TEXT("T-CORE-18 Reset clears Indices"), Grid.GetIndices().IsEmpty());
	TestFalse(TEXT("T-CORE-18 Post-reset IsPointSheltered false"), Grid.IsPointSheltered(0.0, 0.0, 500.0));
	Grid.Reset();
	TestFalse(TEXT("T-CORE-18 Idempotent Reset on empty grid remains invalid"), Grid.IsValidCompleteGrid());
	TestTrue(TEXT("T-CORE-18 Idempotent Reset keeps Boxes empty"), Grid.GetBoxes().IsEmpty());

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
