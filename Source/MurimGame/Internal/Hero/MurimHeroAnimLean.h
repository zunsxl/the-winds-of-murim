#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimClips.h"
#include "MurimHeroTypes.h"

struct FMurimHeroScore;

/** What her trunk and arms add to the clips just now, for the way she moves and for a wall. Mostly all zero. */
struct FMurimHeroLeanNow
{
	double SideDeg = 0.0;    // Of the trunk into a curve. Positive to her right
	double ArmsDeg = 0.0;    // The same for the arms, which follow the trunk
	double PivotLagDeg = 0.0; // The arms trail the ribs as she turns on a planted foot
	double ForwardDeg = 0.0; // Of the trunk as she changes pace. Negative while she slows down
	double HipsBackCm = 0.0; // Out of the way of a wall
	double ArmBackDeg[2] = {0.0, 0.0};
	double ElbowDeg[2] = {}; // Extra fold in a running turn
	double HandDeg[2] = {};  // How far the palm has followed that fold, measured from the same starting pose

	bool IsNone() const
	{
		return SideDeg == 0.0 && ArmsDeg == 0.0 && PivotLagDeg == 0.0 && ForwardDeg == 0.0 && ArmBackDeg[0] == 0.0 &&
		       ArmBackDeg[1] == 0.0 && ElbowDeg[0] == 0.0 && ElbowDeg[1] == 0.0 && HandDeg[0] == 0.0 &&
		       HandDeg[1] == 0.0;
	}
};

/** Reads the lean off the motion. No clip can hold it, because it depends on what the player asks for. Game thread. */
class MURIMGAME_API FMurimHeroLean
{
public:
	void Reset()
	{
		*this = FMurimHeroLean{};
	}
	const FMurimHeroLeanNow& Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
	                              const FMurimHeroScore& Score, double Dt);

private:
	double WantedSideDeg(const FMurimHeroMotion& Motion, double Dt) const;
	double WantedOutOfCornerDeg(const FMurimHeroMotion& Motion, const FMurimHeroScore& Score, double Dt);
	double WantedForwardDeg(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
	                        const FMurimHeroScore& Score, double Dt);

	FMurimHeroLeanNow Now;
	double SideSpeed = 0.0;
	double ArmsSpeed = 0.0;
	double PivotLagSpeed = 0.0;
	double ElbowSpeed[2] = {};
	double HandSpeed[2] = {};
	double ForwardSpeed = 0.0;
	double LastWayDeg = 0.0; // Which way the body went
	double LastCmPerSec = 0.0;
	double PaceSec = 1.0e6;   // Since the pace began to change
	double CornerDeg = 0.0;   // Turned so far without a break, positive to her right
	double CornerSec = 1.0e6; // Since that became a corner
	EMurimHeroGait LastGait = EMurimHeroGait::Idle;
	bool bByLoop = false; // The loops played one step ago, or the clips of a flight
	bool bOnTreads = false;
	bool bKnown = false;
};
