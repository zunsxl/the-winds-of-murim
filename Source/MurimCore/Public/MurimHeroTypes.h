#pragma once

#include "MurimCoreTypes.h"

/**
 * Shared contracts for the playable hero (v0.3.0). Distances are centimetres, times are seconds, angles are degrees.
 * Starting values come from docs/movement-baseline.md and docs/camera-baseline.md and are trials (DEC-167).
 */

/** What the player is asking the legs to do. Stairs keep the gait and change the stride. */
enum class EMurimHeroGait : uint8
{
	Idle = 0,
	Walk = 1,
	Jog = 2,
	Sprint = 3
};

/** The movement phase the animation has to show. Exactly one is active. */
enum class EMurimHeroPhase : uint8
{
	Idle = 0,
	Start = 1,  // from rest to the set speed
	Steady = 2, // holding a gait, turning or easing between gaits
	Stop = 3,   // to rest, every step planted
	Pivot = 4,  // plant and drive the other way
	Rise = 5,
	Fall = 6,
	Land = 7 // knees take the weight. Never locks the controls
};

/** Movement tunables matching Content/Data/HeroMovement.json. */
struct MURIMCORE_API FMurimHeroMovementConfig
{
	int32 SchemaVersion = 1;

	double HeroHeightCm = 168.0;
	double CapsuleRadiusCm = 34.0; // The body may be no wider than 80 cm
	double CapsuleHalfHeightCm = 90.0;

	double WalkSpeedCmPerSec = 140.0;
	double JogSpeedCmPerSec = 380.0;
	double SprintSpeedCmPerSec = 590.0;
	double WalkStepsPerSec = 1.9;
	double JogStepsPerSec = 3.3;
	double SprintStepsPerSec = 3.75;

	double WalkStartSec = 0.20;
	double JogStartSec = 0.25;
	double SprintStartSec = 0.38;
	double WalkStopSec = 0.18;
	double JogStopSec = 0.20;
	double SprintStopSec = 0.25;
	double GaitChangeSec = 0.30; // The baseline allows 0.2 to 0.4

	double PivotMinAngleDeg = 120.0; // A larger change of direction plants and drives the other way
	double SprintReverseSec = 0.65;
	double WalkTurnDegPerSec = 260.0; // Half a turn in two or three steps
	double JogTurnDegPerSec = 580.0;
	double SprintTurnDegPerSec = 400.0;
	double TorsoLeadSec = 0.077; // How far the torso runs ahead of the legs in a turn, and how soon
	double TorsoLeadMaxDeg = 24.0;

	double MaxStepHeightCm = 45.0;
	double MaxWalkableSlopeDeg = 48.0;

	double JumpHeightCm = 55.0;
	double JumpAirTimeSec = 0.67;
	double JumpBufferSec = 0.15; // Accept a press this long before landing
	double JumpCoyoteSec = 0.10; // and this long after leaving an edge
	double AirControlCmPerSec2 = 500.0;
	double LandSec = 0.16;

	double StairWalkTreadsPerStep = 1.0;
	double StairJogTreadsPerStep = 2.0;
	double StairSprintTreadsPerStep = 3.0;
	double StairWalkStepsPerSec = 2.0;
	double StairJogStepsPerSec = 3.0;
	double StairSprintStepsPerSec = 3.75;
	double StairMinRiseCm = 8.0;
	double StairMaxRiseCm = 20.0;
	double StairMinTreadCm = 20.0;
	double StairMaxTreadCm = 60.0;

	double DoorReachCm = 350.0; // Traced from the hero, not the lens

	/** Where a new session begins: feet on the ground, facing this way. */
	FMurimVec3 StartFeetCm{-17700.0, -3400.0, 200.0};
	double StartYawDeg = -26.0;
};

/** One situation from the framing table in docs/camera-baseline.md. */
struct MURIMCORE_API FMurimHeroCameraFraming
{
	double DistanceCm = 350.0;     // Level, from the lens to the hero's upright axis along the view
	double SideOffsetCm = 75.0;    // The camera sits this far to the hero's right
	double FollowHeightCm = 140.0; // Follow point above the feet
	double RestPitchDeg = -3.0;
};

/** Shoulder camera tunables matching Content/Data/HeroCamera.json. */
struct MURIMCORE_API FMurimHeroCameraConfig
{
	int32 SchemaVersion = 1;

	double FovDeg = 75.0; // Horizontal at 16:9. Other screens keep the vertical angle
	double MinFovDeg = 65.0;
	double MaxFovDeg = 95.0;
	double MinPitchDeg = -70.0;
	double MaxPitchDeg = 50.0;
	double MouseDegPerCount = 0.14;

