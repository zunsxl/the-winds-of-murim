#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimLean.h"
#include "Hero/MurimHeroAnimPoser.h"
#include "Hero/MurimHeroAnimReport.h"
#include "Hero/MurimHeroFeet.h"
#include "Hero/MurimHeroGiveWay.h"
#include "MurimHeroTypes.h"

/** What the engine knows about the hero this frame. */
struct FMurimHeroFrame
{
	FMurimHeroMotion Motion;
	FTransform ComponentToWorld;
	FVector WindCmPerSec2 = FVector::ZeroVector;
	double Dt = 0.0;
	double OpenAheadCm = 0.0; // Clear corridor verified ahead by movement, or 0 if unknown
	bool bSnap = false;
	bool bHop = false; // Hopping off a piece of furniture
};

/**
 * The whole pose pipeline without the engine around it: Update on the game thread, then Evaluate on a worker.
 * The anim instance and the tests both run exactly this.
 */
class FMurimHeroAnimCore
{
public:
	/** Takes the skeleton and measures every clip marked as loaded in Clips. */
	void Prepare(const FMurimHeroRig& InRig, FMurimHeroClipSet::FSampler Sampler);
	void Update(const FMurimHeroFrame& Frame, const IMurimHeroFloor& Floor);
	void Evaluate(FMurimHeroClipSet::FSampler Sampler)
	{
		Poser.Evaluate(Clips, Input, Sampler);
	}

	const FMurimHeroPoser& GetPoser() const
	{
		return Poser;
	}
	const FMurimHeroPoseInput& GetInput() const
	{
		return Input;
	}
	const FMurimHeroPoseResult& GetResult() const
	{
		return Poser.GetResult();
	}

	/** The foot as it came out of the last pose, without the floor. */
	FMurimHeroFootReport ReportFoot(int32 Side) const;
	/** Adds the floor under the sole. This is the only part that costs a trace. */
	static void FindFloor(const IMurimHeroFloor& Floor, FMurimHeroFootReport& InOutReport);

	FMurimHeroClipSet Clips;

private:
	FMurimHeroAnimDirector Director;
	FMurimHeroLean Lean;
	FMurimHeroGiveWay GiveWay;
	FMurimHeroFeet Feet;
	FMurimHeroPoser Poser;
	FMurimHeroPoseInput Input;
	/** The way she faces, without a jump when the movement model changes its mind in one step. */
	double SteadyFacing(double FacingYawDeg, double Dt);
	void ReadPlace(const FMurimHeroFrame& Frame);
	FMurimHeroStance StanceNow(double FacingYawDeg) const;
	void WatchSlowing(const FMurimHeroMotion& Motion, bool bWalksOn, FMurimHeroFeetInput& Ground);
	FMurimHeroFeetInput ForFeet(const FMurimHeroMotion& Motion, double LeadDeg);

	FVector LastRootCm = FVector::ZeroVector;
	double RiseCmPerSec = 0.0; // Of the ground under her, evened out over the steps of a flight
	double LastFacingDeg = 0.0;
	double LastLeadDeg = 0.0;
	double LastSpeed = 0.0;
	double SlowsFrom = 0.0;
	double SlowsSec = -1.0;
	double FacingCarryDeg = 0.0;
	double FacingCarrySpeed = 0.0;
	bool bFresh = true;
};
