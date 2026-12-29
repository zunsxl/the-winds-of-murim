#pragma once

#include "MurimCultivationTypes.h"

/** What a saved state must satisfy (rule 21 of the paths spec and rule 34 of the methods spec). */
namespace MurimCultivationStateRules
{
constexpr double SameShare = 1.0e-9; // Closer than this share of the whole is the same, however time was divided
constexpr double FullScale = 100.0;  // Of stagnation and of the Dao Heart

bool CouldComeFromPlay(const FMurimCultivationState& State);

/** The grade that follows from where a method starts and what it has absorbed. */
EMurimMethodGrade GetGrade(EMurimCultivationMethod Method, const FMurimKnownMethod& Known);
} // namespace MurimCultivationStateRules
