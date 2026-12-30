#pragma once

#include "MurimResidentRoutineTypes.h"

/** Checks the routines after parsing. A fault leaves out that person and nobody else, and names them. */
namespace MurimResidentRoutineValidator
{
/** True when this person's days can be planned by this clock. OutFault names the field otherwise. */
MURIMCORE_API bool IsValidRoutine(const FMurimResidentRoutine& Routine, const FMurimClockConfig& Clock,
                                  FString& OutFault);

/**
 * Removes unusable and repeated routines and sorts the rest by number. bValid stays true while anybody has a day.
 * Warnings holds one entry for each routine left out. Nobody has a day by a clock whose day is not 24 hours long.
 */
MURIMCORE_API FMurimConfigValidationResult ValidateRoutines(TArray<FMurimResidentRoutine>& InOutRoutines,
                                                            const FMurimClockConfig& Clock);
} // namespace MurimResidentRoutineValidator
