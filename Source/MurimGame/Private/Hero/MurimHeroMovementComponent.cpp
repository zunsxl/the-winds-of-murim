#include "Hero/MurimHeroMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Hero/MurimHeroSurface.h"

namespace
{
constexpr double LookSec = 0.30; // How far ahead the hero reads the way
constexpr double LookMinCm = 45.0;
constexpr double LookMaxCm = 150.0;
constexpr double WallLookSec = 0.15; // Long enough to come round from the steepest angle before she touches it
constexpr double WallLookMinCm = 12.0;
constexpr double GrazeCm = 1.0;      // The look-ahead body is this much slimmer, so that it never starts in contact
constexpr double HeadOnCos = 0.92;   // Within 23 degrees of square a wall stops the hero, and a slide there would too
constexpr double TurnsToCos = 0.951; // Running along it she turns to it only within 18, so no trembling mouse stops her
constexpr double StandsOnCos = 0.68; // Once she stands there the camera may swing further before she goes along it
constexpr double StandsWithinCm = 45.0;
constexpr double EdgeLookSec = 0.22; // Sooner than she would have to pull up
constexpr double EdgeRoomCm = 1.0;
constexpr double EdgeLeastCm = 2.0; // Met less far from her middle it is no edge but a face
constexpr double EdgeMostDeg = 75.0;
constexpr double EdgeBeyondCm = 40.0;
constexpr double FaceCos = 0.985; // The body is round. Where it touches a face it touches it squarely, but not an edge
constexpr double SkimsCos = 0.26; // Within 15 degrees of its face she just goes along a wall
constexpr double AlongCos = 0.39; // A way to the side of a post that is no more than 67 degrees off
constexpr double WallAheadLookCm = 120.0; // Further than she needs to pull up from a sprint
constexpr double WallMaxNormalZ = 0.3;    // The edge of a tread that her body meets from above is no wall
constexpr double NoWallCm = 1.0e6;
constexpr double TurnStepDeg = 10.0;
constexpr double MaxTurnDeg = 90.0;
constexpr double KeptMaxTurnDeg =
    140.0; // The look may swing round while the hero is nearly past. That is no reason to turn back
constexpr double SidewaysDeg = 80.0;
constexpr double NoTurnDeg = 1000.0;
constexpr double JointRingCm = 11.0; // Wider than the joints of the paving
constexpr double PastPieceCm = 40.0; // A way counts as clear when it leads this far beyond the front of the piece
constexpr double BeyondCm = 70.0;    // And it has to go on this far behind the front
constexpr double PocketDeg = 120.0;  // What a dead end costs against the other side
constexpr double KeepSideBonusDeg = 90.0;
constexpr double MinStepPushCm = 1.0; // The engine refuses to step onto an edge it has less than 0.15 cm of
constexpr double KeepSideSec = 0.4;
constexpr double StepOffCm = 60.0; // How far down the hero steps off a piece. Nothing in the city is climbed by it
constexpr float PerchCm = 12.0f;
constexpr double StepOffMaxSec = 0.60; // Walking off takes about 0.3 s. After this it is a hop
constexpr double FarFloorCm = 8.0; // Feet this far above the floor they are said to stand on are held up by something
constexpr double FallStirCm = 4.0; // At the top of a jump the body stays within this for 0.22 s at most
constexpr double FallStuckMaxSec = 0.30;
constexpr double TouchMemorySec = 0.10; // Wedged, the engine reports the contact in some frames only
constexpr double RimSlackCm = 0.1;
constexpr double WedgedSec = 0.12; // The same, touching a piece
constexpr double GlideSec = 0.28;
constexpr double GlideRiseCm = 12.0;
constexpr double ExitStepCm = 15.0;
constexpr double ExitMaxCm = 300.0;
constexpr double ExitDropCm = 400.0;
constexpr double PreferBonusCm = 45.0;
constexpr double KneeToChestCm = 125.0;
constexpr double LevelRoomCm = 55.0;
constexpr double LevelCm = 12.0;
constexpr double UnevenCm = 2.5; // Joints of the paving are within this. Half the height of a kerb is not
constexpr double VisualTauSec = 0.07;
constexpr double MaxVisualOffsetCm = 48.0;
constexpr double MostPastEdgeCm = 1.0; // At rest the middle of the body is no further out over a drop than this
constexpr double InsideEdgeCm = 4.0;   // And this far inside after a step back, where her weight is over her feet
constexpr double EdgeDropCm = 22.0;    // Deeper than any step. Her feet stand on ground down to 20 cm lower
constexpr double EdgeLookDownCm = 70.0;
constexpr double EdgeLookCm = 2.75;
constexpr int32 EdgeAcross = 4; // Looks, 11 cm. The drop is as deep as that within them. No flight or slope is so steep
constexpr int32 EdgeLooks = 13; // To the side of the body, and a little further
constexpr double SameRimCm = 12.0;  // An edge this much higher than the rim that holds her is another one
constexpr double NarrowGapCm = 9.0; // A gap no wider than this between two stones or planks is no drop
constexpr double UnderFeetCm = 4.0; // Ground this near below the feet carries her
constexpr double StepBackBelowCmPerSec = 30.0;
constexpr double StepBackCmPerSec = 35.0; // On average. It starts and ends softly
constexpr double StepBackLeastSec = 0.30;
constexpr int32 MostStepsBack = 2; // The second is for a corner between two edges
constexpr int32 PrimaryEdgeWays = 8;
constexpr double PrimaryEdgeStepDeg = 360.0 / PrimaryEdgeWays;
constexpr double RefineEdgeHalfStepDeg = 0.5 * PrimaryEdgeStepDeg;
constexpr double WalkRoundReuseSec = 0.08;
constexpr double WalkRoundReuseDistSqCm = 15.0 * 15.0;
constexpr double WalkRoundReuseDirDot = 0.9961947; // cos(5 deg)

bool IsObstacle(const UPrimitiveComponent* Component)
{
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Component);
	return Surface == EMurimHeroSurface::Furniture || Surface == EMurimHeroSurface::Foliage;
}

FVector2D RightOf(const FVector2D& Direction)
{
	return FVector2D(-Direction.Y, Direction.X);
}

FVector2D Rotated(const FVector2D& Direction, double AngleDeg)
{
	return Direction.GetRotated(AngleDeg);
}

/** How squarely this way meets the wall, as a cosine. */
double IntoWall(const FVector2D& Way, const FHitResult& Wall)
{
	return -(Way | FVector2D(Wall.Normal).GetSafeNormal());
}
} // namespace

UMurimHeroMovementComponent::UMurimHeroMovementComponent()
{
	bRunPhysicsWithNoController = true;
	bMaintainHorizontalGroundVelocity = true;
	bOrientRotationToMovement = false;
	bUseControllerDesiredRotation = false;
	bEnablePhysicsInteraction = false;
	bCanWalkOffLedges = true;
	AirControl = 0.0f; // The model steers in the air
	FallingLateralFriction = 0.0f;
	PerchRadiusThreshold = PerchCm;
	PerchAdditionalHeight = 0.0f; // A ledge is a ledge from one step down
	Touched.Reserve(64);
	Configure(FMurimHeroMovementConfig{});
}

void UMurimHeroMovementComponent::Configure(const FMurimHeroMovementConfig& InConfig)
{
	Model.Configure(InConfig);
	Stairs.Configure(InConfig);
	MaxStepHeight = static_cast<float>(InConfig.MaxStepHeightCm);
	SetWalkableFloorAngle(static_cast<float>(InConfig.MaxWalkableSlopeDeg));
	// The model has the speeds. All the engine still does with its own is to give a body that rests between two edges a
	// random kick of a quarter of each, which only puts off the hero's own way out.
	MaxWalkSpeed = 0.0f;
	JumpZVelocity = 0.0f;
}

void UMurimHeroMovementComponent::SetIntent(const FMurimHeroIntent& InIntent)
{
	const bool bPressed = Intent.bJumpPressed || InIntent.bJumpPressed;
	Intent = InIntent;
	Intent.bJumpPressed = bPressed;
}

