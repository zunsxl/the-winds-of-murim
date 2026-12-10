#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"

namespace
{
	constexpr EAutomationTestFlags GMurimWeatherTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;

	bool SnapshotsEqual(const FMurimWorldEnvironmentSnapshot& A, const FMurimWorldEnvironmentSnapshot& B)
	{
		return A.TimeOfDay01 == B.TimeOfDay01
			&& A.SeasonIndex == B.SeasonIndex
			&& A.SeasonProgress == B.SeasonProgress
			&& A.RainIntensity == B.RainIntensity
			&& A.SnowIntensity == B.SnowIntensity
			&& A.CloudCoverage == B.CloudCoverage
			&& A.Wetness == B.Wetness
			&& A.SnowCover == B.SnowCover
			&& A.FrostLevel == B.FrostLevel
			&& A.MistDensity == B.MistDensity
			&& A.WindStrength == B.WindStrength
			&& A.WindTime == B.WindTime
			&& A.WindDirection.X == B.WindDirection.X
			&& A.WindDirection.Y == B.WindDirection.Y
			&& A.DeciduousBareness == B.DeciduousBareness
			&& A.SpringBlossomWeight == B.SpringBlossomWeight
			&& A.SeasonalFoliageTint.R == B.SeasonalFoliageTint.R
			&& A.SeasonalFoliageTint.G == B.SeasonalFoliageTint.G
			&& A.SeasonalFoliageTint.B == B.SeasonalFoliageTint.B
			&& A.AutumnLeafFallActive == B.AutumnLeafFallActive
			&& A.SunDirection.X == B.SunDirection.X
			&& A.SunDirection.Y == B.SunDirection.Y
			&& A.SunDirection.Z == B.SunDirection.Z
			&& A.MoonDirection.X == B.MoonDirection.X
			&& A.MoonDirection.Y == B.MoonDirection.Y
			&& A.MoonDirection.Z == B.MoonDirection.Z
			&& A.PuddleFill == B.PuddleFill
			&& A.MorningMistWeight == B.MorningMistWeight
			&& A.SunbeamIntensity == B.SunbeamIntensity
			&& A.WarmFloraActivity == B.WarmFloraActivity
			&& A.WarmFloraYellowing == B.WarmFloraYellowing
			&& A.BlossomPetalWeight == B.BlossomPetalWeight
			&& A.SunlitMoteWeight == B.SunlitMoteWeight
			&& A.FireflyWeight == B.FireflyWeight
			&& A.WindGustStrength == B.WindGustStrength;
	}

	FMurimClockModel MakeClockAt(int32 Year, int32 SeasonIndex, int32 DayOfSeason, int32 TickInDay)
	{
		FMurimClockConfig Cfg;
		Cfg.InitialYear = Year;
		Cfg.InitialSeasonIndex = SeasonIndex;
		Cfg.InitialDayOfSeason = DayOfSeason;
		Cfg.InitialTickInDay = TickInDay;
		return FMurimClockModel(Cfg);
	}
}

// T-CORE-04: Two independent instances run 10 simulated years (576,000 ticks) with identical seed 20260101.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimWeatherT04Test,
	"MurimCore.Weather.T_CORE_04_TenYearSeededDeterminism",
	GMurimWeatherTestFlags)

bool FMurimWeatherT04Test::RunTest(const FString& Parameters)
{
	FMurimClockModel ClockA;
	FMurimClockModel ClockB;
	FMurimWeatherSeasonModel WeatherA(FMurimWeatherConfig{}, 20260101ULL);
	FMurimWeatherSeasonModel WeatherB(FMurimWeatherConfig{}, 20260101ULL);

	constexpr uint64 TotalTicksToRun = 576000ULL;
	for (uint64 Tick = 1; Tick <= TotalTicksToRun; ++Tick)
	{
		const uint64 TicksA = ClockA.Step(0.05);
		const uint64 TicksB = ClockB.Step(0.05);
		WeatherA.Update(ClockA, TicksA);
		WeatherB.Update(ClockB, TicksB);

		if (Tick % 1200ULL == 0ULL)
		{
			if (!TestEqual(TEXT("T-CORE-04 Year match"), ClockA.GetYear(), ClockB.GetYear())
				|| !TestEqual(TEXT("T-CORE-04 Weather match"), static_cast<uint8>(WeatherA.GetCurrentWeather()), static_cast<uint8>(WeatherB.GetCurrentWeather()))
				|| !TestEqual(TEXT("T-CORE-04 Pause state match"), WeatherA.GetSnapshot().bSimulationPaused, WeatherB.GetSnapshot().bSimulationPaused)
				|| !TestTrue(TEXT("T-CORE-04 Snapshot bit-identical"), SnapshotsEqual(WeatherA.GetSnapshot(), WeatherB.GetSnapshot())))
			{
				return false;
			}
		}
	}

	return true;
}

