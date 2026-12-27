#pragma once

#include "CoreMinimal.h"
#include <limits>

/**
 * One foot after the last pose, for telemetry and tests. It keeps what the clips ask for apart from what the solver
 * managed, so that a check over bScorePlanted still sees a foot that has lost its hold.
 */
struct FMurimHeroFootReport
{
	FVector SoleCm = FVector::ZeroVector; // World, read back from the finished foot bone as in GetFootContact
	bool bScorePlanted = false;           // The clip and the stride want this foot on the ground now
	bool bHeld = false;                   // It is fully held in place, as GetFootContact returns
	bool bOutOfReach = false;             // It should be held and the leg could not reach that far
	/** Height of the ground under the sole, from the floor the solver uses. NaN when there is none within 40 cm. */
	double FloorZCm = std::numeric_limits<double>::quiet_NaN();
};