void UMurimHeroMovementComponent::ResetMotion(double FacingYawDeg)
{
	Model.Reset(FacingYawDeg);
	Stairs.Reset();
	Intent.MoveDir = FMurimVec2{};
	Intent.bJumpPressed = false;
	Velocity = FVector::ZeroVector;
	StepVelocity = FVector2D::ZeroVector;
	bAlongWall = bStandsAtWall = bKeepsAlong = false;
	AlongKept = FVector2D::ZeroVector;
	AlongKeptSec = 0.0;
	VisualOffsetCm = ImpactSpeedCmPerSec = SideKeptSec = KeptSide = EdgeKeptSec = EdgeSide = 0.0;
	LastFloorNormal = FVector::UpVector;
	SetOnPiece(false);
	bRescueWanted = false;
	SincePieceSec = 1.0e3;
	FallStuckSec = GlideLeftSec = 0.0;
	StepBack = FStepBack{};
	FrameWallCache = FFrameWallCache{};
	WalkRoundCache = FWalkRoundCache{};
	OpenAheadCm = 0.0;
	bForceNextFloorCheck = true;
	// The body may have been put somewhere else. The floor of the old place is not the one the first step leaves.
	CurrentFloor.Clear();
	if (HasValidData() && IsMovingOnGround())
	{
		FindFloor(UpdatedComponent->GetComponentLocation(), CurrentFloor, false);
		SetBaseFromFloor(CurrentFloor);
	}
}

void UMurimHeroMovementComponent::SetPlayableBounds(const FBox2D& InBoundsCm, double InMarginCm)
{
	PlayableBounds = InBoundsCm;
	BoundsMarginCm = FMath::Max(InMarginCm, 50.0);
}

// --- One frame -----------------------------------------------------------------------------------------------------

void UMurimHeroMovementComponent::ControlledCharacterMove(const FVector&, float DeltaSeconds)
{
	if (DeltaSeconds < MIN_TICK_TIME || !HasValidData())
	{
		return;
	}
	if (GlideLeftSec > 0.0)
	{
		StepGlide(DeltaSeconds);
		return;
	}
	const bool bWasOnGround = IsMovingOnGround();
	const FVector FromCm = UpdatedComponent->GetComponentLocation();
	FrameWallCache = FFrameWallCache{};
	FMurimHeroGround Ground = ReadGround(DeltaSeconds);
	const FMurimHeroIntent Steered = bOnPiece ? StepOffIntent() : SteerIntent(DeltaSeconds);
	Ground.WallAheadCm = Ground.bGrounded && !bOnPiece ? WallAheadCm(Steered) : NoWallCm;
	const FMurimHeroMotion& Motion = Model.Step(DeltaSeconds, Steered, Ground, GoesOnCm(Ground.WallAheadCm));
	bStandsAtWall = Motion.Phase == EMurimHeroPhase::Idle && Ground.WallAheadCm < StandsWithinCm && !bAlongWall;
	Intent.bJumpPressed = false;
	StepVelocity = FVector2D(Model.GetStepVelocity().X, Model.GetStepVelocity().Y);
	if (Motion.bJumpStarted)
	{
		SetOnPiece(false);
		SetMovementMode(MOVE_Falling);
		Velocity.Z = Model.GetJumpSpeedCmPerSec();
	}
	const double WorldGravity = UMovementComponent::GetGravityZ();
	GravityScale = WorldGravity < -1.0 ? static_cast<float>(-Model.GetGravityCmPerSec2() / WorldGravity) : 1.0f;
	Velocity.X = StepVelocity.X;
	Velocity.Y = StepVelocity.Y;
	Acceleration = FVector::ZeroVector;
	ImpactSpeedCmPerSec = 0.0;

	PerformMovement(DeltaSeconds);

	const FVector MovedCm = UpdatedComponent->GetComponentLocation() - FromCm;
	const bool bOnGround = IsMovingOnGround();
	const double Vertical = bOnGround ? -ImpactSpeedCmPerSec : Velocity.Z;
	Model.CommitResolved(FMurimVec2{MovedCm.X / DeltaSeconds, MovedCm.Y / DeltaSeconds}, Vertical, DeltaSeconds);
	if (bOnGround)
	{
		Model.CommitLanding();
	}
	Velocity = FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, bOnGround ? 0.0 : Velocity.Z);
	SmoothSteps(DeltaSeconds, MovedCm, bWasOnGround && bOnGround);
	const FQuat Facing = FRotator(0.0, Motion.FacingYawDeg, 0.0).Quaternion();
	MoveUpdatedComponent(FVector::ZeroVector, Facing, false);
	StepBackFromEdge(DeltaSeconds);
	WatchFooting(DeltaSeconds);
}

/** The model has already chosen the speed. The engine adds no friction, braking or acceleration of its own. */
void UMurimHeroMovementComponent::CalcVelocity(float, float, bool, float)
{
	Velocity.X = StepVelocity.X;
	Velocity.Y = StepVelocity.Y;
}

FMurimHeroGround UMurimHeroMovementComponent::ReadGround(double DeltaSeconds)
{
	FMurimHeroGround Ground;
	Ground.bGrounded = IsMovingOnGround();
	if (!Ground.bGrounded || bOnPiece)
	{
		Stairs.Reset();
		return Ground;
	}
	const FMurimHeroMotion& Motion = Model.GetMotion();
	const bool bMoving = Motion.SpeedCmPerSec > 1.0;
	const double Yaw = FMath::DegreesToRadians(Motion.FacingYawDeg);
	const FVector2D Velocity2D(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y);
	FMurimHeroStairProbe::FQuery Query;
	Query.World = GetWorld();
	Query.Ignored = CharacterOwner;
	Query.Responses = FCollisionResponseParams(CharacterOwner->GetCapsuleComponent()->GetCollisionResponseToChannels());
	Query.FeetCm = GetActorFeetLocation() - FVector(0.0, 0.0, FloorGapCm);
	Query.Direction = bMoving ? Velocity2D.GetSafeNormal() : FVector2D(FMath::Cos(Yaw), FMath::Sin(Yaw));
	Query.SpeedCmPerSec = Motion.SpeedCmPerSec;
	Query.DeltaSeconds = DeltaSeconds;
	const FMurimHeroStairReading& Reading = Stairs.Probe(Query);
	Ground.bStairs = Reading.bStairs;
	Ground.TreadDepthCm = Reading.TreadDepthCm;
	Ground.RiseCm = Reading.RiseCm;
	return Ground;
}

// --- What the hero may stand on ------------------------------------------------------------------------------------

bool UMurimHeroMovementComponent::IsWalkable(const FHitResult& Hit) const
{
	// A hero who comes down on a chest has landed. One who walks into it stays on the floor.
	return (RestsOnEdge(Hit) || Super::IsWalkable(Hit)) &&
	       (!IsMovingOnGround() || bOnPiece || !IsObstacle(Hit.GetComponent()));
}

bool UMurimHeroMovementComponent::RestsOnEdge(const FHitResult& Hit) const
{
	// The side of a slab may lean in under its top. Let down onto the edge between them, she touches that side from
	// behind and the engine turns its normal round. It then points against the contact, which no real slope does.
	const bool bFromAbove = Hit.TraceEnd.Z < Hit.TraceStart.Z && FVector::Dist2D(Hit.TraceStart, Hit.TraceEnd) < 0.01;
	return bFromAbove && IsMovingOnGround() && Hit.IsValidBlockingHit() && Hit.Normal.Z >= GetWalkableFloorZ() &&
	       (FVector2D(Hit.ImpactNormal) | FVector2D(Hit.Normal)) < 0.0;
}

FVector UMurimHeroMovementComponent::ComputeGroundMovementDelta(const FVector& Delta, const FHitResult& RampHit,
                                                                bool bHitFromLineTrace) const
{
	// The turned normal is not the way the ground goes.
	return RestsOnEdge(RampHit) ? FVector(Delta.X, Delta.Y, 0.0)
	                            : Super::ComputeGroundMovementDelta(Delta, RampHit, bHitFromLineTrace);
}

bool UMurimHeroMovementComponent::CanStepUp(const FHitResult& Hit) const
{
	// Only a step under way may be refused here. Refused any earlier, the engine drops the rest of the move instead of
	// sliding along the piece, because the piece itself has nothing against being stepped on.
	return Super::CanStepUp(Hit) && !(bSteppingUp && IsObstacle(Hit.GetComponent()));
}

void UMurimHeroMovementComponent::HandleImpact(const FHitResult& Hit, float TimeSlice, const FVector& MoveDelta)
{
	if (Hit.Normal.Z > 0.1 && IsObstacle(Hit.GetComponent())) // Resting on it, not pushing at its side
	{
		SincePieceSec = 0.0;
	}
	Super::HandleImpact(Hit, TimeSlice, MoveDelta);
}

void UMurimHeroMovementComponent::ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations)
{
	ImpactSpeedCmPerSec = FMath::Max(0.0, -Velocity.Z);
	if (IsObstacle(Hit.GetComponent()))
	{
		SincePieceSec = 0.0;
		SetOnPiece(true); // Before the engine looks for the floor, or it would refuse this one and fall again
	}
	Super::ProcessLanded(Hit, RemainingTime, Iterations);
}

// --- Off the furniture ---------------------------------------------------------------------------------------------

