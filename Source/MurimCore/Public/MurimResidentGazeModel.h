#pragma once

#include "MurimResidentTypes.h"
#include "MurimRng.h"

/** Which way an eye points against the head: degrees to the person's own right and up. */
struct MURIMCORE_API FMurimResidentEyeAngles
{
	double YawDeg = 0.0;
	double PitchDeg = 0.0;
};

struct MURIMCORE_API FMurimResidentEyePair
{
	FMurimResidentEyeAngles Left;
	FMurimResidentEyeAngles Right;
};

/** Weights of the four look shapes of one eye. */
struct MURIMCORE_API FMurimResidentLookWeights
{
	double In = 0.0;
	double Out = 0.0;
	double Up = 0.0;
	double Down = 0.0;
};

/** A head in any space that keeps lengths: its axes and where its eyes are. */
struct MURIMCORE_API FMurimResidentHeadFrame
{
	FMurimVec3 Forward{1.0, 0.0, 0.0};
	FMurimVec3 Right{0.0, 1.0, 0.0};
	FMurimVec3 Up{0.0, 0.0, 1.0};
	FMurimVec3 LeftEyeCm{0.0, -3.2, 0.0};
	FMurimVec3 RightEyeCm{0.0, 3.2, 0.0};
};

/** One moment as the person has it, in body space seen from the point between the eyes. */
struct MURIMCORE_API FMurimResidentGazeInput
{
	double StanceYawDeg = 0.0; // Where the clip alone points the head
	double StancePitchDeg = 0.0;
	bool bHasTarget = false;
	double TargetYawDeg = 0.0;
	double TargetPitchDeg = 0.0;
	double TargetCm = 300.0;
};

struct MURIMCORE_API FMurimResidentGazePose
{
	double HeadYawDeg = 0.0; // Added to the stance
	double HeadPitchDeg = 0.0;
	double LookYawDeg = 0.0; // Body space, where the eyes want to point
	double LookPitchDeg = 0.0;
	double FocusCm = 300.0;
	FMurimResidentEyePair Eyes; // For a head that carries them exactly at the point between the eyes
	double Blink = 0.0;         // 0 open, 1 shut
	bool bFollowsTarget = false;
};

/** Geometry shared by the model and the drawn head. */
namespace MurimResidentEyes
{
	inline constexpr double NearestFocusCm = 40.0; // Closer than this, eyes would cross

	/** 1 at the edge of what both eyes can reach from this head, less inside. */
	MURIMCORE_API double ShareOfReach(const FMurimResidentHeadFrame& Head, const FMurimResidentLookLimits& Limits,
	                                  const FMurimVec3& PlaceCm);
	/**
	 * Points both eyes at one place. It is brought within reach first: no closer than NearestFocusCm and no further
	 * aside than both eyes can go. So they meet at one point at the edge of their range as well.
	 */
	MURIMCORE_API FMurimResidentEyePair Aim(const FMurimResidentHeadFrame& Head, const FMurimResidentLookLimits& Limits,
	                                        const FMurimVec3& PlaceCm);
	/** The shapes move points along straight lines. These weights leave the iris at exactly this angle. */
	MURIMCORE_API FMurimResidentLookWeights WeightsFor(const FMurimResidentEyeAngles& Angles, bool bLeft,
	                                                   const FMurimResidentLookLimits& Limits);
	/**
	 * Weight of the blink shape. The delivered shapes stop a hair short on some people, so a shut lid goes a little
	 * past them. Up to 0.7 the weight is the blink itself.
	 */
	MURIMCORE_API double LidWeight(double Blink);
	/** The angle that a set of weights gives. The inverse of WeightsFor. */
	MURIMCORE_API FMurimResidentEyeAngles AnglesOf(const FMurimResidentLookWeights& Weights, bool bLeft,
	                                               const FMurimResidentLookLimits& Limits);
}

