#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "MurimClockModel.h"
#include <limits>

namespace MurimClockTests
{
constexpr EAutomationTestFlags GMurimClockTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

FMurimClockConfig MakeCompactClockConfig()
{
	FMurimClockConfig Cfg;
	Cfg.BaseTickSeconds = 0.05;
	Cfg.MaxDeltaSeconds = 0.10;
	Cfg.TicksPerGameHour = 1;
	Cfg.TicksPerGameDay = 24;
	Cfg.DaysPerSeason = 2;
	Cfg.SeasonsPerYear = 4;
	Cfg.InitialYear = 3;
	Cfg.InitialSeasonIndex = 0;
	Cfg.InitialDayOfSeason = 2;
	Cfg.InitialTickInDay = 23;
	Cfg.TitleTickInDay = 10;
	Cfg.DawnStartTick = 4;
	Cfg.DayStartTick = 8;
	Cfg.DuskStartTick = 16;
	Cfg.NightStartTick = 20;
	return Cfg;
}
} // namespace MurimClockTests

// T-CORE-01: FMurimClockModel session init (Year 1 · Spring · Day 1 · 08:00, 43200 ticks/day) and 10.0 s real-time
// stepping.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT01Test, "MurimCore.Clock.T_CORE_01_SessionInitAndRealTimePacing",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockT01Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	TestEqual(TEXT("T-CORE-01 Initial Year"), Clock.GetYear(), 1);
	TestEqual(TEXT("T-CORE-01 Initial Season"), static_cast<uint8>(Clock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-01 Initial DayOfSeason"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-01 Initial TickInDay (08:00)"), Clock.GetTickInDay(), 14400);
	TestEqual(TEXT("T-CORE-01 TicksPerGameDay == 43200"), Clock.GetConfig().TicksPerGameDay, 43200);
	TestEqual(TEXT("T-CORE-01 TicksPerGameHour == 1800"), Clock.GetConfig().TicksPerGameHour, 1800);
	TestEqual(TEXT("T-CORE-01 Initial Phase == Day"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Day));
	TestFalse(TEXT("T-CORE-01 Initially Unpaused"), Clock.IsPaused());

	const uint64 StartTicks = Clock.GetTotalTicks();
	for (int32 i = 0; i < 200; ++i)
	{
		Clock.Step(0.05);
	}
	TestEqual(TEXT("T-CORE-01 10.0 s advances exact 200 ticks"), Clock.GetTotalTicks() - StartTicks, uint64(200));
	TestEqual(TEXT("T-CORE-01 TickInDay == 14600 after 10.0 s"), Clock.GetTickInDay(), 14600);

	// Title screen clock starts paused at 09:00 (16200)
	Clock.ConfigureForTitleScreen();
	TestTrue(TEXT("T-CORE-01 Title screen clock paused"), Clock.IsPaused());
	TestEqual(TEXT("T-CORE-01 Title TickInDay == 16200"), Clock.GetTickInDay(), 16200);
	TestEqual(TEXT("T-CORE-01 Title screen step advances 0 ticks"), Clock.Step(0.05), uint64(0));

	return !HasAnyErrors();
}