void UMurimHeroMovementComponent::SetOnPiece(bool bNow)
{
	if (bOnPiece == bNow)
	{
		return;
	}
	bOnPiece = bNow;
	bHasExit = false;
	PieceSec = 0.0;
	// Stepping off reaches a little further down than stepping up reaches, and the rim of the piece holds until then.
	MaxStepHeight = static_cast<float>(bNow ? StepOffCm : Model.GetConfig().MaxStepHeightCm);
	PerchRadiusThreshold = bNow ? 0.0f : PerchCm;
}

bool UMurimHeroMovementComponent::ConsumeRescueRequest()
{
	const bool bWanted = bRescueWanted;
	bRescueWanted = false;
	return bWanted;
}

/** Walks to the nearest free floor, carrying on the way the hero came down or the player leans if that is as good. */
FMurimHeroIntent UMurimHeroMovementComponent::StepOffIntent()
{
	const FVector Feet = GetActorFeetLocation() - FVector(0.0, 0.0, FloorGapCm);
	if (!bHasExit)
	{
		const FMurimHeroMotion& Motion = Model.GetMotion();
		const FVector2D Moving(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y);
		const FVector2D Leaning(Intent.MoveDir.X, Intent.MoveDir.Y);
		bHasExit = FindFreeFloor(Feet, (Moving.Size() > 100.0 ? Moving : Leaning).GetSafeNormal(), true, ExitFeetCm);
		PieceSec = bHasExit ? PieceSec : 2.0 * StepOffMaxSec; // No way on foot, so hop at once
	}
	FMurimHeroIntent Off = Intent;
	Off.bSprint = Intent.bWalk; // Quick feet, without touching the player's walk toggle. A jump press still jumps
	const FVector2D Way = FVector2D(ExitFeetCm - Feet).GetSafeNormal();
	Off.MoveDir = bHasExit ? FMurimVec2{Way.X, Way.Y} : FMurimVec2{};
	return Off;
}

/** The three ways to stand: on real floor, on top of a piece, or held up by its rim above a floor further down. */
UMurimHeroMovementComponent::EFooting UMurimHeroMovementComponent::GetFooting() const
{
	if (!IsMovingOnGround() || !CurrentFloor.IsWalkableFloor())
	{
		return EFooting::None;
	}
	if (IsObstacle(CurrentFloor.HitResult.GetComponent()))
	{
		return EFooting::Piece;
	}
	return CurrentFloor.GetDistanceToFloor() < FarFloorCm || !RestsOnPiece() ? EFooting::Floor : EFooting::Wedged;
}

/** After each move: on real floor all is well. On a piece, or hanging where a fall should be, something has to happen.
 */
void UMurimHeroMovementComponent::WatchFooting(double DeltaSeconds)
{
	const EFooting Footing = GetFooting();
	if (Footing == EFooting::Floor || IsFalling())
	{
		SetOnPiece(false);
	}
	const FVector At = UpdatedComponent->GetComponentLocation();
	if (Footing == EFooting::Floor || FVector::DistSquared(At, FallAnchorCm) > FMath::Square(FallStirCm))
	{
		FallAnchorCm = At;
		FallStuckSec = 0.0;
	}
	FallStuckSec += DeltaSeconds;
	PieceSec += bOnPiece ? DeltaSeconds : 0.0;
	// The top of a jump also hangs for a moment, but in free air.
	const bool bWedged = Footing == EFooting::Wedged;
	const double Patience = bWedged || SincePieceSec < TouchMemorySec ? WedgedSec : FallStuckMaxSec;
	const bool bHanging = (bWedged || !bOnPiece) && FallStuckSec > Patience;
	SincePieceSec += DeltaSeconds;
	if (bHanging || PieceSec > StepOffMaxSec)
	{
		BeginGlide();
	}
}

bool UMurimHeroMovementComponent::RestsOnPiece() const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionShape Body = FCollisionShape::MakeCapsule(
	    Capsule->GetScaledCapsuleRadius() - static_cast<float>(RimSlackCm), Capsule->GetScaledCapsuleHalfHeight());
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroRest), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	const FVector From = UpdatedComponent->GetComponentLocation();
	FHitResult Hit;
	return GetWorld()->SweepSingleByChannel(Hit, From, From - FVector(0.0, 0.0, FarFloorCm), FQuat::Identity, ECC_Pawn,
	                                        Body, Params, Responses) &&
	       IsObstacle(Hit.GetComponent());
}

/** One short hop to the nearest free floor, for a hero who is wedged or cannot walk off. */
void UMurimHeroMovementComponent::BeginGlide()
{
	const FVector Feet = GetActorFeetLocation() - FVector(0.0, 0.0, FloorGapCm);
	SetOnPiece(false);
	FallStuckSec = 0.0;
	if (!FindFreeFloor(Feet, FVector2D(Intent.MoveDir.X, Intent.MoveDir.Y), false, ExitFeetCm))
	{
		bRescueWanted = true;
		return;
	}
	GlideFromCm = Feet;
	GlideLeftSec = GlideSec;
	SetMovementMode(MOVE_Falling);
	Velocity = FVector::ZeroVector;
}

void UMurimHeroMovementComponent::StepGlide(double DeltaSeconds)
{
	GlideLeftSec = FMath::Max(0.0, GlideLeftSec - DeltaSeconds);
	const double Share = 1.0 - GlideLeftSec / GlideSec;
	FVector Feet = FMath::Lerp(GlideFromCm, ExitFeetCm, Share);
	Feet.Z += 4.0 * GlideRiseCm * Share * (1.0 - Share);
	const FVector FromCm = UpdatedComponent->GetComponentLocation();
	const double UpCm = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + FloorGapCm;

	FMurimHeroIntent Held;
	Held.bWalk = Intent.bWalk;
	FMurimHeroGround Air;
	Air.bGrounded = false;
	const FMurimHeroMotion& Motion = Model.Step(DeltaSeconds, Held, Air);
	Intent.bJumpPressed = false;
	const FQuat Facing = FRotator(0.0, Motion.FacingYawDeg, 0.0).Quaternion();
	MoveUpdatedComponent(Feet + FVector(0.0, 0.0, UpCm) - FromCm, Facing, false);
	const FVector Moved = (UpdatedComponent->GetComponentLocation() - FromCm) / DeltaSeconds;
	Model.CommitResolved(FMurimVec2{Moved.X, Moved.Y}, Moved.Z, DeltaSeconds);
	StepVelocity = FVector2D(Moved);
	Velocity = Moved;
	SmoothSteps(DeltaSeconds, FVector::ZeroVector, false);
	if (GlideLeftSec <= 0.0)
	{
		SetMovementMode(MOVE_Walking);
		Model.CommitLanding();
	}
}

bool UMurimHeroMovementComponent::HasFreeFloorAt(const FVector& FeetCm, const FVector& Aside, FVector& OutFeetCm) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const float Half = Capsule->GetScaledCapsuleHalfHeight();
	const FCollisionShape Body = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), Half);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroFreeFloor), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	const double Step = Model.GetConfig().MaxStepHeightCm;
	for (const double Above : {Step, 3.0})
	{
		const FVector From = FeetCm + Aside + FVector(0.0, 0.0, Half + Above);
		const FVector To = From - FVector(0.0, 0.0, Above + ExitDropCm);
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, From, To, FQuat::Identity, ECC_Pawn, Body, Params, Responses) &&
		    !Hit.bStartPenetrating && Hit.ImpactNormal.Z >= GetWalkableFloorZ() && !IsObstacle(Hit.GetComponent()))
		{
			OutFeetCm = Hit.Location - FVector(0.0, 0.0, Half);
			return true;
		}
	}
	return false;
}

/** Nothing built stands between. To walk there, nothing at all may, from the height the feet are at now. */
bool UMurimHeroMovementComponent::IsWayThere(const FVector& FeetCm, const FVector& Aside, bool bWalkThere) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroWayOff), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	FHitResult Hit;
	if (bWalkThere)
	{
		const float Half = Capsule->GetScaledCapsuleHalfHeight() - 2.0f;
		const FVector From = FeetCm + FVector(0.0, 0.0, Half + 6.0);
		return !GetWorld()->SweepSingleByChannel(
		    Hit, From, From + Aside, FQuat::Identity, ECC_Pawn,
		    FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() - 2.0f, Half), Params, Responses);
	}
	const FVector Chest = FeetCm + FVector(0.0, 0.0, Capsule->GetScaledCapsuleHalfHeight());
	return !GetWorld()->LineTraceSingleByChannel(Hit, Chest, Chest + Aside, ECC_Pawn, Params, Responses) ||
	       IsObstacle(Hit.GetComponent());
}

