#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"

namespace
{
constexpr EAutomationTestFlags GMurimWeatherTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

bool SnapshotsEqual(const FMurimWorldEnvironmentSnapshot& A, const FMurimWorldEnvironmentSnapshot& B)
{
	return A.TimeOfDay01 == B.TimeOfDay01 && A.SeasonIndex == B.SeasonIndex && A.SeasonProgress == B.SeasonProgress &&
	       A.RainIntensity == B.RainIntensity && A.SnowIntensity == B.SnowIntensity &&
	       A.CloudCoverage == B.CloudCoverage && A.Wetness == B.Wetness && A.SnowCover == B.SnowCover &&
	       A.FrostLevel == B.FrostLevel && A.MistDensity == B.MistDensity && A.WindStrength == B.WindStrength &&
	       A.WindTime == B.WindTime && A.WindDirection.X == B.WindDirection.X &&
	       A.WindDirection.Y == B.WindDirection.Y && A.DeciduousBareness == B.DeciduousBareness &&
	       A.SpringBlossomWeight == B.SpringBlossomWeight &&
	       A.SeasonalFoliageTint.R == B.SeasonalFoliageTint.R &&
	       A.SeasonalFoliageTint.G == B.SeasonalFoliageTint.G &&
	       A.SeasonalFoliageTint.B == B.SeasonalFoliageTint.B &&
	       A.AutumnLeafFallActive == B.AutumnLeafFallActive && A.SunDirection.X == B.SunDirection.X &&
	       A.SunDirection.Y == B.SunDirection.Y && A.SunDirection.Z == B.SunDirection.Z &&
	       A.MoonDirection.X == B.MoonDirection.X && A.MoonDirection.Y == B.MoonDirection.Y &&
	       A.MoonDirection.Z == B.MoonDirection.Z && A.PuddleFill == B.PuddleFill &&
	       A.MorningMistWeight == B.MorningMistWeight && A.SunbeamIntensity == B.SunbeamIntensity &&
	       A.WarmFloraActivity == B.WarmFloraActivity && A.WarmFloraYellowing == B.WarmFloraYellowing &&
	       A.BlossomPetalWeight == B.BlossomPetalWeight && A.SunlitMoteWeight == B.SunlitMoteWeight &&
	       A.FireflyWeight == B.FireflyWeight && A.WindGustStrength == B.WindGustStrength &&
	       A.UrbanLightWeight == B.UrbanLightWeight;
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
} // namespace

// T-CORE-05: Seeded Markov determinism across all 4 seasons + cross-season guards (EC-13).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherT05Test,
                                 "MurimCore.Weather.T_CORE_05_SeasonBoundsDeterminismAndGuards",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherT05Test::RunTest(const FString& Parameters)
{
	FMurimClockModel ClockA;
	FMurimClockModel ClockB;
	FMurimWeatherSeasonModel WeatherA(FMurimWeatherConfig{}, 20260101ULL);
	FMurimWeatherSeasonModel WeatherB(FMurimWeatherConfig{}, 20260101ULL);

	// 1 full year via coupled Pass Time quanta + real-time steps (1,036,800 ticks)
	for (int32 Day = 0; Day < 24; ++Day)
	{
		WeatherA.AdvanceForPassTime(ClockA, 43100ULL);
		WeatherB.AdvanceForPassTime(ClockB, 43100ULL);
		for (int32 T = 0; T < 100; ++T)
		{
			WeatherA.Update(ClockA, ClockA.Step(0.05));
			WeatherB.Update(ClockB, ClockB.Step(0.05));
			const EMurimSeason Season = ClockA.GetSeason();
			if (Season == EMurimSeason::Winter)
			{
				if (!TestNotEqual(TEXT("T-CORE-05 No sustained Rain target in Winter"),
				                  static_cast<uint8>(WeatherA.GetTargetWeather()),
				                  static_cast<uint8>(EMurimWeatherState::Rain)))
				{
					return false;
				}
			}
			else
			{
				if (!TestNotEqual(TEXT("T-CORE-05 No sustained Snow target outside Winter"),
				                  static_cast<uint8>(WeatherA.GetTargetWeather()),
				                  static_cast<uint8>(EMurimWeatherState::Snow)))
				{
					return false;
				}
			}
		}
		if (!TestEqual(TEXT("T-CORE-05 Determinism year"), ClockA.GetYear(), ClockB.GetYear()) ||
		    !TestTrue(TEXT("T-CORE-05 Determinism snapshot bit-identical"),
		              SnapshotsEqual(WeatherA.GetSnapshot(), WeatherB.GetSnapshot())))
		{
			return false;
		}
	}

	// Forced Autumn -> Winter transition during active Rain
	FMurimClockModel AutumnClock = MakeClockAt(1, 2, 6, 43190);
	FMurimWeatherSeasonModel GuardWeather(FMurimWeatherConfig{}, 20260101ULL);
	GuardWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
	GuardWeather.AdvanceForPassTime(AutumnClock, 2000ULL);
	TestEqual(TEXT("T-CORE-05 Entered Winter"), static_cast<uint8>(AutumnClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Winter));
	TestEqual(TEXT("T-CORE-05 Rain blended out within 1800 ticks"), GuardWeather.GetSnapshot().RainIntensity, 0.0);

	// Forced Winter -> Spring transition during active Snow
	FMurimClockModel WinterClock = MakeClockAt(1, 3, 6, 43190);
	GuardWeather.ResetToSessionStart(20260101ULL);
	GuardWeather.ForceWeatherImmediate(EMurimWeatherState::Snow);
	GuardWeather.AdvanceForPassTime(WinterClock, 2000ULL);
	TestEqual(TEXT("T-CORE-05 Entered Spring"), static_cast<uint8>(WinterClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-05 Snow blended out within 1800 ticks"), GuardWeather.GetSnapshot().SnowIntensity, 0.0);

	return !HasAnyErrors();
}

// T-CORE-06: Seasonal foliage tint plateau (Days 1-4), DeciduousBareness, SpringBlossomWeight, WarmFloraActivity.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherT06Test, "MurimCore.Weather.T_CORE_06_SeasonalCurvesAcrossYear1",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherT06Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);
	const FMurimWorldEnvironmentSnapshot& Start = Weather.GetSnapshot();
	TestEqual(TEXT("T-CORE-06 Launch DeciduousBareness == 0.0"), Start.DeciduousBareness, 0.0);
	TestEqual(TEXT("T-CORE-06 Launch SpringBlossomWeight == 1.0"), Start.SpringBlossomWeight, 1.0);
	TestEqual(TEXT("T-CORE-06 Launch FrostLevel == 0.0"), Start.FrostLevel, 0.0);
	TestTrue(TEXT("T-CORE-06 Spring linear tint [0.95, 1.01, 0.86]"),
	         FMath::IsNearlyEqual(Start.SeasonalFoliageTint.R, 0.95f, 1e-4f) &&
	             FMath::IsNearlyEqual(Start.SeasonalFoliageTint.G, 1.01f, 1e-4f) &&
	             FMath::IsNearlyEqual(Start.SeasonalFoliageTint.B, 0.86f, 1e-4f));

	auto CheckSeasonStartTint = [this](int32 SeasonIdx, float ExpR, float ExpG, float ExpB, const TCHAR* Label)
	{
		FMurimClockModel TestClock = MakeClockAt(1, SeasonIdx, 1, 0);
		FMurimWeatherSeasonModel TestWeather(FMurimWeatherConfig{}, 20260101ULL);
		TestWeather.Update(TestClock, 0);
		const auto& Tint = TestWeather.GetSnapshot().SeasonalFoliageTint;
		TestTrue(Label, FMath::IsNearlyEqual(Tint.R, ExpR, 1e-4f) &&
		                    FMath::IsNearlyEqual(Tint.G, ExpG, 1e-4f) &&
		                    FMath::IsNearlyEqual(Tint.B, ExpB, 1e-4f));
	};
	CheckSeasonStartTint(1, 0.82f, 0.94f, 0.76f, TEXT("T-CORE-06 Summer linear tint [0.82, 0.94, 0.76]"));
	CheckSeasonStartTint(2, 1.68f, 0.52f, 0.18f, TEXT("T-CORE-06 Autumn linear tint [1.68, 0.52, 0.18]"));
	CheckSeasonStartTint(3, 0.78f, 0.74f, 0.68f, TEXT("T-CORE-06 Winter linear tint [0.78, 0.74, 0.68]"));

	// Winter bareness & frost check
	FMurimClockModel WinterClock = MakeClockAt(1, 3, 3, 0);
	FMurimWeatherSeasonModel WinterWeather(FMurimWeatherConfig{}, 20260101ULL);
	WinterWeather.SyncAfterClockOverride(WinterClock);
	TestEqual(TEXT("T-CORE-06 Winter Day 3 DeciduousBareness == 1.0"), WinterWeather.GetSnapshot().DeciduousBareness, 1.0);
	TestEqual(TEXT("T-CORE-06 Winter Day 3 FrostLevel == 1.0"), WinterWeather.GetSnapshot().FrostLevel, 1.0);
	TestEqual(TEXT("T-CORE-06 Winter Day 3 WarmFloraActivity == 0.0"), WinterWeather.GetSnapshot().WarmFloraActivity, 0.0);

	return !HasAnyErrors();
}

// T-CORE-11: Rain wetness/puddle fill, drying decay, Autumn->Winter puddle drain & snow cover at 43200 ticks/day.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherT11Test,
                                 "MurimCore.Weather.T_CORE_11_WetnessPuddleDrainAndSnowAt43200Ticks",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherT11Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);
	TestEqual(TEXT("T-CORE-11 Initial PuddleFill == 0.0"), Weather.GetSnapshot().PuddleFill, 0.0);

