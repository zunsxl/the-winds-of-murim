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
#endif
