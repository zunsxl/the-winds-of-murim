#pragma once

#include "MurimResidentRoutineTypes.h"

class FMurimClockModel;

/**
 * Where a resident is at any time (v0.4.0), from the seed, the person and the clock alone. Nothing is stored or
 * stepped, so skipped hours cannot differ from played ones. The routine must have passed MurimResidentRoutineValidator.
 */
namespace MurimResidentRoutineModel
{
/**
 * One or two parts of each day differ from the habit, one stop in four on average if at least four parts have an
 * alternative, and no two days of a season change the same parts. People set out up to 20 game minutes early or late,
 * but nobody is up between 00:00 and 05:00 for that reason.
 */
MURIMCORE_API FMurimResidentDay PlanDay(uint64 Seed, const FMurimResidentRoutine& Routine, int64 Day,
                                        const FMurimClockConfig& Clock);

MURIMCORE_API FMurimResidentWhereabouts Where(uint64 Seed, const FMurimResidentRoutine& Routine,
                                              const FMurimClockModel& Clock);
} // namespace MurimResidentRoutineModel