// T-CORE-05: 20-year season-bound weather invariant & cross-season precipitation guards (EC-10, AC-025).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimWeatherT05Test,
	"MurimCore.Weather.T_CORE_05_SeasonBoundsAndPrecipitationGuard",
	GMurimWeatherTestFlags)

bool FMurimWeatherT05Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);

	// 20 simulated years = 1,152,000 ticks
	for (uint64 Tick = 0; Tick < 1152000ULL; ++Tick)
	{
		const uint64 Stepped = Clock.Step(0.05);
		Weather.Update(Clock, Stepped);
		const EMurimSeason Season = Clock.GetSeason();
		if (Season == EMurimSeason::Winter)
		{
			if (!TestNotEqual(TEXT("T-CORE-05 No sustained Rain target in Winter"), static_cast<uint8>(Weather.GetTargetWeather()), static_cast<uint8>(EMurimWeatherState::Rain)))
			{
				return false;
			}
		}
		else
		{
			if (!TestNotEqual(TEXT("T-CORE-05 No sustained Snow target outside Winter"), static_cast<uint8>(Weather.GetTargetWeather()), static_cast<uint8>(EMurimWeatherState::Snow)))
			{
				return false;
			}
		}
	}

	// Forced Autumn -> Winter transition during active Rain
	FMurimClockConfig CustomClockCfg;
	CustomClockCfg.InitialSeasonIndex = 2; // Autumn
	CustomClockCfg.InitialDayOfSeason = 6;
	CustomClockCfg.InitialTickInDay = 2390;
	FMurimClockModel AutumnClock(CustomClockCfg);
	FMurimWeatherSeasonModel GuardWeather(FMurimWeatherConfig{}, 20260101ULL);
	GuardWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);

	for (int32 i = 0; i < 165; ++i)
	{
		const uint64 Stepped = AutumnClock.Step(0.05);
		GuardWeather.Update(AutumnClock, Stepped);
	}
	TestEqual(TEXT("T-CORE-05 Entered Winter"), static_cast<uint8>(AutumnClock.GetSeason()), static_cast<uint8>(EMurimSeason::Winter));
	TestEqual(TEXT("T-CORE-05 Rain blended out within 150 ticks"), GuardWeather.GetSnapshot().RainIntensity, 0.0);

	// Forced Winter -> Spring transition during active Snow
	CustomClockCfg.InitialSeasonIndex = 3; // Winter
	CustomClockCfg.InitialDayOfSeason = 6;
	CustomClockCfg.InitialTickInDay = 2390;
	FMurimClockModel WinterClock(CustomClockCfg);
	GuardWeather.ResetToSessionStart(20260101ULL);
	GuardWeather.ForceWeatherImmediate(EMurimWeatherState::Snow);

	for (int32 i = 0; i < 165; ++i)
	{
		const uint64 Stepped = WinterClock.Step(0.05);
		GuardWeather.Update(WinterClock, Stepped);
	}
	TestEqual(TEXT("T-CORE-05 Entered Spring"), static_cast<uint8>(WinterClock.GetSeason()), static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-05 Snow blended out within 150 ticks"), GuardWeather.GetSnapshot().SnowIntensity, 0.0);

	return true;
}

// T-CORE-06: Launch state, Rain/Snow/Autumn/Winter/Year-2 curves, and Pause freeze (AC-010, AC-013, AC-014).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimWeatherT06Test,
	"MurimCore.Weather.T_CORE_06_SeasonalCurvesAndPauseFreeze",
	GMurimWeatherTestFlags)

