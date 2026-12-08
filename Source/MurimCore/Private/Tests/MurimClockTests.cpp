#include "Misc/AutomationTest.h"
#include "MurimClockModel.h"

namespace
{
	constexpr EAutomationTestFlags GMurimCoreTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;
}

// T-CORE-01: FMurimClockModel session initialization and 10.0 s elapsed ticks at Paused/Normal/Fast/Fastest.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimClockT01Test,
	"MurimCore.Clock.T_CORE_01_SessionInitAndSpeeds",
	GMurimCoreTestFlags)

bool FMurimClockT01Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	TestEqual(TEXT("T-CORE-01 Initial Year"), Clock.GetYear(), 1);
	TestEqual(TEXT("T-CORE-01 Initial Season"), static_cast<uint8>(Clock.GetSeason()), static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-01 Initial DayOfSeason"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-01 Initial TickInDay"), Clock.GetTickInDay(), 750);
	TestEqual(TEXT("T-CORE-01 Initial Phase"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Day));
	TestEqual(TEXT("T-CORE-01 Initial Speed"), static_cast<uint8>(Clock.GetActiveSpeed()), static_cast<uint8>(EMurimClockSpeed::Normal));
	TestFalse(TEXT("T-CORE-01 Initially Unpaused"), Clock.IsPaused());

	auto StepTenSeconds = [](FMurimClockModel& Model) -> uint64
	{
		const uint64 Start = Model.GetTotalTicks();
		for (int32 i = 0; i < 200; ++i)
		{
			Model.Step(0.05);
		}
		return Model.GetTotalTicks() - Start;
	};

	Clock.SetPaused(true);
	TestEqual(TEXT("T-CORE-01 Paused 10s ticks"), StepTenSeconds(Clock), uint64(0));

	Clock.SetSpeed(EMurimClockSpeed::Normal);
	TestEqual(TEXT("T-CORE-01 Normal 10s ticks"), StepTenSeconds(Clock), uint64(200));

	Clock.SetSpeed(EMurimClockSpeed::Fast);
	TestEqual(TEXT("T-CORE-01 Fast 10s ticks"), StepTenSeconds(Clock), uint64(800));

	Clock.SetSpeed(EMurimClockSpeed::Fastest);
	TestEqual(TEXT("T-CORE-01 Fastest 10s ticks"), StepTenSeconds(Clock), uint64(2400));

	return true;
}

// T-CORE-02: FMurimClockModel Pause/Unpause speed preservation and direct speed unpause (CE-11, CE-12, EC-8).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimClockT02Test,
	"MurimCore.Clock.T_CORE_02_PauseAndSpeedPreservation",
	GMurimCoreTestFlags)

bool FMurimClockT02Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	Clock.SetSpeed(EMurimClockSpeed::Fast);
	Clock.Step(0.025); // Accumulates half a tick (alpha = 0.5 at 4x? 0.025 * 4 = 0.10 = 2 ticks; use 0.005 for sub-tick alpha)
	Clock.Step(0.005); // 0.005 * 4 = 0.02s (< 0.05s) -> SubTickAlpha = 0.4
	const uint64 TicksBeforePause = Clock.GetTotalTicks();
	const double AlphaBeforePause = Clock.GetSubTickAlpha();

	Clock.TogglePause();
	TestTrue(TEXT("T-CORE-02 Paused after toggle"), Clock.IsPaused());
	TestEqual(TEXT("T-CORE-02 ActiveSpeed is Paused"), static_cast<uint8>(Clock.GetActiveSpeed()), static_cast<uint8>(EMurimClockSpeed::Paused));

	for (int32 i = 0; i < 100; ++i)
	{
		TestEqual(TEXT("T-CORE-02 Step returns 0 while paused"), Clock.Step(0.05), uint64(0));
	}
	TestEqual(TEXT("T-CORE-02 TotalTicks frozen while paused"), Clock.GetTotalTicks(), TicksBeforePause);
	TestEqual(TEXT("T-CORE-02 SubTickAlpha frozen while paused"), Clock.GetSubTickAlpha(), AlphaBeforePause);

	Clock.TogglePause();
	TestFalse(TEXT("T-CORE-02 Unpaused after second toggle"), Clock.IsPaused());
	TestEqual(TEXT("T-CORE-02 Restored Fast speed"), static_cast<uint8>(Clock.GetActiveSpeed()), static_cast<uint8>(EMurimClockSpeed::Fast));

	Clock.SetPaused(true);
	Clock.SetSpeed(EMurimClockSpeed::Fastest);
	TestFalse(TEXT("T-CORE-02 Selecting Fastest while paused unpauses"), Clock.IsPaused());
	TestEqual(TEXT("T-CORE-02 Fastest active"), static_cast<uint8>(Clock.GetActiveSpeed()), static_cast<uint8>(EMurimClockSpeed::Fastest));
	const uint64 TicksStepped = Clock.Step(0.05);
	TestEqual(TEXT("T-CORE-02 Fastest advances 12 ticks per 0.05s"), TicksStepped, uint64(12));

	return true;
}