bool UMurimHeroMovementComponent::FindFreeFloor(const FVector& FeetCm, const FVector2D& Prefer, bool bWalkThere,
                                                FVector& OutFeetCm) const
{
	double BestCost = TNumericLimits<double>::Max();
	for (double Away = ExitStepCm; Away <= ExitMaxCm && Away - PreferBonusCm < BestCost; Away += ExitStepCm)
	{
		for (int32 Side = 0; Side < 16; ++Side)
		{
			const FVector Way = FRotator(0.0, 22.5 * Side, 0.0).Vector();
			const double Cost = Away - PreferBonusCm * (FVector2D(Way) | Prefer);
			FVector Found;
			if (Cost >= BestCost || !HasFreeFloorAt(FeetCm, Way * Away, Found) ||
			    !IsWayThere(FeetCm, Way * Away, bWalkThere))
			{
				continue;
			}
			// Down to the paving beside the piece, not over the edge of the quay.
			const double Total = Cost + 0.5 * FMath::Max(0.0, FeetCm.Z - Found.Z - StepOffCm);
			if (Total < BestCost)
			{
				BestCost = Total;
				OutFeetCm = Found;
			}
		}
	}
	return BestCost < TNumericLimits<double>::Max();
}

/**
 * The engine steps up by the length of the move. From a standstill, or along an edge, that is a hair, and it refuses.
 * Lean onto the step by a centimetre instead of standing before it.
 */
bool UMurimHeroMovementComponent::StepUp(const FVector& GravDir, const FVector& Delta, const FHitResult& Hit,
                                         FStepDownResult* OutStepDownResult)
{
	const TGuardValue<bool> Guard(bSteppingUp, true);
	if (!CanStepUp(Hit))
	{
		return false;
	}
	if (Super::StepUp(GravDir, Delta, Hit, OutStepDownResult))
	{
		return true;
	}
	const FVector Into = FVector(-Hit.Normal.X, -Hit.Normal.Y, 0.0).GetSafeNormal();
	const double Push = Delta | Into;
	if (Into.IsZero() || Push <= 0.0)
	{
		return false;
	}
	return (Push < MinStepPushCm &&
	        Super::StepUp(GravDir, Delta + Into * (MinStepPushCm - Push), Hit, OutStepDownResult)) ||
	       RollOverLip(Delta, Hit);
}

/**
 * The edge of a slab that has come up is too steep to stand on. A short step ends on it again and the engine takes it
 * back. Met this low by her round base, it lifts her as a kerb does.
 */
bool UMurimHeroMovementComponent::RollOverLip(const FVector& Delta, const FHitResult& Lip)
{
	if (!IsMovingOnGround() || Lip.Normal.Z < GetWalkableFloorZ() || Lip.ImpactNormal.Z >= GetWalkableFloorZ())
	{
		return false;
	}
	const double Rise = -(Delta.X * Lip.Normal.X + Delta.Y * Lip.Normal.Y) / Lip.Normal.Z;
	const FVector Over(Delta.X, Delta.Y, FMath::Min(Rise, static_cast<double>(MaxStepHeight)));
	FHitResult Hit;
	SafeMoveUpdatedComponent(Over, UpdatedComponent->GetComponentQuat(), true, Hit);
	if (Hit.Time <= 0.0f)
	{
		return false; // She has not moved. The engine slides along it as before
	}
	if (Hit.IsValidBlockingHit()) // Something else behind it. The rest of the move goes along that
	{
		SlideAlongSurface(FVector(Delta.X, Delta.Y, 0.0), 1.0f - Hit.Time, Hit.Normal, Hit, true);
	}
	return true;
}

/**
 * A step down is counted from the surface the hero leaves. The rounded base sinks over a rim before the feet let go of
 * it, and at a high frame rate that brought the ground below a taller ledge within reach.
 */
bool UMurimHeroMovementComponent::ShouldCatchAir(const FFindFloorResult& OldFloor, const FFindFloorResult& NewFloor)
{
	const double Drop = OldFloor.HitResult.ImpactPoint.Z - NewFloor.HitResult.ImpactPoint.Z;
	return !bOnPiece && OldFloor.IsWalkableFloor() && Drop > MaxStepHeight + MAX_FLOOR_DIST;
}

bool UMurimHeroMovementComponent::FindFloorNearMiddle(FFindFloorResult& OutFloor) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroJoint), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	const double Half = Capsule->GetScaledCapsuleHalfHeight();
	for (int32 Side = 0; Side < 8; ++Side)
	{
		const FVector From =
		    UpdatedComponent->GetComponentLocation() + FRotator(0.0, 45.0 * Side, 0.0).Vector() * JointRingCm;
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0.0, 0.0, Half + MaxStepHeight), ECC_Pawn,
		                                         Params, Responses) &&
		    IsWalkable(Hit))
		{
			const float Below = static_cast<float>(From.Z - Half - Hit.ImpactPoint.Z);
			OutFloor.SetFromLineTrace(Hit, Below, Below, true);
			return true;
		}
	}
	return false;
}

/** The hero has not walked off anything while there is ground within a step under the middle of the body. */
bool UMurimHeroMovementComponent::CheckFall(const FFindFloorResult& OldFloor, const FHitResult& Hit,
                                            const FVector& Delta, const FVector& OldLocation, float RemainingTime,
                                            float TimeTick, int32 Iterations, bool bMustJump)
{
	const float Reach = MaxStepHeight + MAX_FLOOR_DIST;
	const float MiddleRadius = 0.35f * CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FFindFloorResult Under;
	ComputeFloorDist(UpdatedComponent->GetComponentLocation(), Reach, Reach, Under, MiddleRadius);
	const bool bUnder = Under.IsWalkableFloor() || FindFloorNearMiddle(Under);
	if (!bUnder || ShouldCatchAir(OldFloor, Under))
	{
		return Super::CheckFall(OldFloor, Hit, Delta, OldLocation, RemainingTime, TimeTick, Iterations, bMustJump);
	}
	const double Down = FMath::Max(0.0, Under.GetDistanceToFloor() - FloorGapCm);
	FHitResult Rest;
	SafeMoveUpdatedComponent(FVector(0.0, 0.0, -Down), UpdatedComponent->GetComponentQuat(), true, Rest);
	CurrentFloor = Under;
	SetBaseFromFloor(CurrentFloor);
	bForceNextFloorCheck = true;
	return false;
}

// --- At rest beside a drop -----------------------------------------------------------------------------------------

/** How far the round base of the body reaches down past a rim this far from its middle. */
double UMurimHeroMovementComponent::SunkCm(double OutCm) const
{
	const double Radius = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
	return Radius - FMath::Sqrt(FMath::Max(0.0, Radius * Radius - OutCm * OutCm));
}

/** Looks this way from the middle of the body, measuring both the holding rim and any edge in a single trace pass. */
UMurimHeroMovementComponent::FEdgeRayResult UMurimHeroMovementComponent::MeasureEdgeAlong(const FVector& Way,
                                                                                          const FHitResult& Rim,
                                                                                          double MiddleZ) const
{
	FEdgeRayResult Result;
	const FVector Feet = GetActorFeetLocation() - FVector(0.0, 0.0, FloorGapCm);
	const bool bSlope = Rim.ImpactNormal.Z >= GetWalkableFloorZ();
	const FVector Slope = bSlope ? FVector(Rim.ImpactNormal) : FVector::UpVector;
	// The height of the ground that holds her, carried on along its slope.
	const auto IsOther = [&Feet, &Rim, &Slope, &Way](double AwayCm, double HeightCm)
	{
		const FVector Off = Feet + Way * AwayCm - Rim.ImpactPoint;
		const double OverRim = HeightCm + Off.Z + (Off.X * Slope.X + Off.Y * Slope.Y) / Slope.Z;
		return OverRim > SameRimCm || OverRim < -EdgeDropCm;
	};
	const auto HeightAt = [this, &Way](double AwayCm)
	{
		double Above = 0.0;
		return GroundBeside(Way * AwayCm, EdgeLookDownCm, Above) ? Above : -EdgeLookDownCm;
	};
	const auto Bisect = [&](double TopCm, double SeenHeight)
	{
		double LowCm = TopCm - EdgeLookCm;
		while (TopCm - LowCm > 0.2)
		{
			const double HalfCm = 0.5 * (LowCm + TopCm);
			(HeightAt(HalfCm) > SeenHeight - UnderFeetCm ? TopCm : LowCm) = HalfCm;
		}
		return TopCm;
	};
	double Seen[EdgeLooks + 1] = {MiddleZ};
	double Highest = Seen[0];
	for (int32 Look = 1; Look <= EdgeLooks; ++Look)
	{
		const double High = Look * EdgeLookCm;
		Seen[Look] = HeightAt(High);
		Highest = Look > EdgeAcross ? FMath::Max(Highest, Seen[Look - EdgeAcross]) : Highest;
		if (Seen[Look] > SunkCm(High) + UnderFeetCm)
		{
			break; // Something that stands beside her
		}
		if (Seen[Look] - Highest <= EdgeDropCm)
		{
			continue;
		}
		const bool bMatchesRim = !IsOther(High, Seen[Look]);
		if (Result.AwayAny >= UE_BIG_NUMBER || (bMatchesRim && Result.AwayRim >= UE_BIG_NUMBER))
		{
			const double Exact = Bisect(High, Seen[Look]);
			Result.AwayAny = FMath::Min(Result.AwayAny, Exact);
			if (bMatchesRim)
			{
				Result.AwayRim = Exact;
				break;
			}
		}
	}
	return Result;
}

