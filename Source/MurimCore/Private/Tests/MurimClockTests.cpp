#include "Misc/AutomationTest.h"
#include "MurimClockModel.h"

namespace
{
constexpr EAutomationTestFlags GMurimCoreTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-01: FMurimClockModel session init (Year 1 · Spring · Day 1 · 08:00, 43200 ticks/day) and 10.0 s real-time stepping.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT01Test, "MurimCore.Clock.T_CORE_01_SessionInitAndRealTimePacing",
                                 GMurimCoreTestFlags)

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

	return true;
}

// T-CORE-02: FMurimClockModel modal pause (SetPaused true/false) tick & SubTickAlpha freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT02Test, "MurimCore.Clock.T_CORE_02_ModalPauseAndSubTickAlphaFreeze",
                                 GMurimCoreTestFlags)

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
	TestEqual(TEXT("T-CORE-02 SubTickAlpha frozen while paused"), Clock.GetSubTickAlpha(), AlphaBeforePause);

	Clock.SetPaused(false);
	TestFalse(TEXT("T-CORE-02 Unpaused after SetPaused(false)"), Clock.IsPaused());
	const uint64 Stepped = Clock.Step(0.03); // 0.02 + 0.03 = 0.05 -> 1 tick
	TestEqual(TEXT("T-CORE-02 Resumed accumulator completes 1 tick cleanly"), Stepped, uint64(1));

	return true;
}

// T-CORE-03: FMurimClockModel midnight (43199->0), season (Day 6->1), year (Winter->Spring) & phase bounds (9000/12600/32400/36000).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT03Test, "MurimCore.Clock.T_CORE_03_CalendarRolloversAndPhases",
                                 GMurimCoreTestFlags)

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

	return true;
}

// T-CORE-04: Determinism across variable DeltaSeconds chunking (0.016 s vs 0.05 s vs clamped > 0.10 s).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimClockT04Test, "MurimCore.Clock.T_CORE_04_DeltaChunkingDeterminism",
                                 GMurimCoreTestFlags)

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

	return true;
}