bool FMurimWeatherT06Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);
	const FMurimWorldEnvironmentSnapshot& Start = Weather.GetSnapshot();
	TestEqual(TEXT("T-CORE-06 Launch DeciduousBareness == 0.0"), Start.DeciduousBareness, 0.0);
	TestEqual(TEXT("T-CORE-06 Launch SpringBlossomWeight == 1.0"), Start.SpringBlossomWeight, 1.0);
	TestEqual(TEXT("T-CORE-06 Launch FrostLevel == 0.0"), Start.FrostLevel, 0.0);
	TestTrue(TEXT("T-CORE-06 Spring linear tint [1.12, 1.18, 0.68]"),
		FMath::IsNearlyEqual(Start.SeasonalFoliageTint.R, 1.12f, 1e-4f)
		&& FMath::IsNearlyEqual(Start.SeasonalFoliageTint.G, 1.18f, 1e-4f)
		&& FMath::IsNearlyEqual(Start.SeasonalFoliageTint.B, 0.68f, 1e-4f));

	// Exact season vertex linear tint checks (SeasonProgress = 0.0, 1.0, 2.0, 3.0)
	auto CheckSeasonStartTint = [this](int32 SeasonIdx, float ExpR, float ExpG, float ExpB, const TCHAR* Label)
	{
		FMurimClockConfig Cfg;
		Cfg.InitialSeasonIndex = SeasonIdx;
		Cfg.InitialDayOfSeason = 1;
		Cfg.InitialTickInDay = 0;
		FMurimClockModel TestClock(Cfg);
		FMurimWeatherSeasonModel TestWeather(FMurimWeatherConfig{}, 20260101ULL);
		TestWeather.Update(TestClock, 0);
		const auto& Tint = TestWeather.GetSnapshot().SeasonalFoliageTint;
		TestTrue(Label,
			FMath::IsNearlyEqual(Tint.R, ExpR, 1e-4f)
			&& FMath::IsNearlyEqual(Tint.G, ExpG, 1e-4f)
			&& FMath::IsNearlyEqual(Tint.B, ExpB, 1e-4f));
	};
	CheckSeasonStartTint(1, 0.64f, 1.08f, 0.56f, TEXT("T-CORE-06 Summer linear tint [0.64, 1.08, 0.56]"));
	CheckSeasonStartTint(2, 1.95f, 0.42f, 0.12f, TEXT("T-CORE-06 Autumn linear tint [1.95, 0.42, 0.12]"));
	CheckSeasonStartTint(3, 0.78f, 0.72f, 0.64f, TEXT("T-CORE-06 Winter linear tint [0.78, 0.72, 0.64]"));

	// Rain saturation over 200 ticks (2.0 game hours)
	Weather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	for (int32 i = 0; i < 200; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-06 Wetness saturates to 1.0 in Rain"), FMath::IsNearlyEqual(Weather.GetSnapshot().Wetness, 1.0, 1e-6));

	// Pause freeze verification
	const FMurimWorldEnvironmentSnapshot PrePause = Weather.GetSnapshot();
	Clock.SetPaused(true);
	for (int32 i = 0; i < 40; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-06 Snapshot frozen while paused"), SnapshotsEqual(PrePause, Weather.GetSnapshot()));

	// Advance into Autumn dry vs wet check
	Clock.SetPaused(false);
	FMurimClockConfig AutumnCfg;
	AutumnCfg.InitialSeasonIndex = 2; // Autumn
	AutumnCfg.InitialDayOfSeason = 2;
	AutumnCfg.InitialTickInDay = 1200;
	FMurimClockModel AutumnClock(AutumnCfg);
	FMurimWeatherSeasonModel AutumnWeather(FMurimWeatherConfig{}, 20260101ULL);
	AutumnWeather.Update(AutumnClock, AutumnClock.Step(0.05));
	TestEqual(TEXT("T-CORE-06 Dry Autumn leaf fall active"), AutumnWeather.GetSnapshot().AutumnLeafFallActive, 1.0);

	AutumnWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	AutumnWeather.Update(AutumnClock, AutumnClock.Step(0.05));
	TestEqual(TEXT("T-CORE-06 Wet Autumn suppresses leaf fall"), AutumnWeather.GetSnapshot().AutumnLeafFallActive, 0.0);

	// Winter Snow & Frost & Bareness
	FMurimClockConfig WinterCfg;
	WinterCfg.InitialSeasonIndex = 3; // Winter
	WinterCfg.InitialDayOfSeason = 3;
	WinterCfg.InitialTickInDay = 0;
	FMurimClockModel WinterClock(WinterCfg);
	FMurimWeatherSeasonModel WinterWeather(FMurimWeatherConfig{}, 20260101ULL);
	WinterWeather.ForceWeatherImmediate(EMurimWeatherState::Snow);
	for (int32 i = 0; i < 400; ++i)
	{
		WinterWeather.Update(WinterClock, WinterClock.Step(0.05));
	}
	TestEqual(TEXT("T-CORE-06 Winter DeciduousBareness == 1.0"), WinterWeather.GetSnapshot().DeciduousBareness, 1.0);
	TestEqual(TEXT("T-CORE-06 Winter FrostLevel == 1.0"), WinterWeather.GetSnapshot().FrostLevel, 1.0);
	TestTrue(TEXT("T-CORE-06 Winter SnowCover saturates"), FMath::IsNearlyEqual(WinterWeather.GetSnapshot().SnowCover, 1.0, 1e-6));

	// Paused Winter -> Spring override zeroes SnowCover, FrostLevel, and SnowIntensity immediately
	WinterClock.SetPaused(true);
	FMurimClockConfig SpringJumpCfg;
	SpringJumpCfg.InitialSeasonIndex = 0; // Spring
	SpringJumpCfg.InitialDayOfSeason = 1;
	SpringJumpCfg.InitialTickInDay = 200;
	WinterClock.Configure(SpringJumpCfg);
	WinterClock.SetPaused(true);
	WinterWeather.SyncAfterClockOverride(WinterClock);
	WinterWeather.ForceWeatherImmediate(EMurimWeatherState::Clear);
	WinterWeather.SyncAfterClockOverride(WinterClock);
	TestEqual(TEXT("T-CORE-06 Winter->Spring paused snap zeroes SnowCover"), WinterWeather.GetSnapshot().SnowCover, 0.0);
	TestEqual(TEXT("T-CORE-06 Winter->Spring paused snap zeroes FrostLevel"), WinterWeather.GetSnapshot().FrostLevel, 0.0);
	TestEqual(TEXT("T-CORE-06 Winter->Spring paused snap zeroes SnowIntensity"), WinterWeather.GetSnapshot().SnowIntensity, 0.0);

	return true;
}

// T-CORE-11: v0.1.1 PuddleFill, MorningMistWeight, SunbeamIntensity, WarmFloraActivity/Yellowing, and Pause freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimWeatherT11Test,
	"MurimCore.Weather.T_CORE_11_AtmosphericPuddleAndFloraCurves",
	GMurimWeatherTestFlags)

