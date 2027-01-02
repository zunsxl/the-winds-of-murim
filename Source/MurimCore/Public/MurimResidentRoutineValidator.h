#pragma once

#include "MurimResidentRoutineTypes.h"

/** Checks the routines after parsing. A fault leaves out that person and nobody else, and names them. */
namespace MurimResidentRoutineValidator
{
/** False for a clock by which nobody can have a day. OutFault says why. */
MURIMCORE_API bool IsValidClock(const FMurimClockConfig& Clock, FString& OutFault);

/** True when this clock can plan this person's days, each of a season with other places. Otherwise OutFault names the
 * field or the clock's fault. */
MURIMCORE_API bool IsValidRoutine(const FMurimResidentRoutine& Routine, const FMurimClockConfig& Clock,
                                  FString& OutFault);

/**
 * Removes unusable and repeated routines and sorts the rest by number. bValid stays true while anybody has a day.
 * Warnings holds one entry for each routine left out. A clock that cannot plan a day leaves nobody and
 * gives the only entry.
 */
MURIMCORE_API FMurimConfigValidationResult ValidateRoutines(TArray<FMurimResidentRoutine>& InOutRoutines,
                                                            const FMurimClockConfig& Clock);
} // namespace MurimResidentRoutineValidator
