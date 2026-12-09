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
			&& A.SunDirection.Z == B.SunDirection.Z;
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