/** On level ground the body touches it right below its middle, and nearly every stop ends here. False there. */
bool UMurimHeroMovementComponent::IsHeldBesideMiddle(FHitResult& OutRim, double& OutMiddleZ) const
{
	OutMiddleZ = -EdgeLookDownCm;
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionShape Body = FCollisionShape::MakeCapsule(
	    Capsule->GetScaledCapsuleRadius() - static_cast<float>(RimSlackCm), Capsule->GetScaledCapsuleHalfHeight());
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroRim), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	const FVector From = UpdatedComponent->GetComponentLocation();
	if (!GetWorld()->SweepSingleByChannel(OutRim, From, From - FVector(0.0, 0.0, 2.0 * FloorGapCm), FQuat::Identity,
	                                      ECC_Pawn, Body, Params, Responses) ||
	    OutRim.bStartPenetrating || IsObstacle(OutRim.GetComponent()))
	{
		return false;
	}
	double MiddleZ = 0.0;
	const bool bHasMiddle = GroundBeside(FVector::ZeroVector, EdgeLookDownCm, MiddleZ);
	OutMiddleZ = bHasMiddle ? MiddleZ : -EdgeLookDownCm;
	return FVector::Dist2D(OutRim.ImpactPoint, From) > MostPastEdgeCm && !(bHasMiddle && MiddleZ > -UnderFeetCm);
}

UMurimHeroMovementComponent::FEdgeSampleSet UMurimHeroMovementComponent::SampleEdgesAround(const FHitResult& Rim,
                                                                                           double MiddleZ) const
{
	FEdgeSampleSet Set;
	int32 BestPrimary = 0;
	for (int32 Side = 0; Side < PrimaryEdgeWays; ++Side)
	{
		Set.Dirs[Side] = FRotator(0.0, Side * PrimaryEdgeStepDeg, 0.0).Vector();
		Set.Rays[Side] = MeasureEdgeAlong(Set.Dirs[Side], Rim, MiddleZ);
		BestPrimary = Set.Rays[Side].AwayRim < Set.Rays[BestPrimary].AwayRim ? Side : BestPrimary;
	}
	Set.Count = PrimaryEdgeWays;
	Set.NearestIdx = BestPrimary;
	for (int32 Side = 0; Side < PrimaryEdgeWays / 2; ++Side)
	{
		if (Set.Rays[Side].AwayAny + Set.Rays[Side + PrimaryEdgeWays / 2].AwayAny <= NarrowGapCm)
		{
			Set.bNarrowGap = true;
			return Set;
		}
	}
	// Refine only the two half-step neighbors (+/- 22.5 deg) around the closest primary direction.
	const double BestDeg = BestPrimary * PrimaryEdgeStepDeg;
	for (const double OffsetDeg : {-RefineEdgeHalfStepDeg, RefineEdgeHalfStepDeg})
	{
		const int32 Slot = Set.Count++;
		Set.Dirs[Slot] = FRotator(0.0, BestDeg + OffsetDeg, 0.0).Vector();
		Set.Rays[Slot] = MeasureEdgeAlong(Set.Dirs[Slot], Rim, MiddleZ);
		if (Set.Rays[Slot].AwayAny <= NarrowGapCm &&
		    (Set.Rays[Slot].AwayAny + MeasureEdgeAlong(-Set.Dirs[Slot], Rim, MiddleZ).AwayAny) <= NarrowGapCm)
		{
			Set.bNarrowGap = true;
			return Set;
		}
		if (Set.Rays[Slot].AwayRim < Set.Rays[Set.NearestIdx].AwayRim)
		{
			Set.NearestIdx = Slot;
		}
	}
	return Set;
}

/** Where the body goes if its middle is out over a drop: over the nearest ground that holds her, a little inside its
 * edge. */
bool UMurimHeroMovementComponent::FindWayBack(FVector2D& OutBackCm) const
{
	FHitResult Rim;
	double MiddleZ = -EdgeLookDownCm;
	if (!IsHeldBesideMiddle(Rim, MiddleZ))
	{
		return false;
	}
	const FEdgeSampleSet Samples = SampleEdgesAround(Rim, MiddleZ);
	const double NearestAway = Samples.Rays[Samples.NearestIdx].AwayRim;
	if (Samples.bNarrowGap || NearestAway <= MostPastEdgeCm || NearestAway >= UE_BIG_NUMBER)
	{
		return false;
	}
	const FVector NearestDir = Samples.Dirs[Samples.NearestIdx];
	FVector Way = FVector::ZeroVector;
	for (int32 Idx = 0; Idx < Samples.Count; ++Idx)
	{
		const double Away = Samples.Rays[Idx].AwayRim;
		if ((Samples.Dirs[Idx] | NearestDir) > 0.1 && Away < EdgeLooks * EdgeLookCm)
		{
			Way += Samples.Dirs[Idx] * (EdgeLooks * EdgeLookCm + 1.0 - Away);
		}
	}
	Way = Way.GetSafeNormal();
	double Beyond = 0.0;
	const bool bRoom =
	    GroundBeside(Way * (NearestAway + 2.0 * InsideEdgeCm), EdgeLookDownCm, Beyond) && Beyond > -EdgeDropCm;
	OutBackCm = FVector2D(Way) * (NearestAway + (bRoom ? InsideEdgeCm : 0.0));
	return true;
}

/** One small move of a resting body, over rims that its round base has sunk behind. False if something is in the way.
 */
bool UMurimHeroMovementComponent::MoveAtRest(const FVector2D& AsideCm, double PastCm)
{
	const FVector From = UpdatedComponent->GetComponentLocation();
	const FQuat Turn = UpdatedComponent->GetComponentQuat();
	const double Step = AsideCm.Size();
	const double Lift = SunkCm(PastCm) - SunkCm(FMath::Max(0.0, PastCm - Step)) + Step + RimSlackCm;
	FHitResult Hit;
	SafeMoveUpdatedComponent(FVector(0.0, 0.0, Lift), Turn, true, Hit);
	SafeMoveUpdatedComponent(FVector(AsideCm, 0.0), Turn, true, Hit);
	bool bFree = !Hit.IsValidBlockingHit();
	FindFloor(UpdatedComponent->GetComponentLocation(), CurrentFloor, false);
	if (!CurrentFloor.IsWalkableFloor())
	{
		bFree = false;
		MoveUpdatedComponent(From - UpdatedComponent->GetComponentLocation(), Turn, false);
		FindFloor(From, CurrentFloor, false);
	}
	AdjustFloorHeight();
	SetBaseFromFloor(CurrentFloor);
	bForceNextFloorCheck = true;
	return bFree;
}

/**
 * The rounded base would hold her with the middle of the body far out over a drop. When she comes to rest there, and
 * only without a key, she steps back over the ledge. The model takes no part in it: for it she stands.
 */
void UMurimHeroMovementComponent::StepBackFromEdge(double DeltaSeconds)
{
	const bool bResting = IsMovingOnGround() && !bOnPiece &&
	                      FMath::Abs(Intent.MoveDir.X) + FMath::Abs(Intent.MoveDir.Y) < 1.0e-3 &&
	                      Model.GetMotion().SpeedCmPerSec < StepBackBelowCmPerSec;
	if (!bResting)
	{
		StepBack = FStepBack{};
		return;
	}
	const FVector2D At(UpdatedComponent->GetComponentLocation());
	if (StepBack.LengthSec <= 0.0)
	{
		// The place does not change while she stands, so one look at it is enough.
		FVector2D Way = FVector2D::ZeroVector;
		const bool bKnown = StepBack.bLooked && FVector2D::Distance(At, StepBack.LookedAtCm) < 0.01;
		StepBack.bLooked = true;
		StepBack.LookedAtCm = At;
		if (bKnown || StepBack.Count >= MostStepsBack || !FindWayBack(Way))
		{
			return;
		}
		++StepBack.Count;
		StepBack.FromCm = At;
		StepBack.ToCm = At + Way;
		StepBack.DoneSec = 0.0;
		StepBack.LengthSec = FMath::Max(StepBackLeastSec, Way.Size() / StepBackCmPerSec);
	}
	StepBack.DoneSec += DeltaSeconds;
	const double Share = FMath::SmoothStep(0.0, 1.0, StepBack.DoneSec / StepBack.LengthSec);
	const double PastCm = FMath::Max(0.0, FVector2D::Distance(At, StepBack.ToCm) - InsideEdgeCm);
	const bool bFree = MoveAtRest(FMath::Lerp(StepBack.FromCm, StepBack.ToCm, Share) - At, PastCm);
	StepBack.LengthSec = bFree && Share < 1.0 ? StepBack.LengthSec : 0.0;
	StepBack.Count = bFree ? StepBack.Count : MostStepsBack;
}

