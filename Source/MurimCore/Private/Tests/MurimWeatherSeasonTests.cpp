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

	return true;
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

	return true;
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

	return true;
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

	return true;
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

	return true;
}

// T-CORE-15: Forward-only Pass Time presets + coupled AdvanceForPassTime across season boundaries (< 2 ms).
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

	// 4. Worst-case 273,600-tick NextSeason (Winter Day 1 00:00 -> Year 2 Spring Day 1 08:00) in < 2 ms
	{
		FMurimClockModel WorstClock;
		WorstClock.AdvanceByTicks(3ULL * 6ULL * 43200ULL - 14400ULL);
		FMurimWeatherSeasonModel WorstWeather(FMurimWeatherConfig{}, 20260101ULL);
		WorstWeather.ForceWeatherImmediate(EMurimWeatherState::Snow);
		const uint64 WorstDelta = WorstClock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextSeason);
		TestEqual(TEXT("T-CORE-15 Worst-case NextSeason == 273600 ticks"), WorstDelta, uint64(273600));

		const double StartTime = FPlatformTime::Seconds();
		WorstWeather.AdvanceForPassTime(WorstClock, WorstDelta);
		const double ElapsedMs = (FPlatformTime::Seconds() - StartTime) * 1000.0;

		TestEqual(TEXT("T-CORE-15 Winter->Spring increments Year to 2"), WorstClock.GetYear(), 2);
		TestEqual(TEXT("T-CORE-15 Winter->Spring Season == Spring"), static_cast<uint8>(WorstClock.GetSeason()),
		          static_cast<uint8>(EMurimSeason::Spring));
		TestEqual(TEXT("T-CORE-15 Winter->Spring clears SnowIntensity"), WorstWeather.GetSnapshot().SnowIntensity, 0.0);
		TestTrue(TEXT("T-CORE-15 Worst-case AdvanceForPassTime < 2.0 ms"), ElapsedMs < 2.0);
	}

	return true;
}
