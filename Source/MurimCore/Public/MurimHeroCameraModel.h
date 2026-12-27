#pragma once

#include "MurimHeroTypes.h"

/** Player choices that change the shoulder camera. */
struct MURIMCORE_API FMurimHeroCameraOptions
{
	double FovDeg = 75.0;
	double DistanceScale = 1.0;
	double Sensitivity = 1.0;
	bool bInvertLookY = false;
	bool bRecenter = false; // Off by default with a mouse
	bool bLeftShoulder = false;
	bool bMotionBlur = true; // Applied by MurimGame. The model ignores it
};

/** Room around the hero, measured by MurimGame before the model proposes a pose. */
struct MURIMCORE_API FMurimHeroCameraSpace
{
	bool bIndoors = false;
	double SideRoomCm = 1000.0;  // Clear distance beside the hero on the shoulder in use, probe included
	double ClutterNudgeCm = 0.0; // The move that frees a lens at rest in a post. Positive is away from the hero
	double StairDescent = 0.0;   // 0 to 1 while the hero walks down a flight that rises behind them
	double StairTan = 0.60;      // How steeply it rises straight behind the view, height over length
	double StairLiftCm = 0.0;    // And how much higher it already is beside the hero, at the lens's offset
};

struct MURIMCORE_API FMurimHeroCameraInput
{
	FMurimVec3 FeetCm;
	FMurimHeroMotion Motion;
	FMurimHeroCameraSpace Space;
	double MouseDeltaXCounts = 0.0;
	double MouseDeltaYCounts = 0.0; // Screen down is positive, as in the ghost camera
	bool bSwapShoulder = false;
};

struct MURIMCORE_API FMurimHeroCameraPose
{
	FMurimVec3 FollowPointCm; // On the hero's upright axis
	FMurimVec3 PivotCm;       // The follow point moved sideways. The sweep to the lens starts at the follow point
	FMurimVec3 LensCm;
	double YawDeg = 0.0;
	double PitchDeg = -3.0;
	double FovDeg = 75.0;
	/** Level distance to the hero's axis with the view at its resting tilt, after walls. Trailing comes on top. */
	double DistanceCm = 350.0;
	double WantedDistanceCm = 350.0; // The same before walls
	double SideOffsetCm = 75.0;      // Signed. Positive puts the lens to the hero's right
	FMurimVec3 UsualFollowCm; // The same view neither raised nor centred. Ask the world about it while AsksUsualView
	FMurimVec3 UsualLensCm;
	FMurimVec3 WallLensCm; // Where walls alone leave the lens, before NudgeCm. Sweep along the way to this one
	double NudgeCm = 0.0;  // Out of clutter, on the line from the follow point. Positive is away from the hero
	double HeroOpacity = 1.0;
	bool bPulledIn = false;
	bool bAutoTurning = false;
};

/** Pure shoulder camera: proposes a pose, is told how far the world allowed, and eases back out (v0.3.0). */
class MURIMCORE_API FMurimHeroCameraModel
{
public:
	/** The farthest that a lens at rest moves out of clutter. Longer moves would push the view. */
	static constexpr double MostNudgeCm = 40.0;

	explicit FMurimHeroCameraModel(const FMurimHeroCameraConfig& InConfig = FMurimHeroCameraConfig{});

	void Configure(const FMurimHeroCameraConfig& InConfig);
	void SetOptions(const FMurimHeroCameraOptions& InOptions);
	/** Cuts to the resting view behind the hero. Only for the start of a session, a recovery or a test. */
	void Snap(const FMurimVec3& FeetCm, double YawDeg);

	const FMurimHeroCameraPose& Step(double DeltaSeconds, const FMurimHeroCameraInput& Input);
	/**
	 * The clear distance from FollowPointCm toward the WallLensCm that Step proposed, for the centre of the probe. It
	 * may go on past that place, which is the room for a move away from the hero. Pulls in at once and eases back out.
	 * Call it after every Step. Until then the pose is the proposal.
	 *
	 * UsualClearCm is the same from UsualFollowCm toward UsualLensCm. Pass a negative value only when AsksUsualView is
	 * false.
	 */
	const FMurimHeroCameraPose& CommitResolved(double ClearDistanceCm, double UsualClearCm);
	/** True after a Step that shows the raised or centred view of close quarters. */
	bool AsksUsualView() const
	{
		return Raise > 0.0;
	}

	/** How far back the flight behind the hero lets the view be, by its slope, its lift and the tilt of the view. */
	double StairDistance(const FMurimHeroCameraSpace& Space) const;

