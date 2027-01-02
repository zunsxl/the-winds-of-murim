#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimClockModel.h"
#include "MurimResidentLaneModel.h"
#include "MurimResidentRoutineModel.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneCalendarTest, "MurimCore.Routine.T_CORE_53_LaneCalendar",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                     EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter)

bool FMurimLaneCalendarTest::RunTest(const FString&)
{
	using namespace MurimResidentLane;
	using ETask = EMurimLaneTask;
	FMurimClockConfig Config;
	Config.InitialTickInDay = 0;
	TSet<int32> BatchLengths;
	TSet<int32> Dawns;
	for (int32 Id : {17, 19, 170, 173, 174})
	{
		FMurimResidentRoutine Routine;
		Routine.ResidentId = Id;
		for (int32 Part = 0; Part < MurimDayParts; ++Part)
		{
			Routine.Places[Part].Add(TEXT("Home"));
			if (Part < MurimDayParts - 1)
			{
				Routine.Places[Part].Add(Part == 5 ? TEXT("D5-UpperTerrace") : TEXT("Errand"));
			}
		}
		for (uint64 Seed : {0ULL, 1ULL, 20260101ULL})
		{
			FMurimClockModel Clock(Config);
			int32 Meals = 0;
			int32 DawnsSeen = 0;
			int32 Nights = 0;
			while (Clock.GetYear() == 1)
			{
				const FMurimLaneOrder Now = At(Seed, Routine, Clock);
				const auto Expected = MurimResidentRoutineModel::Where(Seed, Routine, Clock);
				if (Now.TicksLeft < 1 || Now.TicksLeft > Config.TicksPerGameDay || Now.Part != Expected.Stop.Part ||
				    Now.Day != Expected.Day)
				{
					AddError(TEXT("A stop lost its boundary or its day"));
					return false;
				}
				if (Now.Task == ETask::Eat)
				{
					++Meals;
					if (Now.Part == EMurimDayPart::Dawn)
					{
						++DawnsSeen;
						Dawns.Add(Now.StartTick);
					}
					if (Batch(Now, 0).Cycles < 1 || Batch(Now, 1).Cycles != 0)
					{
						AddError(TEXT("A meal did not finish"));
						return false;
					}
				}
				if (Now.Task == ETask::Work)
				{
					BatchLengths.Add(Batch(Now, 0).Cycles);
				}
				Nights += Now.Task == ETask::Sleep && Now.Part == EMurimDayPart::Evening;
				// Skipping directly to the last tick of this stop gives the same job and one tick remaining.
				FMurimClockModel Skip(Config);
				Skip.AdvanceByTicks(Clock.GetTotalTicks() + Now.TicksLeft - 1);
				const FMurimLaneOrder Last = At(Seed, Routine, Skip);
				if (Last.Place != Now.Place || Last.Task != Now.Task || Last.Seed != Now.Seed || Last.TicksLeft != 1 ||
				    Batch(Last, 2).PauseSec != Batch(Now, 2).PauseSec)
				{
					AddError(TEXT("The same tick reached by skipping gave another day"));
					return false;
				}
				Clock.AdvanceByTicks(Now.TicksLeft);
			}
			TestEqual(TEXT("24 lived days"), DawnsSeen, 24);
			TestEqual(TEXT("Breakfast, lunch and supper on all of them"), Meals, 72);
			TestEqual(TEXT("Bed before midnight"), Nights, 24);
		}
	}
	TestTrue(TEXT("Staggered starts"), Dawns.Num() > 20);
	TestEqual(TEXT("Work does not repeat in a fixed rhythm"), BatchLengths.Num(), 3);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneRhythmTest, "MurimCore.Routine.T_CORE_54_LaneRhythm",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                     EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter)

bool FMurimLaneRhythmTest::RunTest(const FString&)
{
	using MurimResidentLane::Stroke;
	constexpr double Dt = 1.0 / 512.0;
	for (uint64 Seed : {0ULL, 1ULL, 20260101ULL})
	{
		TSet<int32> Midpoints;
		TSet<int32> Turns;
		for (uint64 Cycle = 0; Cycle < 64; ++Cycle)
		{
			auto Was = Stroke(Seed, Cycle, 0.0);
			TestTrue(TEXT("Starts on the pose"), Was.Phase01 == 0.0 && Was.TurnDeg == 0.0);
			for (int32 Frame = 1; Frame <= 512; ++Frame)
			{
				const auto Now = Stroke(Seed, Cycle, Frame * Dt);
				const double Rate = (Now.Phase01 - Was.Phase01) / Dt;
				const bool bJoin = Frame == 1 || Frame == 512;
				if (!(Rate > 0.5 && Rate < 1.5) || FMath::Abs(Now.TurnDeg) > 4.0 ||
				    (bJoin && (FMath::Abs(Rate - 1.0) > 0.01 || FMath::Abs(Now.TurnDeg - Was.TurnDeg) > 0.001)))
				{
					AddError(FString::Printf(TEXT("Stroke stalled or sped up at %d with rate %.3f"), Frame, Rate));
					return false;
				}
				Was = Now;
			}
			TestTrue(TEXT("Finishes on the pose"), Was.Phase01 == 1.0 && Was.TurnDeg == 0.0);
			const auto Mid = Stroke(Seed, Cycle, 0.5);
			Midpoints.Add(FMath::RoundToInt32(Mid.Phase01 * 100));
			Turns.Add(FMath::RoundToInt32(Mid.TurnDeg * 10));
		}
		TestTrue(TEXT("The same job varies in timing and reach"), Midpoints.Num() > 8 && Turns.Num() > 8);
	}
	return !HasAnyErrors();
}
#endif
