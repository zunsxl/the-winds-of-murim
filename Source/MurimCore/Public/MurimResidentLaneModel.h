#pragma once

#include "MurimResidentRoutineTypes.h"

class FMurimClockModel;

/** Relative to a resident's own house and trade. The city supplies the actual measured places. */
enum class EMurimLanePlace : uint8
{
	Bed,
	Table,
	Home,
	Post,
	Stock,
	Porch,
	Visit
};

enum class EMurimLaneTask : uint8
{
	Sleep,
	Eat,
	Work,
	Sweep,
	Unload,
	Rest
};

/** One destination, not a repeated command. A late walker goes to the current appointment after finishing a transfer.
 */
struct MURIMCORE_API FMurimLaneOrder
{
	EMurimLanePlace Place = EMurimLanePlace::Bed;
	EMurimLaneTask Task = EMurimLaneTask::Sleep;
	EMurimDayPart Part = EMurimDayPart::Night;
	int64 Day = -1;
	int32 StartTick = 0;
	int32 TicksLeft = 0;
	uint64 Seed = 0;
};

namespace MurimResidentLane
{
/** The seven stop times and alternatives come from the resident's existing day. Includes the previous night's tail. */
MURIMCORE_API FMurimLaneOrder At(uint64 Seed, const FMurimResidentRoutine& Routine, const FMurimClockModel& Clock);

/** Batch lengths in complete clip cycles. The resident rests between batches, and finishes each meal or sweep. */
struct MURIMCORE_API FBatch
{
	int32 Cycles = 0;
	double PauseSec = 0.0;
};
MURIMCORE_API FBatch Batch(const FMurimLaneOrder& Order, int32 Index);

/** The timing and reach of one full effort and recovery. Neither can change a plant or the length of the job. */
struct MURIMCORE_API FStroke
{
	double Phase01;
	double TurnDeg;
};
MURIMCORE_API FStroke Stroke(uint64 Seed, uint64 Cycle, double Share01);
} // namespace MurimResidentLane
