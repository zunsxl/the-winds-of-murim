#include "MurimResidentLaneModel.h"
#include "MurimClockModel.h"
#include "MurimResidentRoutineModel.h"
#include "MurimRng.h"

namespace
{
using EPlace = EMurimLanePlace;
using ETask = EMurimLaneTask;

/** Only appointments on this stretch of street. An errand further afield becomes a job at home or at the store. */
struct FPart
{
	int32 Start;
	int32 End;
	int32 Tick;
	FMurimLaneOrder& Order;

	/** Give a fraction of this part to each job, measured between this person's actual leaving times. */
	void From(int32 Percent, EPlace Place, ETask Task)
	{
		const int32 At = Start + (End - Start) * Percent / 100;
		if (Tick >= At)
		{
			Order.StartTick = At;
			Order.Place = Place;
			Order.Task = Task;
		}
		else
		{
			Order.TicksLeft = FMath::Min(Order.TicksLeft, At - Tick);
		}
	}
};

bool UsesLowerSteps(int32 ResidentId)
{
	return ResidentId == 19 || ResidentId == 174;
}

void Morning(FPart Part, int32 ResidentId, bool bChange)
{
	// If the mender and drier leave together, one crosses the whole stair before the other can start.
	const bool bSteps = UsesLowerSteps(ResidentId);
	Part.From(0, bChange ? EPlace::Stock : EPlace::Post, ETask::Work);
	Part.From(bSteps ? 53 : 42, bChange ? EPlace::Post : EPlace::Stock, ETask::Unload);
	// The mender brings the last pot back for a repair at home. The drier can then use the steps
	// for lunch without the two households having to make both long walks in one short break.
	Part.From(bSteps ? 70 : 62, ResidentId == 19 ? EPlace::Home : EPlace::Post, ETask::Work);
}

void CloseUp(FPart Part, int32 ResidentId, bool bChange)
{
	// Pack up where the shift ended before the single-file walks home. Sweeping needs the broom at home.
	const bool bSteps = UsesLowerSteps(ResidentId);
	const bool bAtStock = bChange && ResidentId == 170;
	Part.From(0, bAtStock ? EPlace::Stock : EPlace::Post, ETask::Unload);
	// Clear the steps at the home porch. The walk through the house belongs to supper.
	const int32 PackingShare = bSteps ? (bChange ? 11 : 7) : (bChange ? 16 : 13);
	// The buyer needs time to open the shop door and put down her things outside.
	Part.From(bAtStock ? 35 : PackingShare, bSteps ? EPlace::Porch : EPlace::Home, ETask::Unload);
}

void Evening(FPart Part, const FMurimResidentWhereabouts& Where, int32 ResidentId)
{
	const bool bChange = Where.Stop.Option != 0;
	// The silk buyer visits her friend in the orchard house. The mender stops at the terrace junction.
	if ((ResidentId == 170 && Where.PlaceId == TEXT("D5-21")) ||
	    (ResidentId == 19 && Where.PlaceId == TEXT("D5-UpperTerrace")))
	{
		Part.From(0, EPlace::Visit, ETask::Rest);
		Part.From(ResidentId == 19 ? 37 : 42, EPlace::Table, ETask::Eat);
	}
	else
	{
		Part.From(0, EPlace::Table, ETask::Eat);
		Part.From(bChange ? 39 : 54, EPlace::Home, bChange ? ETask::Sweep : ETask::Rest);
	}
	// Put the tools away and get into bed before midnight, including a climb upstairs.
	Part.From(ResidentId == 19 ? 84 : 80, EPlace::Bed, ETask::Sleep);
}

void FillPart(FPart Part, const FMurimResidentWhereabouts& Where, int32 ResidentId)
{
	const bool bChange = Where.Stop.Option != 0;
	switch (Where.Stop.Part)
	{
	case EMurimDayPart::Dawn:
		Part.From(0, EPlace::Table, ETask::Eat);
		Part.From(bChange ? 52 : 67, EPlace::Home, bChange ? ETask::Work : ETask::Sweep);
		break;
	case EMurimDayPart::Morning:
		Morning(Part, ResidentId, bChange);
		break;
	case EMurimDayPart::Midday:
		Part.From(0, EPlace::Table, ETask::Eat);
		if (bChange)
		{
			Part.From(80, EPlace::Home, ETask::Rest);
		}
		break;
	case EMurimDayPart::Afternoon:
		Part.From(0, EPlace::Post, ETask::Work);
		Part.From(39, EPlace::Stock, ETask::Work);
		Part.From(68, EPlace::Post, ETask::Work);
		break;
	case EMurimDayPart::Dusk:
		CloseUp(Part, ResidentId, bChange);
		break;
	case EMurimDayPart::Evening:
		Evening(Part, Where, ResidentId);
		break;
	default:
		Part.From(0, EPlace::Bed, ETask::Sleep);
		break;
	}
}
} // namespace