// --- Ground to come back to ----------------------------------------------------------------------------------------

bool UMurimHeroMovementComponent::GroundBeside(const FVector& Aside, double DropCm, double& OutAboveFeetCm) const
{
	const FVector Feet = GetActorFeetLocation() - FVector(0.0, 0.0, FloorGapCm);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroSafeGround), false, CharacterOwner);
	const FCollisionResponseParams Responses(CharacterOwner->GetCapsuleComponent()->GetCollisionResponseToChannels());
	FHitResult Hit;
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Feet + Aside + FVector(0.0, 0.0, KneeToChestCm),
	                                          Feet + Aside - FVector(0.0, 0.0, DropCm), ECC_Pawn, Params, Responses))
	{
		return false;
	}
	OutAboveFeetCm = Hit.ImpactPoint.Z - Feet.Z;
	return true;
}

bool UMurimHeroMovementComponent::IsEdgeFar(double AwayCm, double DropCm, double LowestZCm) const
{
	const double FeetZ = GetActorFeetLocation().Z - FloorGapCm;
	for (int32 Side = 0; Side < 8; ++Side)
	{
		double Above = 0.0;
		if (!GroundBeside(FRotator(0.0, 45.0 * Side, 0.0).Vector() * AwayCm, DropCm, Above) ||
		    FeetZ + Above < LowestZCm)
		{
			return false;
		}
	}
	return true;
}

bool UMurimHeroMovementComponent::StandsOnLevelGround(double LowestZCm) const
{
	// On a kerb the two sides differ and the feet ride up its rim. On a slope they differ too, but evenly.
	double Under = 0.0;
	if (!GroundBeside(FVector::ZeroVector, LevelCm, Under) || FMath::Abs(Under) > UnevenCm)
	{
		return false;
	}
	const double LowestAbove = LowestZCm - (GetActorFeetLocation().Z - FloorGapCm);
	for (int32 Side = 0; Side < 4; ++Side)
	{
		const FVector Aside = FRotator(0.0, 45.0 * Side, 0.0).Vector() * LevelRoomCm;
		double One = 0.0;
		double Other = 0.0;
		const bool bGround = GroundBeside(Aside, LevelCm, One) && GroundBeside(-Aside, LevelCm, Other);
		if (!bGround || FMath::Max(One, Other) > LevelCm || FMath::Min(One, Other) < LowestAbove ||
		    FMath::Abs(0.5 * (One + Other) - Under) > UnevenCm)
		{
			return false;
		}
	}
	return true;
}

// --- Steering ------------------------------------------------------------------------------------------------------

FMurimHeroIntent UMurimHeroMovementComponent::SteerIntent(double DeltaSeconds)
{
	FMurimHeroIntent Steered = Intent;
	PieceAheadCm = NoWallCm;
	bAlongWall = false;
	StillSec = FMath::Max(0.0, StillSec - DeltaSeconds);
	SideKeptSec = FMath::Max(0.0, SideKeptSec - DeltaSeconds);
	EdgeKeptSec = FMath::Max(0.0, EdgeKeptSec - DeltaSeconds);
	AlongKeptSec = FMath::Max(0.0, AlongKeptSec - DeltaSeconds);
	bKeepsAlong &= AlongKeptSec > 0.0;
	if (WalkRoundCache.bValid)
	{
		WalkRoundCache.AgeSec += DeltaSeconds;
	}
	const FVector2D Wanted(Intent.MoveDir.X, Intent.MoveDir.Y);
	if (StillSec > 0.0)
	{
		WalkRoundCache.bValid = false;
		Steered.MoveDir = FMurimVec2{};
		Steered.bJumpPressed = false;
		return Steered;
	}
	if (Wanted.ContainsNaN() || Wanted.SizeSquared() < 0.01)
	{
		WalkRoundCache.bValid = false;
		return Steered;
	}
	FVector2D Direction = TurnAtBounds(Wanted.GetSafeNormal());
	AskedWay = Direction;
	if (IsMovingOnGround() && !Intent.bJumpPressed) // A jump goes where the player points it
	{
		Direction = SteerPast(Direction);
	}
	Steered.MoveDir = FMurimVec2{Direction.X, Direction.Y};
	return Steered;
}

double UMurimHeroMovementComponent::RoomToEdge(int32 Axis, double Sign) const
{
	const double At = UpdatedComponent->GetComponentLocation()[Axis];
	return Sign > 0.0 ? PlayableBounds.Max[Axis] - At : At - PlayableBounds.Min[Axis];
}

/** Near the edge of the map the outward part of the way fades, so the hero comes round to walk along it. */
FVector2D UMurimHeroMovementComponent::TurnAtBounds(const FVector2D& Direction)
{
	if (!PlayableBounds.bIsValid)
	{
		return Direction;
	}
	FVector2D Turned = Direction;
	for (int32 Axis = 0; Axis < 2; ++Axis)
	{
		const double Outward = Turned[Axis] > 0.0 ? 1.0 : -1.0;
		const double Room = RoomToEdge(Axis, Outward);
		const double Allowed = FMath::Clamp((Room - 0.2 * BoundsMarginCm) / (0.8 * BoundsMarginCm), 0.0, 1.0);
		if (FMath::Abs(Turned[Axis]) <= Allowed)
		{
			continue;
		}
		// Along the edge the player's own lean decides, then the way already taken, then the longer side.
		const int32 Other = 1 - Axis;
		const double Longer = RoomToEdge(Other, 1.0) > RoomToEdge(Other, -1.0) ? 1.0 : -1.0;
		double Side =
		    FMath::Abs(Turned[Other]) > 0.2 ? FMath::Sign(Turned[Other]) : (EdgeKeptSec > 0.0 ? EdgeSide : Longer);
		Side = RoomToEdge(Other, Side) < 0.5 * BoundsMarginCm ? -Side : Side;
		EdgeSide = Side;
		EdgeKeptSec = KeepSideSec;
		Turned[Axis] = Outward * Allowed;
		Turned[Other] = Side * FMath::Sqrt(1.0 - Allowed * Allowed);
	}
	return Turned.GetSafeNormal();
}

FVector2D UMurimHeroMovementComponent::SteerPast(const FVector2D& Direction)
{
	const double Speed = Model.GetMotion().SpeedCmPerSec;
	const double Reach = FMath::Clamp(Speed * LookSec, LookMinCm, LookMaxCm);
	FHitResult Piece;
	FHitResult Wall;
	if (FindFurniture(Direction, Reach, Piece))
	{
		const bool bWallFirst = FindWall(Direction, Piece.Distance, Wall) && !IsObstacle(Wall.GetComponent());
		if (!bWallFirst)
		{
			return WalkRound(Direction, Piece);
		}
	}
	WalkRoundCache.bValid = false;
	const double EdgeReach = EdgeReachCm();
	const bool bHasWall = FindWall(Direction, EdgeReach, Wall);
	FrameWallCache = FFrameWallCache{Direction, EdgeReach, Wall, true, bHasWall};
	if (!bHasWall)
	{
		return Direction;
	}
	FVector2D Way = Direction;
	if (PassEdgeWithHit(Way, Wall))
	{
		return Way;
	}
	const double WallReach = FMath::Max(Speed * WallLookSec, WallLookMinCm);
	const bool bSquare = IsSquareOn(Direction, Wall);
	Way = bSquare                      ? BesidePost(Direction, Wall)
	      : Wall.Distance <= WallReach ? FollowWall(Direction, Wall)
	                                   : Direction;
	bAlongWall = Way != Direction;
	bKeepsAlong = bAlongWall || (bKeepsAlong && !bSquare);
	if (bAlongWall)
	{
		AlongKept = Way;
		AlongKeptSec = KeepSideSec;
		PassEdge(Way); // Of a post that stands out from the wall
	}
	return Way;
}