	const FMurimHeroCameraPose& GetPose() const
	{
		return Pose;
	}
	const FMurimHeroCameraConfig& GetConfig() const
	{
		return Config;
	}
	const FMurimHeroCameraOptions& GetOptions() const
	{
		return Options;
	}

private:
	void ApplyLook(const FMurimHeroCameraInput& Input);
	void SubStep(double StepSec, const FMurimVec3& VelocityCmPerSec);
	void MatchVelocity(double DeltaSec, const FMurimVec3& VelocityCmPerSec);
	void StepClimb(double StepSec, double VerticalCmPerSec);
	void StepStairs(double StepSec);
	void StepFollow(double StepSec, const FMurimVec3& VelocityCmPerSec);
	void StepRecenter(double StepSec, const FMurimHeroCameraInput& Input);
	void StepShoulder(double StepSec);
	void StepCloseness(double StepSec);
	void StepRaise(double StepSec);
	void JudgeUsualView(double SweptCm, double UsualClearCm);
	void StepSideOffset(double StepSec, double FittingCm);
	void StepDistance(double StepSec, double TargetCm);
	void StepNudge(double StepSec, double TargetCm);
	void EaseReachOut(double ClearCm);
	void SettleAt(const FMurimHeroCameraSpace& Space);
	void ProposePose();
	void ResolvePose(double Used);
	void LimitNudge(double ClearCm);

	const FMurimHeroCameraFraming& ChooseFraming(const FMurimHeroCameraSpace& Space) const;
	double WantedDistance(const FMurimHeroCameraSpace& Space) const;
	double FittingOffset(const FMurimHeroCameraSpace& Space) const;
	double BoomFor(double SideCm) const;
	FMurimVec3 LensFrom(double SideCm) const;
	double ClosenessAt(double DistanceCm) const;
	double OpacityAt(const FMurimVec3& LensCm) const;

	FMurimHeroCameraConfig Config;
	FMurimHeroCameraOptions Options;
	FMurimHeroCameraPose Pose;

	bool bPlaced = false; // The feet are known
	bool bSettle = true;  // The next step takes its framing at once instead of easing into it
	FMurimVec3 FeetCm;
	FMurimHeroCameraInput Before;     // As the last frame left it. It holds until this frame's input arrives
	FMurimVec3 LagCm;                 // Follow point minus its place on the hero
	FMurimVec2 SteadyVelCmPerSec;     // The part of the hero's velocity that the follow point already matches
	double SteadyClimbCmPerSec = 0.0; // The same for her way up or down
	double LastDeltaSec = 0.0;

	double SinceLookSec = 0.0;
	double AutoTurnDegPerSec = 0.0;

	double DistanceNowCm = 350.0;
	double DistanceFromCm = 350.0;
	double DistanceToCm = 350.0;
	double DistanceElapsedSec = 1e6;
	double PendingDistanceCm = 350.0;
	double PendingSec = 0.0;
	bool bSprinting = false;
	bool bWentOut = false;      // The way the last change went
	bool bHoldDistance = false; // Stopped part way, waiting to turn round

	double OffsetNowCm = 75.0;
	double ShoulderNow = 1.0; // 1 right, -1 left
	double ShoulderFrom = 1.0;
	double ShoulderElapsedSec = 1e6;
	bool bShoulderLeft = false; // Where the shoulder is heading

	double NudgeNowCm = 0.0;
	double NudgeFromCm = 0.0;
	double NudgeToCm = 0.0;
	double NudgeWantedCm = 0.0;
	double NudgeWaitSec = 0.0;
	double NudgeElapsedSec = 1e6;
	double MostReachCm = 600.0;

	double Closeness = 0.0;      // 0 to 1 as the lens comes nearer than CloseDistanceCm
	double Raise = 0.0;          // The part of it that lifts the view. Never less than Closeness
	double UsualCloseness = 0.0; // What the usual view would need here, by the last look
	double KeptCloseness = 0.0;  // What the way back out still needs
	bool bUsualSeesAsFar = false;
	double UsualFreeSec = 0.0; // For how long the usual view has needed less than is shown
	double StairBlend = 0.0;   // Lifts the view behind a descent
	double StairClose = 0.0;   // and brings it nearer. It starts and ends more softly
	double StairCm = 350.0;    // How far the flight behind her lets the view be
	double StairTakenCm = 0.0; // By how much it is nearer for that now

	FMurimVec3 ToWantedLensCm;  // From the follow point
	double FullReachCm = 350.0; // Follow point to the wanted lens
	double UsualReachCm = 350.0;
	double ReachCm = 350.0; // and how much of it is in use
	double ReachFromCm = 350.0;
	double SinceClearSec = -1.0; // Negative while the view is blocked
	bool bHeld = false;          // Something is, or was just now, in the way
};