// T-CORE-02: FMurimClockModel modal pause (SetPaused true/false) tick & SubTickAlpha freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT02Test, "MurimCore.Clock.T_CORE_02_ModalPauseAndSubTickAlphaFreeze",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockT02Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	Clock.Step(0.02); // SubTickAlpha = 0.4
	const uint64 TicksBeforePause = Clock.GetTotalTicks();
	const double AlphaBeforePause = Clock.GetSubTickAlpha();
	TestTrue(TEXT("T-CORE-02 SubTickAlpha > 0 before pause"), AlphaBeforePause > 0.3);

	Clock.SetPaused(true);
	TestTrue(TEXT("T-CORE-02 Paused after SetPaused(true)"), Clock.IsPaused());
	for (int32 i = 0; i < 100; ++i)
	{
		TestEqual(TEXT("T-CORE-02 Step returns 0 while paused"), Clock.Step(0.05), uint64(0));
	}
	TestEqual(TEXT("T-CORE-02 TotalTicks frozen while paused"), Clock.GetTotalTicks(), TicksBeforePause);
	TestEqual(TEXT("T-CORE-02 SubTickAlpha frozen while paused"), Clock.GetSubTickAlpha(), AlphaBeforePause, 0.0);

	Clock.SetPaused(false);
	TestFalse(TEXT("T-CORE-02 Unpaused after SetPaused(false)"), Clock.IsPaused());
	const uint64 Stepped = Clock.Step(0.03); // 0.02 + 0.03 = 0.05 -> 1 tick
	TestEqual(TEXT("T-CORE-02 Resumed accumulator completes 1 tick cleanly"), Stepped, uint64(1));

	return !HasAnyErrors();
}