double UMurimHeroMovementComponent::EdgeReachCm() const
{
	return FMath::Clamp(Model.GetMotion().SpeedCmPerSec * EdgeLookSec, WallLookMinCm, WallAheadLookCm);
}

/** The key points right at the edge of a post in a wall. She goes the way along the wall that leads past it. */
FVector2D UMurimHeroMovementComponent::BesidePost(const FVector2D& Direction, const FHitResult& Post) const
{
	if (bStandsAtWall)
	{
		return Direction;
	}
	FVector2D Past = AlongKept;
	if (AlongKeptSec > 0.0 && (AlongKept | Direction) >= AlongCos && PassEdge(Past))
	{
		return AlongKept;
	}
	const FVector2D Face = FVector2D(Post.ImpactNormal).GetSafeNormal();
	const bool bEdge = (Face | FVector2D(Post.Normal).GetSafeNormal()) < FaceCos;
	FVector2D Best = Direction;
	double BestCos = AlongCos;
	for (const FVector2D& Way : {RightOf(Face), -RightOf(Face), bEdge ? -Face : FVector2D::ZeroVector})
	{
		FHitResult Hit;
		Past = Way;
		if ((Way | Direction) >= BestCos && (PassEdge(Past) || !FindWall(Way, LookMinCm, Hit)))
		{
			Best = Way;
			BestCos = Way | Direction;
		}
	}
	return Best;
}

/** Where her middle would miss the edge of a post or the end of a wall, she takes the least turn that leads past it. */
bool UMurimHeroMovementComponent::PassEdge(FVector2D& InOutWay) const
{
	FHitResult Edge;
	return FindWall(InOutWay, EdgeReachCm(), Edge) && PassEdgeWithHit(InOutWay, Edge);
}

bool UMurimHeroMovementComponent::PassEdgeWithHit(FVector2D& InOutWay, const FHitResult& Edge) const
{
	const double Radius = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
	const FVector2D Normal = FVector2D(Edge.Normal).GetSafeNormal();
	if (-(Normal | InOutWay) < SkimsCos && (Normal | FVector2D(Edge.ImpactNormal).GetSafeNormal()) > FaceCos)
	{
		return false;
	}
	const FVector2D Touch = Normal * (GrazeCm - Radius);
	const double Ahead = Edge.Distance + (Touch | InOutWay);
	const double Aside = Touch | RightOf(InOutWay);
	if (Ahead <= 0.0 || FMath::Abs(Aside) < EdgeLeastCm)
	{
		return false;
	}
	const double Share = FMath::Min(1.0, (Radius + EdgeRoomCm) / FMath::Sqrt(Ahead * Ahead + Aside * Aside));
	const double Turn = FMath::RadiansToDegrees(FMath::Asin(Share) - FMath::Atan2(FMath::Abs(Aside), Ahead));
	if (Turn > EdgeMostDeg)
	{
		return false;
	}
	const FVector2D Past = Rotated(InOutWay, Aside > 0.0 ? -Turn : Turn);
	const double PastCm = Ahead / FMath::Cos(FMath::DegreesToRadians(Turn));
	// Behind a face the way she asked for would only lead back into it.
	if (!GoesOnFrom(FVector2D::ZeroVector, Past, PastCm) || !GoesOnFrom(Past * PastCm, InOutWay, EdgeBeyondCm))
	{
		return false;
	}
	InOutWay = Past;
	return true;
}

bool UMurimHeroMovementComponent::FindWall(const FVector2D& Direction, double ReachCm, FHitResult& OutHit,
                                           const FVector2D& Aside) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const double Radius = Capsule->GetScaledCapsuleRadius() - GrazeCm;
	const double Top = 2.0 * Capsule->GetScaledCapsuleHalfHeight() - 2.0;
	const double Half = FMath::Max(0.5 * (Top - MaxStepHeight - 3.0), Radius);
	const FVector From = GetActorFeetLocation() + FVector(Aside, Top - Half);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroWall), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	return GetWorld()->SweepSingleByChannel(
	           OutHit, From, From + FVector(Direction * ReachCm, 0.0), FQuat::Identity, ECC_Pawn,
	           FCollisionShape::MakeCapsule(static_cast<float>(Radius), static_cast<float>(Half)), Params, Responses) &&
	       !OutHit.bStartPenetrating;
}

bool UMurimHeroMovementComponent::FindFurniture(const FVector2D& Direction, double ReachCm, FHitResult& OutHit,
                                                const FVector2D& Aside) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionShape Body =
	    FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() - static_cast<float>(GrazeCm),
	                                 Capsule->GetScaledCapsuleHalfHeight() - static_cast<float>(GrazeCm));
	const FVector From = UpdatedComponent->GetComponentLocation() + FVector(Aside, 0.0);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroFurniture), false, CharacterOwner);
	// The city's floors and its furniture share one channel. Asking for touches instead of a stop sees past the floor.
	FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	Responses.CollisionResponse.SetResponse(ECC_WorldStatic, ECR_Overlap);
	Responses.CollisionResponse.SetResponse(ECC_WorldDynamic, ECR_Overlap);
	Touched.Reset();
	GetWorld()->SweepMultiByChannel(Touched, From, From + FVector(Direction * ReachCm, 0.0), FQuat::Identity, ECC_Pawn,
	                                Body, Params, Responses);
	const FHitResult* Nearest = nullptr;
	for (const FHitResult& Hit : Touched)
	{
		const bool bAgainst = (FVector2D(Hit.Normal) | Direction) < -0.05;
		if (bAgainst && IsObstacle(Hit.GetComponent()) && (!Nearest || Hit.Distance < Nearest->Distance))
		{
			Nearest = &Hit;
		}
	}
	if (Nearest)
	{
		OutHit = *Nearest;
	}
	return Nearest != nullptr;
}

double UMurimHeroMovementComponent::ClearTurnDeg(const FVector2D& Direction, double Side, const FHitResult& Piece) const
{
	const bool bChoosing = SideKeptSec <= 0.0;
	const double Most = !bChoosing && Side == KeptSide ? KeptMaxTurnDeg : MaxTurnDeg;
	double Clear = NoTurnDeg;
	for (double Turn = TurnStepDeg; Turn <= Most; Turn += TurnStepDeg)
	{
		const FVector2D Way = Rotated(Direction, Side * Turn);
		const double Forward = FMath::Cos(FMath::DegreesToRadians(Turn));
		// Sideways along the face of the piece a short look is enough. The next one comes a frame later.
		const double Reach =
		    Turn > SidewaysDeg
		        ? LookMinCm
		        : FMath::Clamp((Piece.Distance + PastPieceCm) / FMath::Max(Forward, 0.25), LookMinCm, LookMaxCm);
		FHitResult Hit;
		if (FindFurniture(Way, Reach, Hit) || FindWall(Way, FMath::Min(Reach, LookMinCm), Hit))
		{
			continue;
		}
		Clear = FMath::Min(Clear, Turn);
		// The first clear turn may still end short of the piece. The side is open if any turn on it gets all the way
		// past, on this side of any wall.
		const double Behind = Piece.Distance + PastPieceCm + BeyondCm - Reach * Forward;
		if (!bChoosing ||
		    (!FindWall(Way, Reach, Hit) && GoesOnFrom(Way * Reach, Direction, FMath::Max(Behind, BeyondCm))))
		{
			return Clear;
		}
	}
	return Clear < NoTurnDeg ? Clear + PocketDeg : NoTurnDeg;
}

bool UMurimHeroMovementComponent::GoesOnFrom(const FVector2D& Aside, const FVector2D& Direction, double ReachCm) const
{
	FHitResult Hit;
	return !FindWall(Direction, ReachCm, Hit, Aside) && !FindFurniture(Direction, ReachCm, Hit, Aside);
}

bool UMurimHeroMovementComponent::TryReuseWalkRound(const FVector2D& Direction, const FHitResult& Piece,
                                                    FVector2D& OutWay) const
{
	if (!WalkRoundCache.bValid || WalkRoundCache.AgeSec >= WalkRoundReuseSec ||
	    WalkRoundCache.PieceComp.Get() != Piece.GetComponent() ||
	    FVector2D::DotProduct(Direction, WalkRoundCache.InputDir) <= WalkRoundReuseDirDot)
	{
		return false;
	}
	const FVector FeetCm = GetActorFeetLocation();
	if (FVector::DistSquared2D(FeetCm, WalkRoundCache.AnchorFeetCm) >= WalkRoundReuseDistSqCm)
	{
		return false;
	}
	const double CheckReach = FMath::Clamp(Piece.Distance + PastPieceCm, LookMinCm, LookMaxCm);
	FHitResult Check;
	if (FindFurniture(WalkRoundCache.SteeredDir, CheckReach, Check) ||
	    FindWall(WalkRoundCache.SteeredDir, LookMinCm, Check))
	{
		return false;
	}
	OutWay = WalkRoundCache.SteeredDir;
	return true;
}