	Weather.ForceWeatherTransition(EMurimWeatherState::Rain);
	// Step 1.5 hours (2700 ticks) -> Rain saturates Wetness and builds PuddleFill
	for (int32 i = 0; i < 540; ++i)
	{
		Weather.Update(Clock, Clock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-11 Wetness < 0.25 early in 1800-tick rain blend"), Weather.GetSnapshot().Wetness < 0.25);

	Weather.AdvanceForPassTime(Clock, 5400ULL); // +3.0 h in Rain
	const double RainPeakPuddle = Weather.GetSnapshot().PuddleFill;
	TestTrue(TEXT("T-CORE-11 PuddleFill accumulates in Rain"), RainPeakPuddle > 0.50);

	Weather.ForceWeatherTransition(EMurimWeatherState::Clear);
	Weather.AdvanceForPassTime(Clock, 5400ULL);
	TestTrue(TEXT("T-CORE-11 PuddleFill decays post-rain"), Weather.GetSnapshot().PuddleFill < RainPeakPuddle);

	// Autumn Rain -> Winter rollover drains PuddleFill to 0.0
	FMurimClockModel AutumnClock = MakeClockAt(1, 2, 6, 43100);
	FMurimWeatherSeasonModel WinterRollover(FMurimWeatherConfig{}, 20260101ULL);
	WinterRollover.SyncAfterClockOverride(AutumnClock);
	WinterRollover.ForceWeatherImmediate(EMurimWeatherState::Rain);
	WinterRollover.AdvanceForPassTime(AutumnClock, 2700ULL); // +1.5 h into Winter
	TestEqual(TEXT("T-CORE-11 Entered Winter"), static_cast<uint8>(AutumnClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Winter));
	TestEqual(TEXT("T-CORE-11 PuddleFill drained to 0.0 in Winter"), WinterRollover.GetSnapshot().PuddleFill, 0.0);

	// Winter snowfall saturation over ~3.5 h (6300..8000 ticks)
	WinterRollover.ForceWeatherImmediate(EMurimWeatherState::OvercastMist);
	WinterRollover.ForceWeatherTransition(EMurimWeatherState::Snow);
	WinterRollover.AdvanceForPassTime(AutumnClock, 9000ULL);
	TestTrue(TEXT("T-CORE-11 Winter SnowCover saturates to 1.0"),
	         FMath::IsNearlyEqual(WinterRollover.GetSnapshot().SnowCover, 1.0, 1e-4));

	return !HasAnyErrors();
}

// T-CORE-12: Ambient particle curves & pause freeze at 1/18-rescaled slews.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherT12Test, "MurimCore.Weather.T_CORE_12_AmbientParticleCurvesAndPauseFreeze",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherT12Test::RunTest(const FString& Parameters)
{
	const int32 PhaseTicks[4] = {10800, 21600, 34200, 39600}; // 06:00, 12:00, 19:00, 22:00
	const EMurimWeatherState States[4] = {EMurimWeatherState::Clear, EMurimWeatherState::OvercastMist,
	                                      EMurimWeatherState::Rain, EMurimWeatherState::Snow};
	for (int32 S = 0; S < 4; ++S)
	{
		for (int32 P = 0; P < 4; ++P)
		{
			for (int32 W = 0; W < 4; ++W)
			{
				FMurimClockModel CellClock = MakeClockAt(1, S, 1, PhaseTicks[P]);
				FMurimWeatherSeasonModel CellWeather(FMurimWeatherConfig{}, 20260101ULL);
				CellWeather.ForceWeatherImmediate(States[W]);
				CellWeather.SyncAfterClockOverride(CellClock);
				const EMurimWeatherState Eff = CellWeather.GetCurrentWeather();
				const bool bDry = (Eff == EMurimWeatherState::Clear || Eff == EMurimWeatherState::OvercastMist);
				const auto& Snap = CellWeather.GetSnapshot();

				const bool bExpectPetal = (S == 0) && bDry;
				const bool bExpectMote = (S != 3) && (Eff == EMurimWeatherState::Clear) && (P != 3);
				const bool bExpectFirefly = (S == 0 || S == 1) && bDry && (P == 2 || P == 3);

				if (!TestEqual(TEXT("T-CORE-12 BlossomPetalWeight gate"), Snap.BlossomPetalWeight > 0.5, bExpectPetal) ||
				    !TestEqual(TEXT("T-CORE-12 SunlitMoteWeight gate"), Snap.SunlitMoteWeight > 0.5, bExpectMote) ||
				    !TestEqual(TEXT("T-CORE-12 FireflyWeight gate"), Snap.FireflyWeight > 0.5, bExpectFirefly))
				{
					return false;
				}
			}
		}
	}

	// Pause freeze verification
	FMurimClockModel PauseClock = MakeClockAt(1, 0, 1, 39600);
	FMurimWeatherSeasonModel PauseWeather(FMurimWeatherConfig{}, 20260101ULL);
	PauseWeather.SyncAfterClockOverride(PauseClock);
	const FMurimWorldEnvironmentSnapshot PrePause = PauseWeather.GetSnapshot();
	PauseClock.SetPaused(true);
	for (int32 i = 0; i < 40; ++i)
	{
		PauseWeather.Update(PauseClock, PauseClock.Step(0.05));
	}
	TestTrue(TEXT("T-CORE-12 Ambient curves freeze when paused"), SnapshotsEqual(PrePause, PauseWeather.GetSnapshot()));
	TestTrue(TEXT("T-CORE-12 Snapshot reports bSimulationPaused"), PauseWeather.GetSnapshot().bSimulationPaused);

	return !HasAnyErrors();
}

// T-CORE-14: Normalized TimeOfDay01 pulses, 1/18-rescaled windCycleTicks=129600, sculptural solar arc, Winter Clear Dawn zero mist, and UrbanLightWeight.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherT14Test,
                                 "MurimCore.Weather.T_CORE_14_NormalizedPulsesSolarArcAndUrbanLightWeight",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherT14Test::RunTest(const FString& Parameters)
{
	auto SampleAt = [](int32 SeasonIdx, int32 DayOfSeason, int32 TickInDay) -> FMurimWorldEnvironmentSnapshot
	{
		FMurimClockModel TestClock = MakeClockAt(1, SeasonIdx, DayOfSeason, TickInDay);
		FMurimWeatherSeasonModel TestWeather(FMurimWeatherConfig{}, 20260101ULL);
		TestWeather.SyncAfterClockOverride(TestClock);
		return TestWeather.GetSnapshot();
	};

	// 1. UrbanLightWeight exact phase curve: 0.0 across 100% of Day [06:45..18:00], 18:00-19:00 Dusk ignition, 1.0 Night [19:00..05:15], 05:15-06:45 Dawn fade-out
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.0 at 06:45 (12150)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 12150).UrbanLightWeight, 0.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.0 at 07:00 (12600)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 12600).UrbanLightWeight, 0.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.0 at 12:00 (21600)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 21600).UrbanLightWeight, 0.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.0 at 17:59 (32370)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 32370).UrbanLightWeight, 0.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.0 at 18:00 (32400)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 32400).UrbanLightWeight, 0.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.50 at 18:30 (33300)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 33300).UrbanLightWeight, 0.50, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 1.0 at 19:00 (34200)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 34200).UrbanLightWeight, 1.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 1.0 at 23:00 (41400)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 41400).UrbanLightWeight, 1.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 1.0 at 05:15 (9450)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 9450).UrbanLightWeight, 1.0, 1e-4));
	TestTrue(TEXT("T-CORE-14 UrbanLightWeight == 0.50 at 06:00 (10800)"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 10800).UrbanLightWeight, 0.50, 1e-4));

	// 2. Winter Clear Dawn zero MorningMistWeight vs Spring Clear Dawn == 1.0
	TestEqual(TEXT("T-CORE-14 Winter Clear Dawn (06:00) zero MorningMistWeight"),
	          SampleAt(3, 1, 10800).MorningMistWeight, 0.0);
	TestTrue(TEXT("T-CORE-14 Spring Clear Dawn (06:00) MorningMistWeight == 1.0"),
	         FMath::IsNearlyEqual(SampleAt(0, 1, 10800).MorningMistWeight, 1.0, 1e-4));

	// 3. Sculptural solar arc <= 54.1 deg (SunDirection.Z <= 0.86) and WindCycleTicks == 129600
	FMurimWeatherSeasonModel DefaultModel;
	TestEqual(TEXT("T-CORE-14 WindCycleTicks == 129600"), DefaultModel.GetConfig().WindCycleTicks, 129600);
	for (int32 S = 0; S < 4; ++S)
	{
		const FMurimWorldEnvironmentSnapshot Noon = SampleAt(S, 4, 21600);
		TestTrue(TEXT("T-CORE-14 Noon SunDirection.Z <= 0.86 (<= 54.1 deg)"), Noon.SunDirection.Z <= 0.86);
	}

	return !HasAnyErrors();
}