/**
 * Lids, eyes and head of one standing person (v0.4.0). The eyes jump, the head follows a moment later on a damped
 * spring, and the eyes turn back as it arrives. Deterministic from the seed, and the same at 30, 60 and 120 fps.
 */
class MURIMCORE_API FMurimResidentGazeModel
{
public:
	static constexpr double MostHeadYawDeg = 50.0;
	static constexpr double MostHeadPitchDeg = 20.0;
	static constexpr double MostHeadDegPerSec = 180.0;

	explicit FMurimResidentGazeModel(uint64 Seed = 1, const FMurimResidentLookLimits& InLimits = {});

	/** Starts this person's life again. */
	void Reset(uint64 Seed, const FMurimResidentLookLimits& InLimits);
	/** A step of zero, or one that is no number, holds everything. */
	const FMurimResidentGazePose& Step(double DeltaSeconds, const FMurimResidentGazeInput& Input);
	/**
	 * Whether eyes and head together arrive at this target once they have settled, with a little to spare. Whoever
	 * already looks lets go a little later. Ask this before choosing somebody to look.
	 */
	bool CanReach(const FMurimResidentGazeInput& Input) const;
	/** The settled face for one look and one lid, for captures. The person's own life does not move on. */
	FMurimResidentGazePose Hold(const FMurimResidentGazeInput& Input, double Blink) const;

	const FMurimResidentGazePose& GetPose() const
	{
		return Pose;
	}
	const FMurimResidentLookLimits& GetLimits() const
	{
		return Limits;
	}

private:
	struct FDirection
	{
		double Yaw = 0.0;
		double Pitch = 0.0;
	};
	/** One axis of the head. */
	struct FSpring
	{
		double At = 0.0;
		double Speed = 0.0;
		/** GoalSpeed is how fast the goal itself moves, so that the head goes along with somebody who passes. */
		void Step(double Goal, double GoalSpeed, double PerSec, double Dt);
	};

	double Between(FMurimRng& Rng, double Least, double Most) const;
	/** Where the head goes for a look this far from the stance. */
	FDirection HeadFor(const FDirection& Away) const;
	FMurimResidentHeadFrame HeadFrameFor(const FMurimResidentGazeInput& Input, const FMurimResidentGazePose& At) const;
	FMurimResidentEyePair EyesFor(const FMurimResidentGazeInput& Input, const FMurimResidentGazePose& At) const;

	/** bNewPlace says that the target is somewhere else altogether and has not moved there. */
	void StepOnce(double Dt, const FMurimResidentGazeInput& Input, bool bNewPlace);
	void StepBlink(double Dt);
	/** True when the eyes turn to something new. */
	bool StepGlances(double Dt, const FMurimResidentGazeInput& Input);
	void StepEyes(double Dt, const FDirection& Goal, bool bNewPlace);
	void StepHead(double Dt, const FMurimResidentGazeInput& Input, const FDirection& Goal);

	FMurimResidentLookLimits Limits;
	FMurimRng BlinkRng;
	FMurimRng GlanceRng;
	FMurimResidentGazePose Pose;

	// What makes this person this person
	double BlinkEverySec = 4.0;
	double HeadShare = 0.75;
	double HeadPerSec = 7.0;

	double ToBlinkSec = 1.0;
	double BlinkSec = -1.0; // Since the lids began to move. Negative between blinks
	double CloseSec = 0.08;
	double OpenSec = 0.16;
	bool bShutShown = false;

	FDirection Glance; // Away from the stance
	double GlanceLeftSec = 0.0;
	bool bGlancing = false;

	FDirection JumpFrom;
	double JumpSec = -1.0; // Negative while the eyes hold or follow
	double JumpWholeSec = 0.0;

	FSpring HeadYaw;
	FSpring HeadPitch;
	FDirection HeadGoal;
	double HeadWaitSec = 0.0;
	bool bHeadFollows = false; // HeadGoal has been read before, so its change is a speed
	FMurimResidentGazeInput LastInput;
	bool bStarted = false;
};