/** Takes the smaller turn that leads clear, and stays with that side until the piece is behind. */
FVector2D UMurimHeroMovementComponent::WalkRound(const FVector2D& Direction, const FHitResult& Piece)
{
	FVector2D Reused;
	if (TryReuseWalkRound(Direction, Piece, Reused))
	{
		SideKeptSec = KeepSideSec;
		return Reused;
	}
	const double Leaning = (FVector2D(Piece.Normal) | RightOf(Direction)) < 0.0 ? -1.0 : 1.0;
	const double Kept = SideKeptSec > 0.0 ? KeptSide : 0.0;
	double BestTurn = 0.0;
	double BestCost = NoTurnDeg;
	for (const double Side : {Leaning, -Leaning})
	{
		const double Turn = ClearTurnDeg(Direction, Side, Piece);
		const double Cost = Turn - (Side == Kept ? KeepSideBonusDeg : 0.0);
		if (Turn < NoTurnDeg && Cost < BestCost)
		{
			BestCost = Cost;
			BestTurn = Side * Turn;
		}
	}
	if (BestTurn == 0.0)
	{
		WalkRoundCache.bValid = false;
		// A row of stock without a gap is as good as a wall
		PieceAheadCm = IsSquareOn(Direction, Piece) ? Piece.Distance : NoWallCm;
		return FollowWall(Direction, Piece);
	}
	KeptSide = BestTurn > 0.0 ? 1.0 : -1.0;
	SideKeptSec = KeepSideSec;
	const FVector2D Chosen = Rotated(Direction, BestTurn);
	WalkRoundCache = FWalkRoundCache{Piece.GetComponent(), Direction, Chosen, GetActorFeetLocation(), 0.0, true};
	return Chosen;
}

/** Turns the legs along a wall that is met at an angle. Met square on, the wall stops the hero. */
FVector2D UMurimHeroMovementComponent::FollowWall(const FVector2D& Direction, const FHitResult& Wall) const
{
	const FVector2D Normal = FVector2D(Wall.Normal).GetSafeNormal();
	const double Into = -(Direction | Normal);
	const FVector2D Along = Direction + Normal * Into;
	if (Normal.IsZero() || Into <= 0.0 || IsSquareOn(Direction, Wall))
	{
		return Direction;
	}
	return Along.GetSafeNormal();
}

bool UMurimHeroMovementComponent::IsSquareOn(const FVector2D& Direction, const FHitResult& Wall) const
{
	return IntoWall(Direction, Wall) >= (bStandsAtWall ? StandsOnCos : bKeepsAlong ? TurnsToCos : HeadOnCos);
}

/** Two walls meet, and the second one would only send her back or stop her. */
bool UMurimHeroMovementComponent::IsCorner(const FVector2D& Way, const FHitResult& Wall) const
{
	const FVector2D Normal = FVector2D(Wall.Normal).GetSafeNormal();
	const FVector2D Next = AskedWay - Normal * (AskedWay | Normal);
	return FMath::Max(IntoWall(Way, Wall), IntoWall(AskedWay, Wall)) >= HeadOnCos || (Next | Way) <= 0.0;
}

/** How far she can go before a wall stops her. A shut door is one too. */
double UMurimHeroMovementComponent::WallAheadCm(const FMurimHeroIntent& Steered) const
{
	const FMurimHeroMotion& Motion = Model.GetMotion();
	FVector2D Way(Steered.MoveDir.X, Steered.MoveDir.Y);
	if (Way.ContainsNaN() || Way.SizeSquared() < 0.01)
	{
		Way = FVector2D(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y);
	}
	Way = Way.GetSafeNormal();
	if (Way.IsZero())
	{
		return PieceAheadCm;
	}
	FHitResult Wall;
	bool bHit = false;
	const bool bCanReuse = FrameWallCache.bValid && FVector2D::DotProduct(Way, FrameWallCache.Dir) > 0.99999 &&
	                       (FrameWallCache.ReachCm >= WallAheadLookCm - 1e-3 ||
	                        (FrameWallCache.bHit && FrameWallCache.Hit.Distance <= WallAheadLookCm));
	if (bCanReuse)
	{
		bHit = FrameWallCache.bHit;
		Wall = FrameWallCache.Hit;
	}
	else
	{
		bHit = FindWall(Way, WallAheadLookCm, Wall);
		FrameWallCache = FFrameWallCache{Way, WallAheadLookCm, Wall, true, bHit};
	}
	const bool bWall = bHit && Wall.Normal.Z < WallMaxNormalZ &&
	                   (bAlongWall ? IsCorner(Way, Wall) : IsSquareOn(Way, Wall));
	return FMath::Min(PieceAheadCm, bWall ? static_cast<double>(Wall.Distance) : NoWallCm);
}

/** How far she can go the way she already moves. One wall that she only skims leads her on to the next. */
double UMurimHeroMovementComponent::GoesOnCm(double AheadCm) const
{
	if (AheadCm >= NoWallCm)
	{
		return NoWallCm; // Only a wall makes her stop short
	}
	if (PieceAheadCm < NoWallCm)
	{
		return -1.0; // A piece without a way round it is always straight ahead
	}
	const FMurimHeroMotion& Motion = Model.GetMotion();
	FVector2D Way = FVector2D(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y).GetSafeNormal();
	FHitResult Wall;
	for (int32 Look = 0; Look < 2 && !Way.IsZero(); ++Look)
	{
		if (!FindWall(Way, WallAheadLookCm, Wall) || Wall.Normal.Z >= WallMaxNormalZ)
		{
			break;
		}
		const double Into = IntoWall(Way, Wall);
		if (Into >= SkimsCos)
		{
			return Wall.Distance;
		}
		Way = (Way + FVector2D(Wall.Normal).GetSafeNormal() * Into).GetSafeNormal();
	}
	return NoWallCm;
}

// --- What the player sees of a step --------------------------------------------------------------------------------

/** How much the ground should have risen over this move on its even slope. Only the rest of the rise is a step. */
double UMurimHeroMovementComponent::ExpectedClimb(const FVector& MovedCm) const
{
	if (!IsEvenSlope())
	{
		return 0.0;
	}
	const FVector Normal = CurrentFloor.HitResult.ImpactNormal;
	const double Climb = -(MovedCm.X * Normal.X + MovedCm.Y * Normal.Y) / Normal.Z;
	return FMath::Clamp(Climb, FMath::Min(MovedCm.Z, 0.0), FMath::Max(MovedCm.Z, 0.0));
}

/** The corner of a kerb also has a leaning normal. A slope still has the same one a frame later. */
bool UMurimHeroMovementComponent::IsEvenSlope() const
{
	const FVector Normal = CurrentFloor.HitResult.ImpactNormal;
	const bool bFlatContact = CurrentFloor.bLineTrace || (FVector(CurrentFloor.HitResult.Normal) | Normal) > 0.999;
	return CurrentFloor.bBlockingHit && Normal.Z > 0.5 && bFlatContact && (Normal | LastFloorNormal) > 0.9995;
}

void UMurimHeroMovementComponent::SmoothSteps(double DeltaSeconds, const FVector& MovedCm, bool bStayedOnGround)
{
	double Target = 0.0;
	if (bStayedOnGround)
	{
		// She reads a flight long before she is on it. Only the part of the move on its even line climbs like the
		// flight.
		const FMurimHeroStairReading& Reading = Stairs.GetReading();
		const double Moved = FVector2D(MovedCm) | Reading.Way;
		const double OnLine = Reading.OnLineCm(Moved);
		// Beside it she goes with the ground. Next to the flight that is not her floor, which may be one slope under
		// all of its treads, nor the rim that holds her.
		const double BesideShare = Reading.IsNearLine() ? 0.0 : 1.0 - OnLine / FMath::Max(Moved, 1.0e-6);
		const double Climb = OnLine * Reading.LineSlope + BesideShare * ExpectedClimb(MovedCm);
		VisualOffsetCm += Climb - MovedCm.Z;
		// The reading is from before the move. The move brings it up to date.
		Target = Reading.bStairs ? Reading.LineAboveFeetCm + Climb - MovedCm.Z : 0.0;
	}
	VisualOffsetCm = FMath::Lerp(Target, VisualOffsetCm, FMath::Exp(-DeltaSeconds / VisualTauSec));
	VisualOffsetCm = FMath::Clamp(VisualOffsetCm, -MaxVisualOffsetCm, MaxVisualOffsetCm);
	LastFloorNormal = bStayedOnGround ? CurrentFloor.HitResult.ImpactNormal : FVector::UpVector;
}
