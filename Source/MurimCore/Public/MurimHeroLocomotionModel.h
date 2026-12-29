#pragma once

#include "MurimHeroTypes.h"

/**
 * Pure movement of the hero on foot: speeds, starts, stops, pivots, stairs, jump timing and stride (v0.3.0).
 * It proposes a velocity. MurimGame sweeps the body through the world and commits what really happened.
 * Results do not depend on the frame rate.
 *
 * Order each frame: Step, move the body by GetStepVelocity for the whole step, CommitResolved.
 * Motion.Gait names the gait being left during a stop and is Idle at rest. During Stop and Pivot, bPlantLeft names the
 * foot whose strike ends the braking, and Stride01 arrives at that strike (0 left, 0.5 right) as the speed reaches
 * zero. A step that had hardly begun may take a moment longer. Facing never turns faster than 1200 degrees a second.
 */
class MURIMCORE_API FMurimHeroLocomotionModel
{
public:
	explicit FMurimHeroLocomotionModel(const FMurimHeroMovementConfig& InConfig = FMurimHeroMovementConfig{});

	void Configure(const FMurimHeroMovementConfig& InConfig);
	/** Stands the hero still, facing this way, and forgets held or buffered input. The walk toggle is kept. */
	void Reset(double FacingYawDeg);

	/**
	 * GoesOnCm is the free way in the direction she already moves, which is another one than that of Ground.WallAheadCm
	 * while she runs along a wall and the key points at it. Below zero it is not known, and WallAheadCm stands for it.
	 */
	const FMurimHeroMotion& Step(double DeltaSeconds, const FMurimHeroIntent& Intent, const FMurimHeroGround& Ground,
	                             double GoesOnCm = -1.0);
	/** Reports the velocity the world allowed, so the stride follows ground really covered. */
	void CommitResolved(const FMurimVec2& VelocityCmPerSec, double VerticalCmPerSec, double DeltaSeconds);

	/**
	 * After CommitResolved, when that move ended on the ground. The motion then says so in the same frame. Without it
	 * the next Step finds out, with the same path and the same jump windows.
	 */
	void CommitLanding();

	const FMurimHeroMotion& GetMotion() const
	{
		return Motion;
	}
	const FMurimHeroMovementConfig& GetConfig() const
	{
		return Config;
	}

	/** Mean ground velocity over the last step. Motion.VelocityCmPerSec is the velocity at its end. */
	const FMurimVec2& GetStepVelocity() const
	{
		return StepVelocity;
	}
	/** Upward speed that leaves the ground, and the gravity that goes with it, for the configured height and air time.
	 */
	double GetJumpSpeedCmPerSec() const;
	double GetGravityCmPerSec2() const;
	/** Set speed of a gait on the ground the hero is on now. */
	double GetSetSpeedCmPerSec(EMurimHeroGait Gait) const;

private:
	enum class EDrive : uint8
	{
		Rest,
		Start,
		Steady,
		Stop,
		Pivot,
		Air
	};

	/** Speed over time from one value to another, then held. Its distance has a closed form. */
	struct FRamp
	{
		double From = 0.0;
		double To = 0.0;
		double DurationSec = 0.0;
		double ElapsedSec = 0.0;
		bool bEased = false;

		double SpeedAt(double TimeSec) const;
		double DistanceTo(double TimeSec) const;
		double GetSpeed() const
		{
			return SpeedAt(ElapsedSec);
		}
		double GetRemainingSec() const
		{
			return ElapsedSec < DurationSec ? DurationSec - ElapsedSec : 0.0;
		}
	};

	struct FPivot
	{
		double FromYawDeg = 0.0;
		double AimYawDeg = 0.0;
		double TurnSign = 1.0;
		double HipRateDegPerSec = 0.0;
		double TurnedDeg = 0.0; // Signed travel from FromYawDeg, including any wrap at 180
		double BrakeSec = 0.0;
		double HoldSec = 0.0;
		double DriveSec = 0.0;
		double TimeSec = 0.0;
		bool bDriving = false;
	};

	void ReadIntent(const FMurimHeroIntent& Intent);
	void ReadStairs(const FMurimHeroGround& Ground, double DeltaSeconds);
	void ReadContact(bool bGrounded);
	/** She pulls up in front of a wall with an ordinary stop. She does not run into it and stop there. */
	void ReadWall(double WallAheadCm, double DeltaSeconds);
	double StoppingCm(double DeltaSeconds) const;
	double OffKeyDeg() const;
	double NeedsCm(double NearCm, bool bCameRound, double DeltaSeconds) const;
	bool MayStopForWall() const;
	/** Still this far from facing the wall, she stops first and turns to it afterwards. */
	bool StopsBesideWall(double OffDeg);
	void LeaveGround(bool bJumped);
	void Land();
	void ChooseDriveAfterLanding();
	void TryJump(double DeltaSeconds);