FMurimLaneOrder MurimResidentLane::At(uint64 Seed, const FMurimResidentRoutine& Routine, const FMurimClockModel& Clock)
{
	const FMurimResidentWhereabouts Where = MurimResidentRoutineModel::Where(Seed, Routine, Clock);
	const FMurimClockConfig& Config = Clock.GetConfig();
	const int32 Next = static_cast<int32>(Where.Stop.Part) + 1;
	const bool bNight = Next == MurimDayParts;
	const FMurimResidentDay Plan = MurimResidentRoutineModel::PlanDay(Seed, Routine, Where.Day + bNight, Config);
	const int32 End = bNight ? Config.TicksPerGameDay + Plan.Stops[0].LeaveTick : Plan.Stops[Next].LeaveTick;
	const int32 Tick =
	    Clock.GetTickInDay() + (Clock.GetTickInDay() < Where.Stop.LeaveTick ? Config.TicksPerGameDay : 0);

	FMurimLaneOrder Order;
	Order.Part = Where.Stop.Part;
	Order.Day = Where.Day;
	Order.TicksLeft = End - Tick;
	FillPart({Where.Stop.LeaveTick, End, Tick, Order}, Where, Routine.ResidentId);
	FMurimRng Person(Seed ^ static_cast<uint64>(Routine.ResidentId));
	FMurimRng Day(Person.NextUInt64() ^ static_cast<uint64>(Order.Day));
	Order.Seed = Day.NextUInt64() ^ static_cast<uint64>(Order.StartTick);
	return Order;
}

MurimResidentLane::FBatch MurimResidentLane::Batch(const FMurimLaneOrder& Order, int32 Index)
{
	FMurimRng Rng(Order.Seed ^ static_cast<uint64>(Index));
	switch (Order.Task)
	{
	case ETask::Work:
		return {Rng.NextIntRange(1, 3), 3.0 + 10.0 * Rng.NextDouble01()};
	case ETask::Eat:
		return Index == 0 ? FBatch{Rng.NextIntRange(3, 6), 0.0} : FBatch{};
	case ETask::Sweep:
		return Index == 0 ? FBatch{Rng.NextIntRange(4, 7), 0.0} : FBatch{};
	default:
		return {};
	}
}

MurimResidentLane::FStroke MurimResidentLane::Stroke(uint64 Seed, uint64 Cycle, double Share01)
{
	// Both the offset and its derivative vanish at the join. Each stroke still finishes on time,
	// with no change of speed as the next one starts. The largest speed change is less than half.
	FMurimRng Rng(Seed + Cycle);
	const double Earlier = 0.20 * (Rng.NextDouble01() - 0.5);
	const double Hold = 0.16 * (Rng.NextDouble01() - 0.5);
	const double Arch = 4.0 * Share01 * (1.0 - Share01);
	const double Phase = Share01 + Arch * Arch * (Earlier + Hold * (2.0 * Share01 - 1.0));
	return {Phase, 8.0 * (Rng.NextDouble01() - 0.5) * Arch * Arch};
}