// T-CORE-03: FMurimClockModel midnight (43199->0), season (Day 6->1), year (Winter->Spring) & phase bounds
// (9000/12600/32400/36000).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT03Test, "MurimCore.Clock.T_CORE_03_CalendarRolloversAndPhases",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockT03Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	// Advance from Tick 14400 to Tick 43199 (28799 ticks)
	Clock.AdvanceByTicks(28799ULL);
	TestEqual(TEXT("T-CORE-03 Pre-midnight TickInDay"), Clock.GetTickInDay(), 43199);
	TestEqual(TEXT("T-CORE-03 Pre-midnight Day"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Night phase at 43199"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Night));

	Clock.Step(0.05);
	TestEqual(TEXT("T-CORE-03 Midnight TickInDay == 0"), Clock.GetTickInDay(), 0);
	TestEqual(TEXT("T-CORE-03 Midnight Day == 2"), Clock.GetDayOfSeason(), 2);

	// Dawn [9000, 12600), Day [12600, 32400), Dusk [32400, 36000), Night [36000, 43200) U [0, 9000)
	Clock.AdvanceByTicks(8999ULL);
	TestEqual(TEXT("T-CORE-03 Tick 8999 is Night"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Night));
	Clock.AdvanceByTicks(1ULL);
	TestEqual(TEXT("T-CORE-03 Tick 9000 is Dawn"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Dawn));
	Clock.AdvanceByTicks(3600ULL);
	TestEqual(TEXT("T-CORE-03 Tick 12600 is Day"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Day));
	Clock.AdvanceByTicks(19800ULL);
	TestEqual(TEXT("T-CORE-03 Tick 32400 is Dusk"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Dusk));
	Clock.AdvanceByTicks(3600ULL);
	TestEqual(TEXT("T-CORE-03 Tick 36000 is Night"), static_cast<uint8>(Clock.GetDayPhase()),
	          static_cast<uint8>(EMurimDayPhase::Night));

	// Reset and advance to Summer Day 1
	Clock.ResetToSessionStart();
	const uint64 TicksToSummer = uint64(5) * 43200ULL + uint64(43200 - 14400);
	Clock.AdvanceByTicks(TicksToSummer);
	TestEqual(TEXT("T-CORE-03 Summer rollover Season"), static_cast<uint8>(Clock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Summer));
	TestEqual(TEXT("T-CORE-03 Summer rollover Day"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Summer rollover Year"), Clock.GetYear(), 1);

	// Advance 3 more seasons (3 * 6 * 43200 = 777600 ticks) -> Year 2 Spring Day 1
	Clock.AdvanceByTicks(uint64(3) * 6ULL * 43200ULL);
	TestEqual(TEXT("T-CORE-03 Year 2 Season == Spring"), static_cast<uint8>(Clock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-03 Year 2 Day == 1"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Year == 2"), Clock.GetYear(), 2);

	return !HasAnyErrors();
}

// T-CORE-04: Determinism across variable DeltaSeconds chunking (0.016 s vs 0.05 s vs clamped > 0.10 s).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT04Test, "MurimCore.Clock.T_CORE_04_DeltaChunkingDeterminism",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockT04Test::RunTest(const FString& Parameters)
{
	FMurimClockModel ClockFixed50ms;
	FMurimClockModel Clock16ms;
	FMurimClockModel ClockClamped;

	// 8.0 seconds at 0.05 s (160 steps) = 160 ticks
	for (int32 i = 0; i < 160; ++i)
	{
		ClockFixed50ms.Step(0.05);
	}
	// 8.0 seconds at 0.016 s (500 steps) = 160 ticks
	for (int32 i = 0; i < 500; ++i)
	{
		Clock16ms.Step(0.016);
	}
	// 80 steps of 0.50 s -> each clamped to MaxDeltaSeconds (0.10 s) = 8.0 s effective = 160 ticks
	for (int32 i = 0; i < 80; ++i)
	{
		ClockClamped.Step(0.50);
	}

	TestEqual(TEXT("T-CORE-04 50ms TotalTicks == 160"), ClockFixed50ms.GetTotalTicks(), uint64(160));
	TestEqual(TEXT("T-CORE-04 16ms TotalTicks == 50ms TotalTicks"), Clock16ms.GetTotalTicks(),
	          ClockFixed50ms.GetTotalTicks());
	TestEqual(TEXT("T-CORE-04 16ms TickInDay == 50ms TickInDay"), Clock16ms.GetTickInDay(),
	          ClockFixed50ms.GetTickInDay());
	TestEqual(TEXT("T-CORE-04 Clamped >0.10s TotalTicks == 50ms TotalTicks"), ClockClamped.GetTotalTicks(),
	          ClockFixed50ms.GetTotalTicks());
	TestEqual(TEXT("T-CORE-04 Clamped >0.10s TickInDay == 50ms TickInDay"), ClockClamped.GetTickInDay(),
	          ClockFixed50ms.GetTickInDay());

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockConfigPauseAndStepRolloverTest,
                                 "MurimCore.Clock.ConfigTogglePauseAndStepRollovers",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockConfigPauseAndStepRolloverTest::RunTest(const FString& Parameters)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();
	const double NegInf = -std::numeric_limits<double>::infinity();

	// 1. Custom valid config via constructor & invalid config fallback to compiled defaults.
	const FMurimClockConfig CustomCfg = MurimClockTests::MakeCompactClockConfig();
	FMurimClockModel CustomClock(CustomCfg);
	TestEqual(TEXT("Custom ctor DaysPerSeason"), CustomClock.GetConfig().DaysPerSeason, 2);
	TestEqual(TEXT("Custom ctor Year"), CustomClock.GetYear(), 3);
	TestEqual(TEXT("Custom ctor Season"), static_cast<uint8>(CustomClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("Custom ctor DayOfSeason"), CustomClock.GetDayOfSeason(), 2);
	TestEqual(TEXT("Custom ctor TickInDay"), CustomClock.GetTickInDay(), 23);
	TestEqual(TEXT("Custom ctor TotalTicks"), CustomClock.GetTotalTicks(), uint64(0));
	TestEqual(TEXT("Custom ctor SubTickAlpha"), CustomClock.GetSubTickAlpha(), 0.0, 0.0);
	TestFalse(TEXT("Custom ctor unpaused"), CustomClock.IsPaused());

	FMurimClockConfig BadCfg;
	BadCfg.SchemaVersion = 99;
	BadCfg.TicksPerGameDay = 100;
	FMurimClockModel FallbackClock(BadCfg);
	TestEqual(TEXT("Invalid ctor config falls back to 43200 ticks/day"), FallbackClock.GetConfig().TicksPerGameDay,
	          43200);
	TestEqual(TEXT("Invalid ctor config falls back to InitialTickInDay 14400"), FallbackClock.GetTickInDay(), 14400);

	// 2. Configure resets advanced, paused, sub-tick-accumulated clock and falls back on invalid input.
	CustomClock.AdvanceByTicks(10ULL);
	CustomClock.Step(0.025);
	CustomClock.SetPaused(true);
	CustomClock.Configure(CustomCfg);
	TestEqual(TEXT("Configure resets TotalTicks"), CustomClock.GetTotalTicks(), uint64(0));
	TestEqual(TEXT("Configure resets SubTickAlpha"), CustomClock.GetSubTickAlpha(), 0.0, 0.0);
	TestFalse(TEXT("Configure clears paused flag"), CustomClock.IsPaused());

	FMurimClockConfig BadDaysCfg = CustomCfg;
	BadDaysCfg.DaysPerSeason = 0;
	CustomClock.Configure(BadDaysCfg);
	TestEqual(TEXT("Configure with invalid config restores default DaysPerSeason == 6"),
	          CustomClock.GetConfig().DaysPerSeason, 6);

	// 3. ResetToSessionStart clears TickAccumulator, SubTickAlpha, TotalTicks, and bPaused.
	CustomClock.Configure(CustomCfg);
	CustomClock.AdvanceByTicks(5ULL);
	CustomClock.Step(0.02);
	CustomClock.SetPaused(true);
	CustomClock.ResetToSessionStart();
	TestEqual(TEXT("ResetToSessionStart TotalTicks == 0"), CustomClock.GetTotalTicks(), uint64(0));
	TestEqual(TEXT("ResetToSessionStart SubTickAlpha == 0"), CustomClock.GetSubTickAlpha(), 0.0, 0.0);
	TestFalse(TEXT("ResetToSessionStart clears pause"), CustomClock.IsPaused());
	TestEqual(TEXT("ResetToSessionStart clears TickAccumulator (0.03 < 0.05 yields 0 ticks)"), CustomClock.Step(0.03),
	          uint64(0));

	// 4. ConfigureForTitleScreen uses custom TitleTickInDay and resets calendar/subtick/pause.
	CustomClock.AdvanceByTicks(30ULL);
	CustomClock.ConfigureForTitleScreen();
	TestEqual(TEXT("Title screen uses custom TitleTickInDay"), CustomClock.GetTickInDay(), 10);
	TestEqual(TEXT("Title screen resets Year to InitialYear"), CustomClock.GetYear(), 3);
	TestEqual(TEXT("Title screen resets DayOfSeason to InitialDay"), CustomClock.GetDayOfSeason(), 2);
	TestEqual(TEXT("Title screen resets TotalTicks"), CustomClock.GetTotalTicks(), uint64(0));
	TestEqual(TEXT("Title screen resets SubTickAlpha"), CustomClock.GetSubTickAlpha(), 0.0, 0.0);
	TestTrue(TEXT("Title screen is paused"), CustomClock.IsPaused());
	TestEqual(TEXT("Title screen Step returns 0"), CustomClock.Step(0.05), uint64(0));

	// 5. SetPaused idempotency and TogglePause freeze/resume.
	FMurimClockModel PauseClock;
	PauseClock.SetPaused(true);
	PauseClock.SetPaused(true);
	TestTrue(TEXT("SetPaused(true) idempotent"), PauseClock.IsPaused());
	PauseClock.SetPaused(false);
	PauseClock.SetPaused(false);
	TestFalse(TEXT("SetPaused(false) idempotent"), PauseClock.IsPaused());

	PauseClock.TogglePause();
	TestTrue(TEXT("TogglePause false->true"), PauseClock.IsPaused());
	TestEqual(TEXT("TogglePause paused Step returns 0"), PauseClock.Step(0.05), uint64(0));
	PauseClock.TogglePause();
	TestFalse(TEXT("TogglePause true->false"), PauseClock.IsPaused());
	TestEqual(TEXT("TogglePause resumed Step returns 1"), PauseClock.Step(0.05), uint64(1));
	PauseClock.ConfigureForTitleScreen();
	TestTrue(TEXT("TitleScreen starts paused before TogglePause"), PauseClock.IsPaused());
	PauseClock.TogglePause();
	TestFalse(TEXT("TogglePause unpauses TitleScreen clock"), PauseClock.IsPaused());

	// 6. Step() dt<=0, NaN, +-Inf, AccumulatorEpsilon (1e-12), and SubTickAlpha 0.999999 clamp.
	FMurimClockModel EdgeClock;
	TestEqual(TEXT("Step(0.0) advances 0 ticks"), EdgeClock.Step(0.0), uint64(0));
	TestEqual(TEXT("Step(-0.5) advances 0 ticks"), EdgeClock.Step(-0.5), uint64(0));
	TestEqual(TEXT("Step(NaN) advances 0 ticks"), EdgeClock.Step(QuietNaN), uint64(0));
	TestEqual(TEXT("Step(-Inf) advances 0 ticks"), EdgeClock.Step(NegInf), uint64(0));
	TestEqual(TEXT("Step invalid dt leaves SubTickAlpha == 0"), EdgeClock.GetSubTickAlpha(), 0.0, 0.0);
	FMurimClockModel PosInfClock;
	TestEqual(TEXT("Step(+Inf) clamps to MaxDeltaSeconds (2 ticks)"), PosInfClock.Step(PosInf), uint64(2));

	TestEqual(TEXT("Step within AccumulatorEpsilon advances 1 tick"), EdgeClock.Step(0.05 - 0.5e-12), uint64(1));
	TestEqual(TEXT("Step within AccumulatorEpsilon leaves SubTickAlpha == 0"), EdgeClock.GetSubTickAlpha(), 0.0, 0.0);

	TestEqual(TEXT("Step just outside epsilon advances 0 ticks"), EdgeClock.Step(0.05 - 1e-8), uint64(0));
	TestEqual(TEXT("SubTickAlpha clamped to 0.999999"), EdgeClock.GetSubTickAlpha(), 0.999999, 1e-12);

	// 7. AdvanceOneTick() full season and Winter->Spring year rollovers driven purely by Step().
	FMurimClockModel StepRolloverClock(CustomCfg); // Year 3, Spring, Day 2, Tick 23 (24 ticks/day, 2 days/season)
	TestEqual(TEXT("Step triggers Spring->Summer rollover"), StepRolloverClock.Step(0.05), uint64(1));
	TestEqual(TEXT("Step rollover Season == Summer"), static_cast<uint8>(StepRolloverClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Summer));
	TestEqual(TEXT("Step rollover Day == 1"), StepRolloverClock.GetDayOfSeason(), 1);
	TestEqual(TEXT("Step rollover Tick == 0"), StepRolloverClock.GetTickInDay(), 0);
	TestEqual(TEXT("Step rollover Year unchanged"), StepRolloverClock.GetYear(), 3);

	// Advance 48 ticks (1 full Summer season) via Step(0.10) = 2 ticks/call -> Autumn Day 1 Tick 0.
	for (int32 Call = 0; Call < 24; ++Call)
	{
		StepRolloverClock.Step(0.10);
	}
	TestEqual(TEXT("Step rollover Season == Autumn"), static_cast<uint8>(StepRolloverClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Autumn));
	TestEqual(TEXT("Step rollover Autumn Day == 1"), StepRolloverClock.GetDayOfSeason(), 1);

	// Advance 48 ticks -> Winter Day 1 Tick 0.
	for (int32 Call = 0; Call < 24; ++Call)
	{
		StepRolloverClock.Step(0.10);
	}
	TestEqual(TEXT("Step rollover Season == Winter"), static_cast<uint8>(StepRolloverClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Winter));
	TestEqual(TEXT("Step rollover Winter Day == 1"), StepRolloverClock.GetDayOfSeason(), 1);

	// Advance 47 ticks -> Winter Day 2 Tick 23, then 1 final tick -> Year 4 Spring Day 1 Tick 0.
	for (int32 Call = 0; Call < 23; ++Call)
	{
		StepRolloverClock.Step(0.10);
	}
	StepRolloverClock.Step(0.05);
	TestEqual(TEXT("Pre-year rollover Winter Day 2"), StepRolloverClock.GetDayOfSeason(), 2);
	TestEqual(TEXT("Pre-year rollover Tick 23"), StepRolloverClock.GetTickInDay(), 23);
	TestEqual(TEXT("Pre-year rollover Year 3"), StepRolloverClock.GetYear(), 3);

	TestEqual(TEXT("Step triggers Winter->Spring year rollover"), StepRolloverClock.Step(0.05), uint64(1));
	TestEqual(TEXT("Year rollover Season == Spring"), static_cast<uint8>(StepRolloverClock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("Year rollover Day == 1"), StepRolloverClock.GetDayOfSeason(), 1);
	TestEqual(TEXT("Year rollover Tick == 0"), StepRolloverClock.GetTickInDay(), 0);
	TestEqual(TEXT("Year rollover Year == 4"), StepRolloverClock.GetYear(), 4);

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockPassTimeQueriesAndPhasesTest,
                                 "MurimCore.Clock.PassTimePresetsAdvanceQueriesAndPhaseEdges",
                                 MurimClockTests::GMurimClockTestFlags)

bool FMurimClockPassTimeQueriesAndPhasesTest::RunTest(const FString& Parameters)
{
	// 1. ComputePassTimeDeltaTicks: CustomHours bounds, PlusOneDay, NextSeason, invalid enum, and Target==Cur edge.
	FMurimClockModel Clock; // TickInDay = 14400, Spring Day 1
	TestEqual(TEXT("CustomHours 0 clamped to 1h"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 0), uint64(1800));
	TestEqual(TEXT("CustomHours -5 clamped to 1h"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, -5), uint64(1800));
	TestEqual(TEXT("CustomHours 1 == 1800"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 1),
	          uint64(1800));
	TestEqual(TEXT("CustomHours 3 == 5400"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 3),
	          uint64(5400));
	TestEqual(TEXT("CustomHours 24 == 43200"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 24),
	          uint64(43200));
	TestEqual(TEXT("CustomHours 25 clamped to 24h"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 25), uint64(43200));
	TestEqual(TEXT("CustomHours 100 clamped to 24h"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::CustomHours, 100), uint64(43200));

	TestEqual(TEXT("NextDusk forward same-day from 14400"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDusk), uint64(18000));
	TestEqual(TEXT("NextNight forward same-day from 14400"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextNight), uint64(21600));
	TestEqual(TEXT("NextDawn wrap next-day from 14400"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDawn), uint64(37800));
	TestEqual(TEXT("NextDay wrap next-day from 14400"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDay),
	          uint64(41400));
	TestEqual(TEXT("PlusOneDay == 43200"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::PlusOneDay),
	          uint64(43200));
	TestEqual(TEXT("Invalid enum preset returns TicksPerGameHour"),
	          Clock.ComputePassTimeDeltaTicks(static_cast<EMurimPassTimePreset>(99)), uint64(1800));

	// NextSeason from Spring Day 1 08:00 -> exact 6 days (259200 ticks), landing Summer Day 1 08:00.
	const uint64 NextSeasonDelta = Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextSeason);
	TestEqual(TEXT("NextSeason from Spring Day 1 08:00 == 259200"), NextSeasonDelta, uint64(259200));
	Clock.AdvanceByTicks(NextSeasonDelta);
	TestEqual(TEXT("After NextSeason Season == Summer"), static_cast<uint8>(Clock.GetSeason()),
	          static_cast<uint8>(EMurimSeason::Summer));
	TestEqual(TEXT("After NextSeason Day == 1"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("After NextSeason TickInDay == 14400"), Clock.GetTickInDay(), 14400);

	// Exact TargetTick == CurTick boundary for all 4 phase presets (must wrap full day, never return 0).
	Clock.ResetToSessionStart();
	Clock.AdvanceByTicks(uint64(43200 - 14400 + 8999)); // Tick 8999
	TestEqual(TEXT("NextDawn at 8999 == 1"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDawn),
	          uint64(1));
	Clock.AdvanceByTicks(1ULL); // Tick 9000 == DawnStartTick
	TestEqual(TEXT("NextDawn at exact 9000 wraps full day"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDawn), uint64(43200));
	Clock.AdvanceByTicks(1ULL); // Tick 9001
	TestEqual(TEXT("NextDawn at 9001 == 43199"), Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDawn),
	          uint64(43199));

	Clock.AdvanceByTicks(uint64(12600 - 9001)); // Tick 12600 == DayStartTick
	TestEqual(TEXT("NextDay at exact 12600 wraps full day"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDay), uint64(43200));
	Clock.AdvanceByTicks(uint64(32400 - 12600)); // Tick 32400 == DuskStartTick
	TestEqual(TEXT("NextDusk at exact 32400 wraps full day"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextDusk), uint64(43200));
	Clock.AdvanceByTicks(uint64(36000 - 32400)); // Tick 36000 == NightStartTick
	TestEqual(TEXT("NextNight at exact 36000 wraps full day"),
	          Clock.ComputePassTimeDeltaTicks(EMurimPassTimePreset::NextNight), uint64(43200));

	// 2. AdvanceByTicks(0) preserves subtick accumulator; AdvanceByTicks(>0) clears subtick accumulator.
	FMurimClockModel SubClock;
	SubClock.Step(0.02); // SubTickAlpha == 0.4
	const uint64 TicksBeforeZero = SubClock.GetTotalTicks();
	const int32 TickInDayBeforeZero = SubClock.GetTickInDay();
	SubClock.AdvanceByTicks(0ULL);
	TestEqual(TEXT("AdvanceByTicks(0) preserves TotalTicks"), SubClock.GetTotalTicks(), TicksBeforeZero);
	TestEqual(TEXT("AdvanceByTicks(0) preserves TickInDay"), SubClock.GetTickInDay(), TickInDayBeforeZero);
	TestEqual(TEXT("AdvanceByTicks(0) preserves SubTickAlpha"), SubClock.GetSubTickAlpha(), 0.4, 1e-12);
	TestEqual(TEXT("AdvanceByTicks(0) preserves TickAccumulator"), SubClock.Step(0.03), uint64(1));

	SubClock.Step(0.02); // SubTickAlpha == 0.4 again
	SubClock.AdvanceByTicks(1ULL);
	TestEqual(TEXT("AdvanceByTicks(>0) clears SubTickAlpha"), SubClock.GetSubTickAlpha(), 0.0, 0.0);
	TestEqual(TEXT("AdvanceByTicks(>0) clears TickAccumulator"), SubClock.Step(0.03), uint64(0));

	// 3. GetNormalizedTimeOfDay, GetSeasonElapsedDays, GetSeasonProgress across starts, subtick, and upper bounds.
	FMurimClockModel QueryClock;
	QueryClock.AdvanceByTicks(uint64(43200 - 14400)); // Day 2 Tick 0 -> reset to Day 1 Tick 0 via custom config
	FMurimClockConfig ZeroStartCfg;
	ZeroStartCfg.InitialTickInDay = 0;
	QueryClock.Configure(ZeroStartCfg);
	TestEqual(TEXT("Day 1 Tick 0 NormalizedTOD == 0"), QueryClock.GetNormalizedTimeOfDay(), 0.0, 0.0);
	TestEqual(TEXT("Day 1 Tick 0 SeasonElapsedDays == 0"), QueryClock.GetSeasonElapsedDays(), 0.0, 0.0);
	TestEqual(TEXT("Spring Day 1 Tick 0 SeasonProgress == 0"), QueryClock.GetSeasonProgress(), 0.0, 0.0);

	// SubTickAlpha contributes to GetNormalizedTimeOfDay and GetSeasonElapsedDays.
	QueryClock.Step(0.025); // SubTickAlpha == 0.5
	TestEqual(TEXT("SubTickAlpha contributes to NormalizedTOD"), QueryClock.GetNormalizedTimeOfDay(), 0.5 / 43200.0,
	          1e-12);
	TestEqual(TEXT("SubTickAlpha contributes to SeasonElapsedDays"), QueryClock.GetSeasonElapsedDays(), 0.5 / 43200.0,
	          1e-12);

	// Season starts: Summer 1.0, Autumn 2.0, Winter 3.0.
	QueryClock.AdvanceByTicks(uint64(6) * 43200ULL);
	TestEqual(TEXT("Summer Day 1 Tick 0 SeasonProgress == 1.0"), QueryClock.GetSeasonProgress(), 1.0, 1e-12);
	QueryClock.AdvanceByTicks(uint64(6) * 43200ULL);
	TestEqual(TEXT("Autumn Day 1 Tick 0 SeasonProgress == 2.0"), QueryClock.GetSeasonProgress(), 2.0, 1e-12);
	QueryClock.AdvanceByTicks(uint64(6) * 43200ULL);
	TestEqual(TEXT("Winter Day 1 Tick 0 SeasonProgress == 3.0"), QueryClock.GetSeasonProgress(), 3.0, 1e-12);

	// Winter Day 6 Tick 43199 + near-1.0 subtick exercises upper clamps without reaching 1.0 / 6.0 / 4.0.
	QueryClock.AdvanceByTicks(uint64(5) * 43200ULL + 43199ULL);
	QueryClock.Step(0.05 - 1e-8);
	const double EndTod = QueryClock.GetNormalizedTimeOfDay();
	const double EndDays = QueryClock.GetSeasonElapsedDays();
	const double EndProg = QueryClock.GetSeasonProgress();
	TestTrue(TEXT("End-of-day NormalizedTOD near 1 and <= 0.999999999"), EndTod > 0.99997 && EndTod <= 0.999999999);
	TestTrue(TEXT("End-of-season ElapsedDays near 6 and <= 6 - 1e-9"),
	         EndDays > 5.99997 && EndDays <= 6.0 - 1e-9);
	TestTrue(TEXT("End-of-year SeasonProgress near 4 and <= 3.999999999"), EndProg > 3.99999 && EndProg <= 3.999999999);

	// 4. GetDayPhase exact inclusive lower and exclusive upper edge ticks (0, 8999, 9000, 12599, 12600, 32399, 32400,
	// 35999, 36000, 43199).
	struct FPhaseProbe
	{
		int32 Tick;
		EMurimDayPhase Expected;
	};
	const FPhaseProbe Probes[] = {
	    {0, EMurimDayPhase::Night},     {8999, EMurimDayPhase::Night},  {9000, EMurimDayPhase::Dawn},
	    {12599, EMurimDayPhase::Dawn},  {12600, EMurimDayPhase::Day},   {32399, EMurimDayPhase::Day},
	    {32400, EMurimDayPhase::Dusk},  {35999, EMurimDayPhase::Dusk},  {36000, EMurimDayPhase::Night},
	    {43199, EMurimDayPhase::Night},
	};
	for (const FPhaseProbe& Probe : Probes)
	{
		FMurimClockConfig ProbeCfg;
		ProbeCfg.InitialTickInDay = Probe.Tick;
		FMurimClockModel ProbeClock(ProbeCfg);
		TestEqual(*FString::Printf(TEXT("GetDayPhase at tick %d"), Probe.Tick),
		          static_cast<uint8>(ProbeClock.GetDayPhase()), static_cast<uint8>(Probe.Expected));
	}

	return !HasAnyErrors();
}

#endif