	void DecideDrive();
	bool AreHipsAside() const;
	bool NeedsPivot() const;
	void BeginStart(double TargetSpeed);
	void BeginStop();
	void BeginPivot();
	void BeginPivotDrive();
	void Retarget(double TargetSpeed);
	void AimPivot();
	void SetRamp(double From, double To, double DurationSec, bool bEased);

	void StepGround(double DeltaSeconds);
	double SliceSeconds(double RemainingSec) const;
	bool TurnsAtAWalk() const;
	void EndWalkTurn();
	void StepTurnPace(double DeltaSeconds);
	void Integrate(double DeltaSeconds);
	void FinishSlice();
	void TurnLegs(double DeltaSeconds);
	double PivotGapDeg(double AimYawDeg) const;
	double PivotHipsYaw(double TimeSec) const;
	void StepAir(double DeltaSeconds);
	void StepTorso(double DeltaSeconds);

	void PlanSettle();
	double StrideForDistance(double DistanceCm, double SpeedCmPerSec) const;
	double StepLengthCm(double SpeedCmPerSec) const;
	double FlatSpeed(EMurimHeroGait Gait) const;
	double StartRate(EMurimHeroGait Gait) const;
	double StopSeconds(double SpeedCmPerSec) const;
	double TurnRate(double SpeedCmPerSec) const;
	double TreadsPerStep(EMurimHeroGait Gait) const;

	void Publish(double DeltaSeconds);
	void PublishFeet(bool bAir, double Speed);
	bool IsStanding() const;
	EMurimHeroPhase CurrentPhase() const;
	double CurrentPhaseAlpha() const;
	void CommitGround(double WantedSpeed, double ResolvedSpeed, double DeltaSeconds);
	/** Along a wall she takes the steps of the speed that is left to her, not those of a sprint in slow motion. */
	void StepAlongWall(double WantedSpeed, double ResolvedSpeed, double DeltaSeconds);

	FMurimHeroMovementConfig Config;
	FMurimHeroMotion Motion;
	FMurimVec2 StepVelocity;

	EDrive Drive = EDrive::Rest;
	FRamp Ramp;
	FPivot Pivot;
	double SpeedCmPerSec = 0.0;
	double TravelYawDeg = 0.0; // Where the body goes. The legs face the same way except while pivoting or landing
	double FacingYawDeg = 0.0;
	double TorsoLeadDeg = 0.0;
	double TurnLeftDeg = 0.0;
	double TurnPace = 1.0; // Of the set speed, while she walks round a sharp corner

	bool bWantsMove = false;
	double WantedYawDeg = 0.0;
	EMurimHeroGait WantedGait = EMurimHeroGait::Idle;
	EMurimHeroGait LastGait = EMurimHeroGait::Idle;

	bool bStairs = false;
	double TreadCm = 0.0;
	double StairBlend01 = 0.0;

	double Stride01 = 0.0;
	double StepStride = 0.0; // Stride the proposed distance of this step is worth
	double SettlePerCm = 0.0;
	double SettleStride01 = 0.0;
	bool bSettling = false;
	bool bPlantLeft = true;

	FMurimVec2 AirVelocity;
	double VerticalCmPerSec = 0.0;
	double AirTimeSec = 0.0;
	double LastAirTimeSec = 0.0;
	double TakeOffSpeed = 0.0;
	double LandSpeedCmPerSec = 0.0;
	double LandTimeSec = 1.0e3;
	double JumpPressAgeSec = 1.0e3;
	bool bJumpUsed = false;
	bool bJumpStarted = false;
	bool bLandedInCommit = false;

	FMurimVec2 StepTravelCm;
	double RoomCm = 0.0;       // Free way to the wall ahead of the key. It says when to stop
	double StopRoomCm = 0.0;   // Free way that is left for the stop itself, the way she moves
	double BesideCm = 0.0;     // Within this of a wall beside her she stops before she turns to it
	double StoppedAtCm = 0.0;  // The room when a stop for a wall began
	bool bTurnsIn = false;     // Beside a wall with room enough she comes round to it at speed
	bool bStoodBeside = false; // She stopped for a wall beside her and only comes round to it now
	bool bAtWall = false;      // The key still points at a wall she has stopped for
	bool bFacesWall = false;   // And she has come round to it
	bool bTurnsAtWall = false; // Close to it, and not yet facing it
	double HeldSec = 0.0;
	bool bHeld = false; // Something stands in the way and the hero stands with it
	double RubbedSec = 0.0;
	double RubbedShare = 1.0; // Of the wanted speed, that a wall she slides along has left her for a while
};