bool FMurimWeatherT11Test::RunTest(const FString& Parameters)
{
	// 1. PuddleFill: trails Wetness >= 0.25, decays post-rain, drains in Winter
	FMurimClockModel Clock;
	FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);
	TestEqual(TEXT("T-CORE-11 Initial PuddleFill == 0.0"), Weather.GetSnapshot().PuddleFill, 0.0);

	Weather.ForceWeatherTransition(EMurimWeatherState::Rain);
	for (int32 i = 0; i < 30; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-11 Wetness < 0.25 early in rain"), Weather.GetSnapshot().Wetness < 0.25);
	TestEqual(TEXT("T-CORE-11 PuddleFill trails Wetness >= 0.25"), Weather.GetSnapshot().PuddleFill, 0.0);

	for (int32 i = 0; i < 400; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	const double RainPeakPuddle = Weather.GetSnapshot().PuddleFill;
	TestTrue(TEXT("T-CORE-11 PuddleFill accumulates in Rain"), RainPeakPuddle > 0.50);

	Weather.ForceWeatherTransition(EMurimWeatherState::Clear);
	for (int32 i = 0; i < 300; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-11 PuddleFill decays post-rain"), Weather.GetSnapshot().PuddleFill < RainPeakPuddle);

	// Autumn Rain -> Winter rollover drains PuddleFill to 0.0
	FMurimClockModel AutumnClock = MakeClockAt(1, 2, 6, 2390);
	FMurimWeatherSeasonModel WinterRolloverWeather(FMurimWeatherConfig{}, 20260101ULL);
	WinterRolloverWeather.SyncAfterClockOverride(AutumnClock);
	WinterRolloverWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	TestEqual(TEXT("T-CORE-11 ForceWeatherImmediate(Rain) sets PuddleFill == 1.0 in Autumn"),
		WinterRolloverWeather.GetSnapshot().PuddleFill, 1.0);
	for (int32 i = 0; i < 150; ++i)
	{
		WinterRolloverWeather.Update(AutumnClock, AutumnClock.Step(0.05));
	}
	TestEqual(TEXT("T-CORE-11 Entered Winter"), static_cast<uint8>(AutumnClock.GetSeason()), static_cast<uint8>(EMurimSeason::Winter));
	TestEqual(TEXT("T-CORE-11 PuddleFill reaches 0.0 in Winter"), WinterRolloverWeather.GetSnapshot().PuddleFill, 0.0);

	// 2. MorningMistWeight: 1.0 in Spring-Autumn Clear Tick 600, 0.0 in Winter Clear Tick 600 & 07:30 launch
	for (int32 SeasonIdx = 0; SeasonIdx < 4; ++SeasonIdx)
	{
		FMurimClockModel DawnClock = MakeClockAt(1, SeasonIdx, 1, 600);
		FMurimWeatherSeasonModel DawnWeather(FMurimWeatherConfig{}, 20260101ULL);
		DawnWeather.SyncAfterClockOverride(DawnClock);
		const double ExpectedMist = (SeasonIdx == 3) ? 0.0 : 1.0;
		TestTrue(TEXT("T-CORE-11 MorningMistWeight at Clear Tick 600"),
			FMath::IsNearlyEqual(DawnWeather.GetSnapshot().MorningMistWeight, ExpectedMist, 1e-6));
	}
	TestEqual(TEXT("T-CORE-11 Launch 07:30 MorningMistWeight == 0.0"), Weather.GetSnapshot().MorningMistWeight, 0.0);

	// 3. SunbeamIntensity: 0.85 Dawn/Dusk, 0.55 Day, 0.0 Night & Overcast/Rain/Snow
	auto CheckSunbeam = [this](int32 SeasonIdx, int32 TickInDay, EMurimWeatherState State, double Expected)
	{
		FMurimClockModel TestClock = MakeClockAt(1, SeasonIdx, 1, TickInDay);
		FMurimWeatherSeasonModel TestWeather(FMurimWeatherConfig{}, 20260101ULL);
		TestWeather.ForceWeatherImmediate(State);
		TestWeather.SyncAfterClockOverride(TestClock);
		return FMath::IsNearlyEqual(TestWeather.GetSnapshot().SunbeamIntensity, Expected, 1e-6);
	};
	TestTrue(TEXT("T-CORE-11 Clear Dawn SunbeamIntensity == 0.85"), CheckSunbeam(0, 600, EMurimWeatherState::Clear, 0.85));
	TestTrue(TEXT("T-CORE-11 Clear Day SunbeamIntensity == 0.55"), CheckSunbeam(0, 1200, EMurimWeatherState::Clear, 0.55));
	TestTrue(TEXT("T-CORE-11 Clear Dusk SunbeamIntensity == 0.85"), CheckSunbeam(0, 1900, EMurimWeatherState::Clear, 0.85));
	TestTrue(TEXT("T-CORE-11 Clear Night SunbeamIntensity == 0.0"), CheckSunbeam(0, 2200, EMurimWeatherState::Clear, 0.0));
	TestTrue(TEXT("T-CORE-11 Overcast Day SunbeamIntensity == 0.0"), CheckSunbeam(0, 1200, EMurimWeatherState::OvercastMist, 0.0));
	TestTrue(TEXT("T-CORE-11 Rain Day SunbeamIntensity == 0.0"), CheckSunbeam(0, 1200, EMurimWeatherState::Rain, 0.0));
	TestTrue(TEXT("T-CORE-11 Snow Day SunbeamIntensity == 0.0"), CheckSunbeam(3, 1200, EMurimWeatherState::Snow, 0.0));

	// 4. WarmFloraActivity & WarmFloraYellowing: Spring -> Summer -> Autumn -> Winter -> Year 2 Spring
	auto CheckFlora = [this](int32 Year, int32 SeasonIdx, int32 Day, int32 Tick, double ExpAct, double ExpYel)
	{
		FMurimClockModel TestClock = MakeClockAt(Year, SeasonIdx, Day, Tick);
		FMurimWeatherSeasonModel TestWeather(FMurimWeatherConfig{}, 20260101ULL);
		TestWeather.SyncAfterClockOverride(TestClock);
		return FMath::IsNearlyEqual(TestWeather.GetSnapshot().WarmFloraActivity, ExpAct, 1e-6)
			&& FMath::IsNearlyEqual(TestWeather.GetSnapshot().WarmFloraYellowing, ExpYel, 1e-6);
	};
	TestTrue(TEXT("T-CORE-11 Year 1 Spring flora active"), CheckFlora(1, 0, 1, 750, 1.0, 0.0));
	TestTrue(TEXT("T-CORE-11 Summer flora active"), CheckFlora(1, 1, 3, 1200, 1.0, 0.0));
	TestTrue(TEXT("T-CORE-11 Late Autumn flora dormant & yellow"), CheckFlora(1, 2, 6, 2000, 0.0, 1.0));
	TestTrue(TEXT("T-CORE-11 Winter WarmFloraActivity == 0.0"), CheckFlora(1, 3, 3, 1200, 0.0, 1.0));
	TestTrue(TEXT("T-CORE-11 Year 2 Spring Day 1 Tick 0 flora wakes from 0.0"), CheckFlora(2, 0, 1, 0, 0.0, 0.0));
	TestTrue(TEXT("T-CORE-11 Year 2 Spring Day 1 Tick 1800 flora full"), CheckFlora(2, 0, 1, 1800, 1.0, 0.0));

	// 5. SyncAfterClockOverride into Winter enforces ambient SnowCover floor identically to continuous progression
	FMurimClockModel ContinuousWinterClock = MakeClockAt(1, 3, 1, 0);
	FMurimWeatherSeasonModel ContinuousWinterWeather(FMurimWeatherConfig{}, 20260101ULL);
	ContinuousWinterWeather.ForceWeatherImmediate(EMurimWeatherState::Clear);
	ContinuousWinterWeather.SyncAfterClockOverride(ContinuousWinterClock);
	for (int32 i = 0; i < 1200; ++i)
	{
		ContinuousWinterWeather.ForceWeatherImmediate(EMurimWeatherState::Clear);
		ContinuousWinterWeather.Update(ContinuousWinterClock, ContinuousWinterClock.Step(0.05));
	}

	FMurimClockModel JumpWinterEarlyClock = MakeClockAt(1, 3, 1, 1200);
	FMurimWeatherSeasonModel JumpWinterEarlyWeather(FMurimWeatherConfig{}, 20260101ULL);
	JumpWinterEarlyWeather.ForceWeatherImmediate(EMurimWeatherState::Clear);
	JumpWinterEarlyWeather.SyncAfterClockOverride(JumpWinterEarlyClock);
	TestTrue(TEXT("T-CORE-11 SyncAfterClockOverride Winter Day 1 Tick 1200 SnowCover matches continuous Clear floor 0.0625"),
		FMath::IsNearlyEqual(JumpWinterEarlyWeather.GetSnapshot().SnowCover, ContinuousWinterWeather.GetSnapshot().SnowCover, 1e-6)
		&& FMath::IsNearlyEqual(JumpWinterEarlyWeather.GetSnapshot().SnowCover, 0.0625, 1e-6));

	FMurimClockModel JumpWinterMidClock = MakeClockAt(1, 3, 3, 1200);
	FMurimWeatherSeasonModel JumpWinterMidWeather(FMurimWeatherConfig{}, 20260101ULL);
	JumpWinterMidWeather.ForceWeatherImmediate(EMurimWeatherState::Clear);
	JumpWinterMidWeather.SyncAfterClockOverride(JumpWinterMidClock);
	TestTrue(TEXT("T-CORE-11 SyncAfterClockOverride Winter Day 3 Tick 1200 SnowCover reaches ambient floor 0.25"),
		FMath::IsNearlyEqual(JumpWinterMidWeather.GetSnapshot().SnowCover, 0.25, 1e-6));

	// 6. Pause freeze check across all v0.1.1 curves
	FMurimClockModel PauseClock = MakeClockAt(1, 0, 1, 600);
	FMurimWeatherSeasonModel PauseWeather(FMurimWeatherConfig{}, 20260101ULL);
	PauseWeather.SyncAfterClockOverride(PauseClock);
	const FMurimWorldEnvironmentSnapshot PrePause = PauseWeather.GetSnapshot();
	PauseClock.SetPaused(true);
	for (int32 i = 0; i < 40; ++i)
	{
		PauseWeather.Update(PauseClock, PauseClock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-11 All curves freeze identically when paused"), SnapshotsEqual(PrePause, PauseWeather.GetSnapshot()));
	TestTrue(TEXT("T-CORE-11 Snapshot reports bSimulationPaused"), PauseWeather.GetSnapshot().bSimulationPaused);

	return true;
}

// T-CORE-12: v0.1.1 Ambient VFX weights (BlossomPetalWeight, SunlitMoteWeight, FireflyWeight), LUT WindGustStrength, and Pause freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimWeatherT12Test,
	"MurimCore.Weather.T_CORE_12_AmbientVfxWindowsSlewsAndWindGusts",
	GMurimWeatherTestFlags)

bool FMurimWeatherT12Test::RunTest(const FString& Parameters)
{
	// 1. Exhaustive 4 seasons x 4 daily phases x 4 weather states matrix (EC-17)
	const int32 PhaseTicks[4] = {600, 1200, 1900, 2200};
	const EMurimWeatherState WeatherStates[4] = {
		EMurimWeatherState::Clear,
		EMurimWeatherState::OvercastMist,
		EMurimWeatherState::Rain,
		EMurimWeatherState::Snow
	};
	for (int32 S = 0; S < 4; ++S)
	{
		for (int32 P = 0; P < 4; ++P)
		{
			for (int32 W = 0; W < 4; ++W)
			{
				FMurimClockModel CellClock = MakeClockAt(1, S, 1, PhaseTicks[P]);
				FMurimWeatherSeasonModel CellWeather(FMurimWeatherConfig{}, 20260101ULL);
				CellWeather.ForceWeatherImmediate(WeatherStates[W]);
				CellWeather.SyncAfterClockOverride(CellClock);
				// Note: SyncAfterClockOverride forces Snow->Clear outside Winter and Rain->OvercastMist in Winter.
				const EMurimWeatherState EffectiveWeather = CellWeather.GetCurrentWeather();
				const bool bDry = (EffectiveWeather == EMurimWeatherState::Clear || EffectiveWeather == EMurimWeatherState::OvercastMist);
				const auto& Snap = CellWeather.GetSnapshot();

				const bool bExpectPetal = (S == 0) && bDry;
				const bool bExpectMote = (S != 3) && (EffectiveWeather == EMurimWeatherState::Clear) && (P != 3);
				const bool bExpectFirefly = (S == 0 || S == 1) && bDry && (P == 2 || P == 3);

				if (!TestEqual(TEXT("T-CORE-12 BlossomPetalWeight EC-17 gate"), Snap.BlossomPetalWeight > 0.5, bExpectPetal)
					|| !TestEqual(TEXT("T-CORE-12 SunlitMoteWeight EC-17 gate"), Snap.SunlitMoteWeight > 0.5, bExpectMote)
					|| !TestEqual(TEXT("T-CORE-12 FireflyWeight EC-17 gate"), Snap.FireflyWeight > 0.5, bExpectFirefly))
				{
					return false;
				}
			}
		}
	}

	// 2. Smooth 0.025/tick slew with zero single-frame pops on weather entry
	FMurimClockModel SlewClock = MakeClockAt(1, 0, 1, 2200); // Spring Night
	FMurimWeatherSeasonModel SlewWeather(FMurimWeatherConfig{}, 20260101ULL);
	SlewWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	SlewWeather.SyncAfterClockOverride(SlewClock);
	TestEqual(TEXT("T-CORE-12 Rain Night FireflyWeight == 0.0"), SlewWeather.GetSnapshot().FireflyWeight, 0.0);

	SlewWeather.ForceWeatherTransition(EMurimWeatherState::Clear);
	double PrevFirefly = SlewWeather.GetSnapshot().FireflyWeight;
	for (int32 Tick = 1; Tick <= 210; ++Tick)
	{
		SlewWeather.Update(SlewClock, SlewClock.Step(0.05));
		const double Cur = SlewWeather.GetSnapshot().FireflyWeight;
		if (!TestTrue(TEXT("T-CORE-12 FireflyWeight slew <= 0.025 + eps per tick"), FMath::Abs(Cur - PrevFirefly) <= 0.025001))
		{
			return false;
		}
		PrevFirefly = Cur;
	}
	TestTrue(TEXT("T-CORE-12 FireflyWeight reaches 1.0 after blend + slew"), FMath::IsNearlyEqual(PrevFirefly, 1.0, 1e-6));

	// 3. Deterministic LUT WindGustStrength variation & Rain/Snow amplification
	auto MeasureMaxWindGust = [](int32 SeasonIdx, EMurimWeatherState State) -> double
	{
		FMurimClockModel WindClock = MakeClockAt(1, SeasonIdx, 1, 1000);
		FMurimWeatherSeasonModel WindWeather(FMurimWeatherConfig{}, 20260101ULL);
		WindWeather.ForceWeatherImmediate(State);
		WindWeather.SyncAfterClockOverride(WindClock);
		double MaxGust = 0.0;
		for (int32 i = 0; i < 300; ++i)
		{
			WindWeather.Update(WindClock, WindClock.Step(0.05));
			MaxGust = FMath::Max(MaxGust, WindWeather.GetSnapshot().WindGustStrength);
		}
		return MaxGust;
	};
	const double ClearGust = MeasureMaxWindGust(0, EMurimWeatherState::Clear);
	const double RainGust = MeasureMaxWindGust(0, EMurimWeatherState::Rain);
	const double SnowGust = MeasureMaxWindGust(3, EMurimWeatherState::Snow);
	TestTrue(TEXT("T-CORE-12 Rain WindGustStrength > Clear"), RainGust > ClearGust);
	TestTrue(TEXT("T-CORE-12 Snow WindGustStrength > Clear"), SnowGust > ClearGust);

	// Immediate weather override recomputes WindGustStrength in lockstep with WindStrength
	FMurimWeatherSeasonModel ImmediateGustWeather(FMurimWeatherConfig{}, 20260101ULL);
	const double InitialClearGust = ImmediateGustWeather.GetSnapshot().WindGustStrength;
	ImmediateGustWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	TestTrue(TEXT("T-CORE-12 ForceWeatherImmediate(Rain) updates WindGustStrength immediately"),
		ImmediateGustWeather.GetSnapshot().WindGustStrength > InitialClearGust);

	// 4. Pause freeze for all 4 curves (EC-16)
	const FMurimWorldEnvironmentSnapshot PrePause = SlewWeather.GetSnapshot();
	SlewClock.SetPaused(true);
	for (int32 i = 0; i < 40; ++i)
	{
		SlewWeather.Update(SlewClock, SlewClock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-12 Ambient weights & WindGustStrength freeze when paused"),
		SnapshotsEqual(PrePause, SlewWeather.GetSnapshot()));
	TestTrue(TEXT("T-CORE-12 Snapshot reports bSimulationPaused"), SlewWeather.GetSnapshot().bSimulationPaused);

	return true;
}