// T-CORE-15: Forward-only Pass Time presets + coupled AdvanceForPassTime across season boundaries.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherPassTimeT15Test,
                                 "MurimCore.Weather.T_CORE_15_ForwardOnlyPassTimeAndCoupledAdvance",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherPassTimeT15Test::RunTest(const FString& Parameters)
{
	// 1. CustomHours (+1..+24)
	{
		FMurimClockModel Clock; // 08:00 (14400)
		TestEqual(TEXT("T-CORE-15 +6h == 10800 ticks"),
		          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 6), uint64(10800));
		TestEqual(TEXT("T-CORE-15 +24h == 43200 ticks"),
		          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 24), uint64(43200));
	}

	// 2. NextDawn/NextDay/NextDusk/NextNight strictly forward (incl. same-phase Day -> tomorrow Day, and 02:00 Night -> 20:00 Night)
	{
		FMurimClockModel DayClock = MakeClockAt(1, 0, 1, 14400); // 08:00 in Day [12600, 32400)
		const uint64 ToDusk = DayClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDusk);
		const uint64 ToNight = DayClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextNight);
		const uint64 ToDawn = DayClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDawn);
		const uint64 ToNextDay = DayClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDay);
		TestEqual(TEXT("T-CORE-15 08:00 -> NextDusk (18:00)"), ToDusk, uint64(18000));
		TestEqual(TEXT("T-CORE-15 08:00 -> NextNight (20:00)"), ToNight, uint64(21600));
		TestEqual(TEXT("T-CORE-15 08:00 -> NextDawn (tomorrow 05:00)"), ToDawn, uint64(43200 - 14400 + 9000));
		TestEqual(TEXT("T-CORE-15 08:00 -> NextDay (tomorrow 07:00)"), ToNextDay, uint64(43200 - 14400 + 12600));

		// 02:00 (3600) in Night -> NextNight advances +18h (32400 ticks) to today's 20:00 (36000)
		FMurimClockModel LateNightClock = MakeClockAt(1, 0, 2, 3600);
		TestEqual(TEXT("T-CORE-15 02:00 -> NextNight (+18h to 20:00)"),
		          LateNightClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextNight), uint64(32400));
	}

	// 3. Coupled AdvanceForPassTime: Autumn Day 6 Rain -> NextSeason triggers EC-13 guard cleanly
	{
		FMurimClockModel AutumnClock = MakeClockAt(1, 2, 6, 14400);
		FMurimWeatherSeasonModel Weather(FMurimWeatherConfig{}, 20260101ULL);
		Weather.ForceWeatherImmediate(EMurimWeatherState::Rain);
		const uint64 Delta = AutumnClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextSeason);
		Weather.AdvanceForPassTime(AutumnClock, Delta);
		TestEqual(TEXT("T-CORE-15 NextSeason lands in Winter"), static_cast<uint8>(AutumnClock.GetSeason()),
		          static_cast<uint8>(EMurimSeason::Winter));
		TestEqual(TEXT("T-CORE-15 NextSeason lands on Day 1"), AutumnClock.GetDayOfSeason(), 1);
		TestEqual(TEXT("T-CORE-15 NextSeason lands at 08:00 (14400)"), AutumnClock.GetTickInDay(), 14400);
		TestEqual(TEXT("T-CORE-15 EC-13 Rain cleared on Winter entry"), Weather.GetSnapshot().RainIntensity, 0.0);
	}

	// 4. Worst-case 273,600-tick NextSeason (Winter Day 1 00:00 -> Year 2 Spring Day 1 08:00).
	// Wall-clock < 2 ms timing check intentionally omitted per DEC-161 (retired perf gates) & RC-1 (no clock in Core).
	{
		FMurimClockModel WorstClock;
		WorstClock.AdvanceByTicks(3ULL * 6ULL * 43200ULL - 14400ULL);
		FMurimWeatherSeasonModel WorstWeather(FMurimWeatherConfig{}, 20260101ULL);
		WorstWeather.ForceWeatherImmediate(EMurimWeatherState::Snow);
		const uint64 WorstDelta = WorstClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextSeason);
		TestEqual(TEXT("T-CORE-15 Worst-case NextSeason == 273600 ticks"), WorstDelta, uint64(273600));

		WorstWeather.AdvanceForPassTime(WorstClock, WorstDelta);

		TestEqual(TEXT("T-CORE-15 Winter->Spring increments Year to 2"), WorstClock.GetYear(), 2);
		TestEqual(TEXT("T-CORE-15 Winter->Spring Season == Spring"), static_cast<uint8>(WorstClock.GetSeason()),
		          static_cast<uint8>(EMurimSeason::Spring));
		TestEqual(TEXT("T-CORE-15 Winter->Spring clears SnowIntensity"), WorstWeather.GetSnapshot().SnowIntensity, 0.0);
		TestEqual(TEXT("T-CORE-15 Winter->Spring lands on Day 1"), WorstClock.GetDayOfSeason(), 1);
		TestEqual(TEXT("T-CORE-15 Winter->Spring lands at 08:00 (14400)"), WorstClock.GetTickInDay(), 14400);
	}

	return !HasAnyErrors();
}