// T-CORE-03: FMurimClockModel midnight, season, and year rollovers plus daily phase bounds (EC-9).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimClockT03Test,
	"MurimCore.Clock.T_CORE_03_CalendarRolloversAndPhases",
	GMurimCoreTestFlags)

bool FMurimClockT03Test::RunTest(const FString& Parameters)
{
	FMurimClockModel Clock;
	// Advance from Tick 750 to Tick 2399 (1649 ticks = 1649 * 0.05 s at Normal)
	for (int32 i = 0; i < 1649; ++i)
	{
		Clock.Step(0.05);
	}
	TestEqual(TEXT("T-CORE-03 Pre-midnight TickInDay"), Clock.GetTickInDay(), 2399);
	TestEqual(TEXT("T-CORE-03 Pre-midnight Day"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Night phase at 2399"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Night));

	Clock.Step(0.05);
	TestEqual(TEXT("T-CORE-03 Midnight TickInDay == 0"), Clock.GetTickInDay(), 0);
	TestEqual(TEXT("T-CORE-03 Midnight Day == 2"), Clock.GetDayOfSeason(), 2);

	// Advance to Dawn [500, 700), Day [700, 1800), Dusk [1800, 2000), Night [2000, 2400)
	auto StepTicks = [&Clock](int32 Count)
	{
		for (int32 i = 0; i < Count; ++i)
		{
			Clock.Step(0.05);
		}
	};
	StepTicks(499);
	TestEqual(TEXT("T-CORE-03 Tick 499 is Night"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Night));
	StepTicks(1);
	TestEqual(TEXT("T-CORE-03 Tick 500 is Dawn"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Dawn));
	StepTicks(200);
	TestEqual(TEXT("T-CORE-03 Tick 700 is Day"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Day));
	StepTicks(1100);
	TestEqual(TEXT("T-CORE-03 Tick 1800 is Dusk"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Dusk));
	StepTicks(200);
	TestEqual(TEXT("T-CORE-03 Tick 2000 is Night"), static_cast<uint8>(Clock.GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Night));

	// Reset and advance across 1 full year (4 seasons * 6 days * 2400 ticks = 57600 ticks)
	Clock.ResetToSessionStart();
	// Step 5 days + (2400 - 750) = 13650 ticks to reach Summer Day 1
	StepTicks(13650);
	TestEqual(TEXT("T-CORE-03 Summer rollover Season"), static_cast<uint8>(Clock.GetSeason()), static_cast<uint8>(EMurimSeason::Summer));
	TestEqual(TEXT("T-CORE-03 Summer rollover Day"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Summer rollover Year"), Clock.GetYear(), 1);

	// Step 3 more seasons (3 * 6 * 2400 = 43200 ticks) to reach Year 2 Spring Day 1
	StepTicks(43200);
	TestEqual(TEXT("T-CORE-03 Year 2 Season == Spring"), static_cast<uint8>(Clock.GetSeason()), static_cast<uint8>(EMurimSeason::Spring));
	TestEqual(TEXT("T-CORE-03 Year 2 Day == 1"), Clock.GetDayOfSeason(), 1);
	TestEqual(TEXT("T-CORE-03 Year == 2"), Clock.GetYear(), 2);

	return true;
}