	FMurimHeroCameraFraming Explore{350.0, 75.0, 140.0, -3.0};
	FMurimHeroCameraFraming Sprint{400.0, 75.0, 140.0, -3.0};
	FMurimHeroCameraFraming Room{250.0, 35.0, 140.0, -3.0};

	double MaxTrailCm = 100.0;
	double MaxDistanceCm = 600.0; // Lens to hero, trailing included
	double MinDistanceScale = 0.85;
	double MaxDistanceScale = 1.25;
	double DistanceChangeSec = 0.70;      // The baseline allows 0.6 to 0.8
	double DistanceReverseWaitSec = 0.50; // Stops the view pumping when the hero stops and starts

	double ProbeRadiusCm = 18.0; // The baseline allows 17 to 20
	double ClearWaitSec = 0.20;
	double ReturnSec = 0.40;
	double CloseDistanceCm = 150.0; // Below this, raise the follow point and centre the hero
	double CloseFollowHeightCm = 158.0;
	double FadeStartCm = 100.0; // The hero starts to fade as the lens comes this close
	double FadeEndCm = 45.0;

	double FollowLateralLagSec = 0.05; // Smooths the follow point only. Never the lens or its rotation
	double FollowVerticalLagSec = 0.15;
	double RecenterWaitSec = 1.5;
	double RecenterDegPerSec = 45.0;
	double ShoulderSwapSec = 0.45;
};

/** One frame of player intent, already in world terms. */
struct MURIMCORE_API FMurimHeroIntent
{
	/** Wanted ground direction, camera relative input resolved to the world. Length 0 or 1. */
	FMurimVec2 MoveDir;
	bool bSprint = false; // Hold or toggle is resolved before this
	bool bWalk = false;   // The Alt toggle. It survives doors, stairs and jumps
	bool bJumpPressed = false;
};

/** What the engine found under the hero, passed to the model each step. */
struct MURIMCORE_API FMurimHeroGround
{
	bool bGrounded = true;
	bool bStairs = false;
	double TreadDepthCm = 0.0;  // Along the direction of travel. 0 when not on stairs
	double RiseCm = 0.0;        // Per tread. Positive when the hero is going up
	double WallAheadCm = 1.0e6; // Free way to a wall met square on, the way she wants to go or else the way she goes
};

/** The authoritative motion of the hero after a step. Animation, camera and tests read this and nothing else. */
struct MURIMCORE_API FMurimHeroMotion
{
	EMurimHeroGait Gait = EMurimHeroGait::Idle;
	EMurimHeroPhase Phase = EMurimHeroPhase::Idle;
	double PhaseTimeSec = 0.0;
	double PhaseAlpha = 0.0; // 0 to 1 through Start, Stop, Pivot and Land
	bool bRoundingPlant = false; // This pivot has reached the part where the hips swing around the support.
	double BrakeLeftSec = 0.0; // Time to zero speed, including the braking part of a pivot

	FMurimVec2 VelocityCmPerSec; // Ground plane
	double SpeedCmPerSec = 0.0;
	double VerticalCmPerSec = 0.0;
	double FacingYawDeg = 0.0; // Pelvis and legs
	double TorsoYawDeg = 0.0;  // World yaw. Leads FacingYawDeg into a turn
	double TurnLeftDeg = 0.0;  // From FacingYawDeg to the way the player wants, as she goes round. 0 without a wish
	double PivotFromYawDeg = 0.0;
	double PivotTurnSign = 0.0; // +1 for right, -1 for left, 0 outside a pivot. The torso may still be unwinding.

	/** 0 to 1 over a full stride, which is two steps. The left foot strikes at 0, the right at 0.5. Driven by distance.
	 */
	double Stride01 = 0.0;
	double StepsPerSec = 0.0;
	double StepLengthCm = 0.0;
	bool bPlantLeft = true; // The braking or pivot foot during Stop and Pivot

	bool bGrounded = true;
	bool bStairs = false;
	double TreadDepthCm = 0.0;
	double RiseCm = 0.0;
	double TreadsPerStep = 0.0;
	double AirTimeSec = 0.0;
	double LandSpeedCmPerSec = 0.0; // Downward speed at the last landing
	bool bWalkToggled = false;
	bool bJumpStarted = false; // True on the one step that leaves the ground
	bool bBrakes = false;      // On her way to rest, also while Phase still says Land
};