// T-CORE-05/11/14/15: All 18 public methods, TitleScreen, blend/accessors, underflow/remainder guards, urban light, cross-season guard outcomes.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherContractsT05Test,
                                 "MurimCore.Weather.T_CORE_05_ContractsTitleOverridesAndGuards",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherContractsT05Test::RunTest(const FString& Parameters)
{
	// 1. Ctor & Configure (invalid fallback, custom valid, InitTOD clamps <0 and >=1)
	FMurimWeatherConfig BadCfg;
	BadCfg.SchemaVersion = 99;
	BadCfg.InitialClearTicks = 50;
	FMurimWeatherSeasonModel BadCtor(BadCfg, 12345ULL, -0.5);
	TestEqual(TEXT("T-CORE-05 Invalid ctor falls back InitialClearTicks == 7200"), BadCtor.GetConfig().InitialClearTicks,
	          7200);
	TestEqual(TEXT("T-CORE-05 Negative InitTOD clamped to 0.0"), BadCtor.GetSnapshot().TimeOfDay01, 0.0);
	TestEqual(TEXT("T-CORE-05 Initial HoldTicksRemaining == 7200"), BadCtor.GetHoldTicksRemaining(), 7200);

	FMurimWeatherConfig CustomCfg;
	CustomCfg.InitialClearTicks = 3600;
	BadCtor.Configure(CustomCfg, 7777ULL, 1.5);
	TestEqual(TEXT("T-CORE-05 Valid Configure updates InitialClearTicks"), BadCtor.GetConfig().InitialClearTicks, 3600);
	TestEqual(TEXT("T-CORE-05 Configure updates HoldTicksRemaining"), BadCtor.GetHoldTicksRemaining(), 3600);
	TestTrue(TEXT("T-CORE-05 Overflow InitTOD clamped <= 0.999999999"),
	         BadCtor.GetSnapshot().TimeOfDay01 <= 0.999999999 && BadCtor.GetSnapshot().TimeOfDay01 >= 0.999999);

	// Invalid Configure with bad SchemaVersion + NaN TOD falls back to defaults & finite TOD
	BadCtor.Configure(BadCfg, 0ULL, std::numeric_limits<double>::quiet_NaN());
	TestEqual(TEXT("T-CORE-05 Invalid Configure restores InitialClearTicks == 7200"),
	          BadCtor.GetConfig().InitialClearTicks, 7200);
	TestTrue(TEXT("T-CORE-05 Invalid Configure NaN TOD clamped finite"),
	         FMath::IsFinite(BadCtor.GetSnapshot().TimeOfDay01) && BadCtor.GetSnapshot().TimeOfDay01 >= 0.0);

	// Boundary Configure with negative TOD clamps to 0.0 while preserving custom valid MinHoldTicks
	FMurimWeatherConfig NegTodCfg;
	NegTodCfg.MinHoldTicks = 1800;
	BadCtor.Configure(NegTodCfg, 42ULL, -0.25);
	TestEqual(TEXT("T-CORE-05 Negative-TOD Configure preserves MinHoldTicks == 1800"), BadCtor.GetConfig().MinHoldTicks,
	          1800);
	TestEqual(TEXT("T-CORE-05 Negative-TOD Configure clamps TimeOfDay01 to 0.0"), BadCtor.GetSnapshot().TimeOfDay01,
	          0.0);

	// ResetToSessionStart edge cases: negative TOD clamps to 0.0, overflow/NaN TOD clamps safely & clears dirty weather
	BadCtor.ForceWeatherImmediate(EMurimWeatherState::Rain);
	BadCtor.ResetToSessionStart(0ULL, -1.0);
	TestEqual(TEXT("T-CORE-05 ResetToSessionStart(0, -1.0) clears weather to Clear"),
	          static_cast<uint8>(BadCtor.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestEqual(TEXT("T-CORE-05 ResetToSessionStart(0, -1.0) clamps TimeOfDay01 to 0.0"),
	          BadCtor.GetSnapshot().TimeOfDay01, 0.0);
	BadCtor.ForceWeatherImmediate(EMurimWeatherState::Snow);
	BadCtor.ResetToSessionStart(99999ULL, 2.5);
	TestEqual(TEXT("T-CORE-05 ResetToSessionStart(99999, 2.5) clears Snow to Clear"),
	          static_cast<uint8>(BadCtor.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestTrue(TEXT("T-CORE-05 ResetToSessionStart(99999, 2.5) clamps TimeOfDay01 <= 0.999999999"),
	         BadCtor.GetSnapshot().TimeOfDay01 <= 0.999999999 && BadCtor.GetSnapshot().TimeOfDay01 >= 0.999999);

	// 2. ConfigureForTitleScreen: sets paused=true, resets dirty state, snaps ambient curves to clock TOD
	FMurimClockModel TitleClock;
	TitleClock.ConfigureForTitleScreen();
	FMurimWeatherSeasonModel TitleModel;
	TitleModel.ForceWeatherImmediate(EMurimWeatherState::Rain);
	TitleModel.ConfigureForTitleScreen(TitleClock);
	TestTrue(TEXT("T-CORE-05 TitleScreen sets bSimulationPaused"), TitleModel.GetSnapshot().bSimulationPaused);
	TestEqual(TEXT("T-CORE-05 TitleScreen resets CurrentWeather to Clear"),
	          static_cast<uint8>(TitleModel.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestFalse(TEXT("T-CORE-05 TitleScreen clears IsBlending"), TitleModel.IsBlending());
	TestTrue(TEXT("T-CORE-05 TitleScreen matches clock TimeOfDay01"),
	         FMath::IsNearlyEqual(TitleModel.GetSnapshot().TimeOfDay01, TitleClock.GetNormalizedTimeOfDay(), 1e-9));
	TestEqual(TEXT("T-CORE-05 TitleScreen daytime UrbanLightWeight == 0.0"),
	          TitleModel.GetSnapshot().UrbanLightWeight, 0.0);

	FMurimClockModel NightTitleClock = MakeClockAt(1, 0, 1, 39600); // 22:00 Spring
	TitleModel.ConfigureForTitleScreen(NightTitleClock);
	TestEqual(TEXT("T-CORE-05 Night TitleScreen snaps UrbanLightWeight == 1.0"),
	          TitleModel.GetSnapshot().UrbanLightWeight, 1.0);
	TestTrue(TEXT("T-CORE-05 Night TitleScreen snaps FireflyWeight > 0.9"),
	         TitleModel.GetSnapshot().FireflyWeight > 0.9);

	FMurimClockModel MidnightTitleClock = MakeClockAt(1, 3, 1, 0); // 00:00 Winter, tick 0
	TitleModel.ForceWeatherImmediate(EMurimWeatherState::Snow);
	TitleModel.ConfigureForTitleScreen(MidnightTitleClock);
	TestEqual(TEXT("T-CORE-05 Winter midnight TitleScreen resets Snow to Clear"),
	          static_cast<uint8>(TitleModel.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestTrue(TEXT("T-CORE-05 Winter midnight TitleScreen sets bSimulationPaused"),
	         TitleModel.GetSnapshot().bSimulationPaused);
	TestEqual(TEXT("T-CORE-05 Winter midnight TitleScreen snaps TimeOfDay01 == 0.0"),
	          TitleModel.GetSnapshot().TimeOfDay01, 0.0, 0.0);

	// 3. GetDisplayWeather, IsBlending, GetBlendTickCounter, GetHoldTicksRemaining, ForceWeatherTransition (mid-blend & same-state)
	FMurimClockModel BlendClock;
	FMurimWeatherSeasonModel BlendModel;
	TestFalse(TEXT("T-CORE-05 Initial IsBlending false"), BlendModel.IsBlending());
	TestEqual(TEXT("T-CORE-05 Initial BlendTickCounter == 0"), BlendModel.GetBlendTickCounter(), 0);
	TestEqual(TEXT("T-CORE-05 Initial DisplayWeather == Clear"),
	          static_cast<uint8>(BlendModel.GetDisplayWeather()), static_cast<uint8>(EMurimWeatherState::Clear));

	BlendModel.ForceWeatherTransition(EMurimWeatherState::Rain);
	TestTrue(TEXT("T-CORE-05 ForceWeatherTransition sets IsBlending true"), BlendModel.IsBlending());
	TestEqual(TEXT("T-CORE-05 CurrentWeather stays Clear during blend"),
	          static_cast<uint8>(BlendModel.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestEqual(TEXT("T-CORE-05 TargetWeather becomes Rain"), static_cast<uint8>(BlendModel.GetTargetWeather()),
	          static_cast<uint8>(EMurimWeatherState::Rain));
	TestEqual(TEXT("T-CORE-05 DisplayWeather becomes Rain while blending"),
	          static_cast<uint8>(BlendModel.GetDisplayWeather()), static_cast<uint8>(EMurimWeatherState::Rain));
	TestEqual(TEXT("T-CORE-05 BlendTickCounter starts at 0"), BlendModel.GetBlendTickCounter(), 0);

	// Advance 900 ticks (halfway): RainIntensity == 0.50, BlendTickCounter == 900
	BlendModel.AdvanceForPassTime(BlendClock, 900ULL);
	TestEqual(TEXT("T-CORE-05 BlendTickCounter == 900 mid-blend"), BlendModel.GetBlendTickCounter(), 900);
	TestTrue(TEXT("T-CORE-05 Mid-blend RainIntensity == 0.5"),
	         FMath::IsNearlyEqual(BlendModel.GetSnapshot().RainIntensity, 0.5, 1e-6));

	// Mid-blend re-target to OvercastMist preserves StartWeights = LiveWeights (Rain stays ~0.5, no snap to 0!)
	BlendModel.ForceWeatherTransition(EMurimWeatherState::OvercastMist);
	TestEqual(TEXT("T-CORE-05 Re-target resets BlendTickCounter to 0"), BlendModel.GetBlendTickCounter(), 0);
	TestEqual(TEXT("T-CORE-05 Re-target DisplayWeather == OvercastMist"),
	          static_cast<uint8>(BlendModel.GetDisplayWeather()),
	          static_cast<uint8>(EMurimWeatherState::OvercastMist));
	BlendClock.AdvanceByTicks(1ULL);
	BlendModel.Update(BlendClock, 1ULL);
	TestTrue(TEXT("T-CORE-05 Mid-blend re-target preserves Rain weight without snap"),
	         BlendModel.GetSnapshot().RainIntensity > 0.49 && BlendModel.GetSnapshot().RainIntensity < 0.50);
	TestEqual(TEXT("T-CORE-05 BlendTickCounter == 1 after 1 tick"), BlendModel.GetBlendTickCounter(), 1);

	// Finish blend (1799 remaining ticks): IsBlending false, BlendTickCounter == 0, HoldTicks in [MinHold, MaxHold]
	BlendModel.AdvanceForPassTime(BlendClock, 1799ULL);
	TestFalse(TEXT("T-CORE-05 Blend finished -> IsBlending false"), BlendModel.IsBlending());
	TestEqual(TEXT("T-CORE-05 Blend finished -> BlendTickCounter == 0"), BlendModel.GetBlendTickCounter(), 0);
	TestEqual(TEXT("T-CORE-05 CurrentWeather == OvercastMist after blend"),
	          static_cast<uint8>(BlendModel.GetCurrentWeather()),
	          static_cast<uint8>(EMurimWeatherState::OvercastMist));
	TestEqual(TEXT("T-CORE-05 DisplayWeather == CurrentWeather when not blending"),
	          static_cast<uint8>(BlendModel.GetDisplayWeather()),
	          static_cast<uint8>(EMurimWeatherState::OvercastMist));
	TestTrue(TEXT("T-CORE-05 HoldTicksRemaining in [MinHold, MaxHold]"),
	         BlendModel.GetHoldTicksRemaining() >= BlendModel.GetConfig().MinHoldTicks &&
	             BlendModel.GetHoldTicksRemaining() <= BlendModel.GetConfig().MaxHoldTicks);

	// Transition to same state (OvercastMist -> OvercastMist) completes cleanly
	BlendModel.ForceWeatherTransition(EMurimWeatherState::OvercastMist);
	TestTrue(TEXT("T-CORE-05 Same-state ForceWeatherTransition enters blend"), BlendModel.IsBlending());
	BlendModel.AdvanceForPassTime(BlendClock, 1800ULL);
	TestFalse(TEXT("T-CORE-05 Same-state blend finishes cleanly"), BlendModel.IsBlending());

	// Year 1 Spring Day 1 frost invariant (FrostLevel == 0.0 in Year 1; only melts in Year >= 2 Spring)
	{
		FMurimClockModel Y1Clock;
		FMurimWeatherSeasonModel Y1Model(FMurimWeatherConfig{}, 20260101ULL);
		Y1Clock.AdvanceByTicks(100ULL);
		Y1Model.Update(Y1Clock, 100ULL);
		TestEqual(TEXT("T-CORE-06 Year 1 Spring has zero FrostLevel"), Y1Model.GetSnapshot().FrostLevel, 0.0);
	}

	// Exact PuddleMinWetness (0.25) inclusive boundary: Rain from Wetness=0 reaches bit-exact 0.25 at tick 64
	// using a binary-exact power-of-two step (1/256 = 0.00390625) so Wetness == 0.25 with zero float rounding error.
	{
		FMurimClockModel PuddleClock;
		FMurimWeatherConfig PuddleCfg;
		PuddleCfg.WetnessGainRainPerTick = 0.00390625; // exact 2^-8; 64 ticks == exact 0.25 in IEEE-754 double
		PuddleCfg.PuddleMinWetness = 0.25;
		PuddleCfg.WeatherBlendTicks = 1; // RainIntensity == 1.0 on tick 1 while Wetness starts from 0.0
		PuddleCfg.InitialClearTicks = 100000;
		PuddleCfg.MinHoldTicks = 100000;
		PuddleCfg.MaxHoldTicks = 100000;
		FMurimWeatherSeasonModel PuddleModel(PuddleCfg, 20260101ULL);
		PuddleModel.ForceWeatherTransition(EMurimWeatherState::Rain);
		for (int32 T = 1; T <= 63; ++T)
		{
			PuddleClock.AdvanceByTicks(1ULL);
			PuddleModel.Update(PuddleClock, 1ULL);
		}
		TestEqual(TEXT("T-CORE-11 At tick 63 (Wetness < 0.25), PuddleFill is still 0"),
		          PuddleModel.GetSnapshot().PuddleFill, 0.0);
		PuddleClock.AdvanceByTicks(1ULL);
		PuddleModel.Update(PuddleClock, 1ULL);
		TestEqual(TEXT("T-CORE-11 At tick 64, Wetness equals exact 0.25"), PuddleModel.GetSnapshot().Wetness, 0.25,
		          0.0);
		TestTrue(TEXT("T-CORE-11 At exact Wetness == PuddleMinWetness (0.25), PuddleFill begins rising"),
		         PuddleModel.GetSnapshot().PuddleFill > 0.0);
	}

	// 4. AdvanceForPassTime(0), non-multiple remainder (250 & 37), Update underflow guard & paused with Ticks > 0
	FMurimClockModel PtClock;
	FMurimWeatherSeasonModel PtModel;
	const uint64 TicksBeforeZero = PtClock.GetTotalTicks();
	PtModel.AdvanceForPassTime(PtClock, 0ULL);
	TestEqual(TEXT("T-CORE-15 AdvanceForPassTime(0) does not advance clock"), PtClock.GetTotalTicks(), TicksBeforeZero);

	PtModel.AdvanceForPassTime(PtClock, 250ULL); // 2 x 100 + 50 remainder
	TestEqual(TEXT("T-CORE-15 AdvanceForPassTime(250) advances exact 250 ticks"), PtClock.GetTotalTicks(), uint64(250));
	TestEqual(TEXT("T-CORE-15 HoldTicksRemaining decremented by exact 250"), PtModel.GetHoldTicksRemaining(), 7200 - 250);

	PtModel.AdvanceForPassTime(PtClock, 37ULL); // < Quantum (100)
	TestEqual(TEXT("T-CORE-15 AdvanceForPassTime(37) advances exact 37 ticks"), PtClock.GetTotalTicks(), uint64(287));
	TestEqual(TEXT("T-CORE-15 HoldTicksRemaining decremented by exact 37"), PtModel.GetHoldTicksRemaining(), 7200 - 287);

	// Update underflow guard: Clock.TotalTicks (0) < TicksAdvanced (10) -> BaseTick clamps to 0 safely
	FMurimClockModel FreshClock;
	FMurimWeatherSeasonModel UnderflowModel;
	UnderflowModel.Update(FreshClock, 10ULL);
	TestEqual(TEXT("T-CORE-05 Update underflow guard advances 10 ticks safely"),
	          UnderflowModel.GetHoldTicksRemaining(), 7190);

	// Update paused with TicksAdvanced > 0 is a strict no-op
	FreshClock.SetPaused(true);
	const int32 HoldBeforePausedUpdate = UnderflowModel.GetHoldTicksRemaining();
	UnderflowModel.Update(FreshClock, 25ULL);
	TestEqual(TEXT("T-CORE-05 Paused Update(25) does not decrement hold ticks"),
	          UnderflowModel.GetHoldTicksRemaining(), HoldBeforePausedUpdate);
	TestTrue(TEXT("T-CORE-05 Paused Update sets bSimulationPaused"), UnderflowModel.GetSnapshot().bSimulationPaused);

	// 5. ForceWeatherImmediate Rain in Winter vs non-Winter & SyncAfterClockOverride blending targets & Winter snow floor
	FMurimClockModel SummerClock = MakeClockAt(1, 1, 1, 21600);
	FMurimClockModel WinterDay3Clock = MakeClockAt(1, 3, 3, 21600); // SeasonElapsedDays = 2.5 -> AmbientFloor = 0.25
	FMurimWeatherSeasonModel ImmModel;
	ImmModel.SyncAfterClockOverride(SummerClock);
	ImmModel.ForceWeatherImmediate(EMurimWeatherState::Rain);
	TestEqual(TEXT("T-CORE-11 Non-Winter immediate Rain sets PuddleFill == 1.0"), ImmModel.GetSnapshot().PuddleFill, 1.0);
	TestEqual(TEXT("T-CORE-11 Non-Winter immediate Rain sets Wetness == 1.0"), ImmModel.GetSnapshot().Wetness, 1.0);

	ImmModel.SyncAfterClockOverride(WinterDay3Clock);
	ImmModel.ForceWeatherImmediate(EMurimWeatherState::Rain);
	TestEqual(TEXT("T-CORE-11 Winter immediate Rain keeps PuddleFill == 0.0"), ImmModel.GetSnapshot().PuddleFill, 0.0);

	// SyncAfterClockOverride: blending target Snow overridden on Summer clock
	FMurimWeatherSeasonModel SyncModel;
	SyncModel.ForceWeatherTransition(EMurimWeatherState::Snow);
	TestTrue(TEXT("T-CORE-05 Blending to Snow before Summer override"), SyncModel.IsBlending());
	SyncModel.SyncAfterClockOverride(SummerClock);
	TestFalse(TEXT("T-CORE-05 Summer SyncAfterClockOverride cancels Snow blend"), SyncModel.IsBlending());
	TestEqual(TEXT("T-CORE-05 Summer SyncAfterClockOverride forces Clear"),
	          static_cast<uint8>(SyncModel.GetCurrentWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	TestEqual(TEXT("T-CORE-05 Summer SyncAfterClockOverride zeroes SnowCover"), SyncModel.GetSnapshot().SnowCover, 0.0);

	// SyncAfterClockOverride: blending target Rain overridden on Winter clock + SnowCover floor lift (0 -> 0.25)
	SyncModel.ForceWeatherTransition(EMurimWeatherState::Rain);
	SyncModel.SyncAfterClockOverride(WinterDay3Clock);
	TestFalse(TEXT("T-CORE-05 Winter SyncAfterClockOverride cancels Rain blend"), SyncModel.IsBlending());
	TestEqual(TEXT("T-CORE-05 Winter SyncAfterClockOverride forces OvercastMist"),
	          static_cast<uint8>(SyncModel.GetCurrentWeather()),
	          static_cast<uint8>(EMurimWeatherState::OvercastMist));
	TestEqual(TEXT("T-CORE-05 Winter SyncAfterClockOverride lifts SnowCover to 0.25 floor"),
	          SyncModel.GetSnapshot().SnowCover, 0.25);

	// SyncAfterClockOverride preserves SnowCover already above floor (1.0 stays 1.0)
	SyncModel.ForceWeatherImmediate(EMurimWeatherState::Snow);
	SyncModel.SyncAfterClockOverride(WinterDay3Clock);
	TestEqual(TEXT("T-CORE-05 Winter SyncAfterClockOverride preserves SnowCover 1.0 > floor"),
	          SyncModel.GetSnapshot().SnowCover, 1.0);

	// 6. Direct ComputeUrbanLightWeight boundary calls (<0, 0, 0.21875, 0.28125, 0.75, 19/24, 1.0, >1) & monotonicity
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(-0.25) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(-0.25), 1.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(0.0) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.0), 1.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(0.21875) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.21875), 1.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(0.28125) == 0.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.28125), 0.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(0.75) == 0.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.75), 0.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(19/24) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(19.0 / 24.0), 1.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(1.0) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(1.0), 1.0);
	TestEqual(TEXT("T-CORE-14 ComputeUrbanLightWeight(1.5) == 1.0"),
	          FMurimWeatherSeasonModel::ComputeUrbanLightWeight(1.5), 1.0);
	TestTrue(TEXT("T-CORE-14 Dawn fade strictly decreasing"),
	         FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.23) >
	                 FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.25) &&
	             FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.25) >
	                 FMurimWeatherSeasonModel::ComputeUrbanLightWeight(0.27));
	TestTrue(TEXT("T-CORE-14 Dusk ignite strictly increasing"),
	         FMurimWeatherSeasonModel::ComputeUrbanLightWeight(18.2 / 24.0) <
	                 FMurimWeatherSeasonModel::ComputeUrbanLightWeight(18.5 / 24.0) &&
	             FMurimWeatherSeasonModel::ComputeUrbanLightWeight(18.5 / 24.0) <
	                 FMurimWeatherSeasonModel::ComputeUrbanLightWeight(18.8 / 24.0));

	// 7. All 3 warm cross-season guard outcomes (OvercastMist, Clear, Rain) and both winter outcomes (OvercastMist, Snow)
	bool bSawWinterMist = false;
	bool bSawWinterSnow = false;
	bool bSawWarmMist = false;
	bool bSawWarmClear = false;
	bool bSawWarmRain = false;
	FMurimClockModel GuardWinterClock = MakeClockAt(1, 3, 1, 14400);
	FMurimClockModel GuardSpringClock = MakeClockAt(1, 0, 1, 14400);

	for (uint64 Seed = 1ULL; Seed <= 64ULL; ++Seed)
	{
		FMurimWeatherSeasonModel WGuard(FMurimWeatherConfig{}, Seed);
		WGuard.ForceWeatherImmediate(EMurimWeatherState::Rain);
		WGuard.Update(GuardWinterClock, 1ULL);
		const EMurimWeatherState WTarget = WGuard.GetTargetWeather();
		TestNotEqual(TEXT("T-CORE-05 Winter guard never picks Rain"), static_cast<uint8>(WTarget),
		             static_cast<uint8>(EMurimWeatherState::Rain));
		bSawWinterMist |= (WTarget == EMurimWeatherState::OvercastMist);
		bSawWinterSnow |= (WTarget == EMurimWeatherState::Snow);

		FMurimWeatherSeasonModel SGuard(FMurimWeatherConfig{}, Seed);
		SGuard.ForceWeatherImmediate(EMurimWeatherState::Snow);
		SGuard.Update(GuardSpringClock, 1ULL);
		const EMurimWeatherState STarget = SGuard.GetTargetWeather();
		TestNotEqual(TEXT("T-CORE-05 Warm guard never picks Snow"), static_cast<uint8>(STarget),
		             static_cast<uint8>(EMurimWeatherState::Snow));
		bSawWarmMist |= (STarget == EMurimWeatherState::OvercastMist);
		bSawWarmClear |= (STarget == EMurimWeatherState::Clear);
		bSawWarmRain |= (STarget == EMurimWeatherState::Rain);
	}
	TestTrue(TEXT("T-CORE-05 Winter guard hits both OvercastMist and Snow outcomes"), bSawWinterMist && bSawWinterSnow);
	TestTrue(TEXT("T-CORE-05 Warm guard hits all 3 outcomes (OvercastMist, Clear, Rain)"),
	         bSawWarmMist && bSawWarmClear && bSawWarmRain);

	return !HasAnyErrors();
}

// T-CORE-06/11/14: Year 2 Spring recovery curves, Autumn decline/yellowing/leaf-fall, Frac>0.65 tint blend, OvercastMist decay, non-Winter snow melt, sunbeam golden-hour vs day-shaft.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWeatherCurvesT06Test,
                                 "MurimCore.Weather.T_CORE_06_Year2CurvesMistDecayAndSnowMelt",
                                 GMurimWeatherTestFlags)

bool FMurimWeatherCurvesT06Test::RunTest(const FString& Parameters)
{
	auto EvalAt = [](int32 Year, int32 SeasonIdx, int32 DayOfSeason, int32 TickInDay) -> FMurimWorldEnvironmentSnapshot
	{
		FMurimClockModel C = MakeClockAt(Year, SeasonIdx, DayOfSeason, TickInDay);
		FMurimWeatherSeasonModel M(FMurimWeatherConfig{}, 20260101ULL);
		M.SyncAfterClockOverride(C);
		return M.GetSnapshot();
	};

	// 1. Year 2 Spring recovery curves: DeciduousBareness, SpringBlossomWeight, FrostLevel, WarmFloraActivity
	const FMurimWorldEnvironmentSnapshot Y2Day1Start = EvalAt(2, 0, 1, 0);      // SeasonDays = 0.0
	const FMurimWorldEnvironmentSnapshot Y2Day1Noon = EvalAt(2, 0, 1, 21600);   // SeasonDays = 0.5
	const FMurimWorldEnvironmentSnapshot Y2Day2Start = EvalAt(2, 0, 2, 0);      // SeasonDays = 1.0
	const FMurimWorldEnvironmentSnapshot Y2Day2Noon = EvalAt(2, 0, 2, 21600);   // SeasonDays = 1.5

	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 1.0 Bareness == 1.0"), Y2Day1Start.DeciduousBareness, 1.0);
	TestTrue(TEXT("T-CORE-06 Y2 Spring Day 1.5 Bareness == 0.5"),
	         FMath::IsNearlyEqual(Y2Day1Noon.DeciduousBareness, 0.5, 1e-4));
	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 2.0 Bareness == 0.0"), Y2Day2Start.DeciduousBareness, 0.0);

	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 1.0 Blossom == 0.0"), Y2Day1Start.SpringBlossomWeight, 0.0);
	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 1.5 Blossom == 0.0 (at ramp start)"), Y2Day1Noon.SpringBlossomWeight, 0.0);
	TestTrue(TEXT("T-CORE-06 Y2 Spring Day 2.0 Blossom == 0.5 (mid ramp)"),
	         FMath::IsNearlyEqual(Y2Day2Start.SpringBlossomWeight, 0.5, 1e-4));
	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 2.5 Blossom == 1.0 (full)"), Y2Day2Noon.SpringBlossomWeight, 1.0);

	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 1.0 Frost == 1.0"), Y2Day1Start.FrostLevel, 1.0);
	TestTrue(TEXT("T-CORE-06 Y2 Spring Day 1.5 Frost == 0.5"), FMath::IsNearlyEqual(Y2Day1Noon.FrostLevel, 0.5, 1e-4));
	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 2.0 Frost == 0.0"), Y2Day2Start.FrostLevel, 0.0);

	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 1.0 WarmFloraActivity == 0.0"), Y2Day1Start.WarmFloraActivity, 0.0);
	TestTrue(TEXT("T-CORE-06 Y2 Spring Day 1.5 WarmFloraActivity == 2/3"),
	         FMath::IsNearlyEqual(Y2Day1Noon.WarmFloraActivity, 2.0 / 3.0, 1e-4));
	TestEqual(TEXT("T-CORE-06 Y2 Spring Day 2.0 WarmFloraActivity == 1.0"), Y2Day2Start.WarmFloraActivity, 1.0);

	// Spring late-season Blossom fade (Days 4.5..5.5) & Frac > 0.65 foliage tint blend (Day 6.0 -> Frac = 5/6)
	const FMurimWorldEnvironmentSnapshot SpringDay6Start = EvalAt(1, 0, 6, 0);     // SeasonDays = 5.0
	const FMurimWorldEnvironmentSnapshot SpringDay6Late = EvalAt(1, 0, 6, 32400);  // SeasonDays = 5.75
	TestTrue(TEXT("T-CORE-06 Spring Day 6.0 Blossom fades to 0.5"),
	         FMath::IsNearlyEqual(SpringDay6Start.SpringBlossomWeight, 0.5, 1e-4));
	TestEqual(TEXT("T-CORE-06 Spring Day 6.75 Blossom fades to 0.0"), SpringDay6Late.SpringBlossomWeight, 0.0);
	TestTrue(TEXT("T-CORE-06 Frac > 0.65 blends Spring->Summer tint smoothly"),
	         SpringDay6Start.SeasonalFoliageTint.R < 0.94f && SpringDay6Start.SeasonalFoliageTint.R > 0.83f);

	// 2. Autumn WarmFloraYellowing, WarmFloraActivity decline, DeciduousBareness onset & Winter partial bareness/frost
	const FMurimWorldEnvironmentSnapshot AutumnEarly = EvalAt(1, 2, 1, 10800);   // SeasonDays = 0.25
	const FMurimWorldEnvironmentSnapshot AutumnMid = EvalAt(1, 2, 2, 21600);     // SeasonDays = 1.50
	const FMurimWorldEnvironmentSnapshot AutumnDay6 = EvalAt(1, 2, 6, 0);        // SeasonDays = 5.00
	const FMurimWorldEnvironmentSnapshot AutumnEnd = EvalAt(1, 2, 6, 38880);     // SeasonDays = 5.90
	const FMurimWorldEnvironmentSnapshot WinterEarly = EvalAt(1, 3, 1, 21600);   // SeasonDays = 0.50

	TestEqual(TEXT("T-CORE-06 Autumn Day 1.25 Yellowing == 0.0"), AutumnEarly.WarmFloraYellowing, 0.0);
	TestTrue(TEXT("T-CORE-06 Autumn Day 2.5 Yellowing == 1/3.3"),
	         FMath::IsNearlyEqual(AutumnMid.WarmFloraYellowing, 1.0 / 3.3, 1e-4));
	TestEqual(TEXT("T-CORE-06 Autumn Day 6.0 Yellowing == 1.0"), AutumnDay6.WarmFloraYellowing, 1.0);
	TestEqual(TEXT("T-CORE-06 Autumn Day 2.5 WarmFloraActivity == 1.0"), AutumnMid.WarmFloraActivity, 1.0);
	TestTrue(TEXT("T-CORE-06 Autumn Day 6.0 WarmFloraActivity declining"),
	         FMath::IsNearlyEqual(AutumnDay6.WarmFloraActivity, 1.0 - 1.5 / 2.3, 1e-4));
	TestEqual(TEXT("T-CORE-06 Autumn Day 6.9 WarmFloraActivity == 0.0"), AutumnEnd.WarmFloraActivity, 0.0);
	TestTrue(TEXT("T-CORE-06 Autumn Day 6.0 Bareness == 1/3.5"),
	         FMath::IsNearlyEqual(AutumnDay6.DeciduousBareness, 1.0 / 3.5, 1e-4));
	TestTrue(TEXT("T-CORE-06 Winter Day 1.5 Bareness == 2.5/3.5"),
	         FMath::IsNearlyEqual(WinterEarly.DeciduousBareness, 2.5 / 3.5, 1e-4));
	TestTrue(TEXT("T-CORE-06 Winter Day 1.5 Frost == 1/3"),
	         FMath::IsNearlyEqual(WinterEarly.FrostLevel, 1.0 / 3.0, 1e-4));

	// 3. AutumnLeafFallActive: dry Clear/OvercastMist == 1.0; Rain or wet Clear == 0.0; non-Autumn == 0.0
	TestEqual(TEXT("T-CORE-06 Spring Clear AutumnLeafFallActive == 0.0"), Y2Day2Start.AutumnLeafFallActive, 0.0);
	TestEqual(TEXT("T-CORE-06 Autumn dry Clear AutumnLeafFallActive == 1.0"), AutumnMid.AutumnLeafFallActive, 1.0);
	{
		FMurimClockModel AutClock = MakeClockAt(1, 2, 2, 21600);
		FMurimWeatherSeasonModel AutWeather(FMurimWeatherConfig{}, 20260101ULL);
		AutWeather.ForceWeatherImmediate(EMurimWeatherState::OvercastMist);
		AutWeather.SyncAfterClockOverride(AutClock);
		TestEqual(TEXT("T-CORE-06 Autumn dry OvercastMist AutumnLeafFallActive == 1.0"),
		          AutWeather.GetSnapshot().AutumnLeafFallActive, 1.0);

		AutWeather.ForceWeatherImmediate(EMurimWeatherState::Rain);
		AutWeather.SyncAfterClockOverride(AutClock);
		TestEqual(TEXT("T-CORE-06 Autumn Rain AutumnLeafFallActive == 0.0"),
		          AutWeather.GetSnapshot().AutumnLeafFallActive, 0.0);

		// Transition Rain -> Clear: right after 1800 ticks RainIntensity == 0 but Wetness (~0.65) >= 0.35 -> still 0.0
		AutWeather.ForceWeatherTransition(EMurimWeatherState::Clear);
		AutWeather.AdvanceForPassTime(AutClock, 1800ULL);
		TestEqual(TEXT("T-CORE-06 Autumn Clear wet (>=0.35) keeps AutumnLeafFallActive == 0.0"),
		          AutWeather.GetSnapshot().AutumnLeafFallActive, 0.0);
		// Dry further so Wetness < 0.35 -> AutumnLeafFallActive activates to 1.0
		AutWeather.AdvanceForPassTime(AutClock, 2000ULL);
		TestEqual(TEXT("T-CORE-06 Autumn Clear dried (<0.35) activates AutumnLeafFallActive == 1.0"),
		          AutWeather.GetSnapshot().AutumnLeafFallActive, 1.0);
	}

	// 4. OvercastMist slow wetness & puddle loss vs Clear faster loss
	{
		FMurimClockModel MistClock = MakeClockAt(1, 1, 1, 21600);
		FMurimWeatherSeasonModel MistModel(FMurimWeatherConfig{}, 20260101ULL);
		MistModel.SyncAfterClockOverride(MistClock);
		MistModel.ForceWeatherImmediate(EMurimWeatherState::Rain);
		MistModel.ForceWeatherTransition(EMurimWeatherState::OvercastMist);
		MistModel.AdvanceForPassTime(MistClock, 1800ULL); // blend done, RainIntensity == 0, still wet with puddles
		const double WetBefore = MistModel.GetSnapshot().Wetness;
		const double PuddleBefore = MistModel.GetSnapshot().PuddleFill;
		TestTrue(TEXT("T-CORE-11 Still wet & puddled entering OvercastMist"), WetBefore > 0.7 && PuddleBefore > 0.8);

		MistModel.AdvanceForPassTime(MistClock, 1000ULL);
		const double ExpMistWet = WetBefore - 1000.0 * MistModel.GetConfig().WetnessLossMistPerTick;
		const double ExpMistPuddle = PuddleBefore - 1000.0 * MistModel.GetConfig().PuddleLossMistPerTick;
		TestTrue(TEXT("T-CORE-11 OvercastMist slow wetness decay exact"),
		         FMath::IsNearlyEqual(MistModel.GetSnapshot().Wetness, ExpMistWet, 1e-6));
		TestTrue(TEXT("T-CORE-11 OvercastMist slow puddle decay exact"),
		         FMath::IsNearlyEqual(MistModel.GetSnapshot().PuddleFill, ExpMistPuddle, 1e-6));
	}

	// 5. Non-Winter snow melt (Winter Day 6 Snow -> Year 2 Spring Day 1 melts smoothly at SnowMeltPerTick)
	{
		FMurimClockModel MeltClock = MakeClockAt(1, 3, 6, 43100);
		FMurimWeatherSeasonModel MeltModel(FMurimWeatherConfig{}, 20260101ULL);
		MeltModel.SyncAfterClockOverride(MeltClock);
		MeltModel.ForceWeatherImmediate(EMurimWeatherState::Snow);
		MeltModel.AdvanceForPassTime(MeltClock, 900ULL); // First 100-tick quantum lands in Spring -> 900 ticks melted
		TestEqual(TEXT("T-CORE-11 Entered Spring for snow melt"), static_cast<uint8>(MeltClock.GetSeason()),
		          static_cast<uint8>(EMurimSeason::Spring));
		TestTrue(TEXT("T-CORE-11 Non-Winter SnowCover partially melted (0.90)"),
		         FMath::IsNearlyEqual(MeltModel.GetSnapshot().SnowCover, 0.90, 1e-4));
		MeltModel.AdvanceForPassTime(MeltClock, 9000ULL);
		TestEqual(TEXT("T-CORE-11 Non-Winter SnowCover fully melted to 0.0"), MeltModel.GetSnapshot().SnowCover, 0.0);
	}

	// 6. SunbeamIntensity: golden-hour peak (0.85) at 06:00 vs day-shaft (0.55) at 12:00
	const FMurimWorldEnvironmentSnapshot Golden = EvalAt(1, 0, 1, 10800); // 06:00 (600/2400)
	const FMurimWorldEnvironmentSnapshot Midday = EvalAt(1, 0, 1, 21600); // 12:00 (1200/2400)
	TestTrue(TEXT("T-CORE-14 Golden-hour SunbeamIntensity == 0.85"),
	         FMath::IsNearlyEqual(Golden.SunbeamIntensity, 0.85, 1e-4));
	TestTrue(TEXT("T-CORE-14 Day-shaft SunbeamIntensity == 0.55"),
	         FMath::IsNearlyEqual(Midday.SunbeamIntensity, 0.55, 1e-4));

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
