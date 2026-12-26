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
constexpr double WallLookSec = 0.10;
constexpr double WallLookMinCm = 12.0;
constexpr double GrazeCm = 1.0;         // The look-ahead body is this much slimmer, so that it never starts in contact
constexpr double HeadOnCos = 0.88;      // Within 28 degrees of square, a wall stops the hero
constexpr double TurnStepDeg = 10.0;
constexpr double MaxTurnDeg = 90.0;
constexpr double NoTurnDeg = 1000.0;
constexpr double PastPieceCm = 40.0;    // A way counts as clear when it leads this far beyond the front of the piece
constexpr double KeepSideBonusDeg = 30.0;
constexpr double MinStepPushCm = 1.0;   // The engine refuses to step onto an edge it has less than 0.15 cm of
constexpr double KeepSideSec = 0.4;
constexpr double VisualTauSec = 0.07;
constexpr double MaxVisualOffsetCm = 48.0;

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
	PerchRadiusThreshold = 12.0f;
	Touched.Reserve(64);
	Configure(FMurimHeroMovementConfig{});
}

void UMurimHeroMovementComponent::Configure(const FMurimHeroMovementConfig& InConfig)
{
	Model.Configure(InConfig);
	Stairs.Configure(InConfig);
	MaxStepHeight = static_cast<float>(InConfig.MaxStepHeightCm);
	SetWalkableFloorAngle(static_cast<float>(InConfig.MaxWalkableSlopeDeg));
	MaxWalkSpeed = static_cast<float>(InConfig.SprintSpeedCmPerSec);
	JumpZVelocity = static_cast<float>(Model.GetJumpSpeedCmPerSec());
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
	VisualOffsetCm = ImpactSpeedCmPerSec = SideKeptSec = KeptSide = EdgeKeptSec = EdgeSide = 0.0;
	LastFloorNormal = FVector::UpVector;
	bForceNextFloorCheck = true;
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
	const bool bWasOnGround = IsMovingOnGround();
	const FVector FromCm = UpdatedComponent->GetComponentLocation();
	const FMurimHeroGround Ground = ReadGround(DeltaSeconds);
	const FMurimHeroIntent Steered = SteerIntent(DeltaSeconds);
	const FMurimHeroMotion& Motion = Model.Step(DeltaSeconds, Steered, Ground);
	Intent.bJumpPressed = false;
	StepVelocity = FVector2D(Model.GetStepVelocity().X, Model.GetStepVelocity().Y);
	if (Motion.bJumpStarted)
	{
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
	Velocity = FVector(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, bOnGround ? 0.0 : Velocity.Z);
	SmoothSteps(DeltaSeconds, MovedCm, bWasOnGround && bOnGround);
	const FQuat Facing = FRotator(0.0, Motion.FacingYawDeg, 0.0).Quaternion();
	MoveUpdatedComponent(FVector::ZeroVector, Facing, false);
}

/** The model has already chosen the speed. The engine adds no friction, braking or acceleration of its own. */
void UMurimHeroMovementComponent::CalcVelocity(float, float, bool, float)
{
	Velocity.X = StepVelocity.X;
	Velocity.Y = StepVelocity.Y;
}

void UMurimHeroMovementComponent::ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations)
{
	ImpactSpeedCmPerSec = FMath::Max(0.0, -Velocity.Z);
	Super::ProcessLanded(Hit, RemainingTime, Iterations);
}

FMurimHeroGround UMurimHeroMovementComponent::ReadGround(double DeltaSeconds)
{
	FMurimHeroGround Ground;
	Ground.bGrounded = IsMovingOnGround();
	if (!Ground.bGrounded)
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

bool UMurimHeroMovementComponent::IsStandingOnObstacle() const
{
	return IsMovingOnGround() && CurrentFloor.bWalkableFloor && IsObstacle(CurrentFloor.HitResult.GetComponent());
}

bool UMurimHeroMovementComponent::IsWalkable(const FHitResult& Hit) const
{
	if (!Super::IsWalkable(Hit))
	{
		return false;
	}
	// A hero who comes down on a chest stands on it. One who walks into it stays on the floor.
	return !IsMovingOnGround() || !IsObstacle(Hit.GetComponent()) || IsStandingOnObstacle();
}

bool UMurimHeroMovementComponent::CanStepUp(const FHitResult& Hit) const
{
	return Super::CanStepUp(Hit) && !IsObstacle(Hit.GetComponent());
}

/**
 * The engine steps up by the length of the move. From a standstill, or along an edge, that is a hair, and it refuses.
 * Lean onto the step by a centimetre instead of standing before it.
 */
bool UMurimHeroMovementComponent::StepUp(const FVector& GravDir, const FVector& Delta, const FHitResult& Hit,
                                         FStepDownResult* OutStepDownResult)
{
	if (Super::StepUp(GravDir, Delta, Hit, OutStepDownResult))
	{
		return true;
	}
	const FVector Into = FVector(-Hit.Normal.X, -Hit.Normal.Y, 0.0).GetSafeNormal();
	const double Push = Delta | Into;
	if (!CanStepUp(Hit) || Into.IsZero() || Push <= 0.0 || Push >= MinStepPushCm)
	{
		return false;
	}
	return Super::StepUp(GravDir, Delta + Into * (MinStepPushCm - Push), Hit, OutStepDownResult);
}

/** The hero has not walked off anything while there is ground within a step under the middle of the body. */
bool UMurimHeroMovementComponent::CheckFall(const FFindFloorResult& OldFloor, const FHitResult& Hit, const FVector& Delta,
                                            const FVector& OldLocation, float RemainingTime, float TimeTick,
                                            int32 Iterations, bool bMustJump)
{
	const float Reach = MaxStepHeight + MAX_FLOOR_DIST;
	const float MiddleRadius = 0.35f * CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FFindFloorResult Under;
	ComputeFloorDist(UpdatedComponent->GetComponentLocation(), Reach, Reach, Under, MiddleRadius);
	if (!Under.IsWalkableFloor())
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

// --- Steering ------------------------------------------------------------------------------------------------------

FMurimHeroIntent UMurimHeroMovementComponent::SteerIntent(double DeltaSeconds)
{
	FMurimHeroIntent Steered = Intent;
	StillSec = FMath::Max(0.0, StillSec - DeltaSeconds);
	SideKeptSec = FMath::Max(0.0, SideKeptSec - DeltaSeconds);
	EdgeKeptSec = FMath::Max(0.0, EdgeKeptSec - DeltaSeconds);
	const FVector2D Wanted(Intent.MoveDir.X, Intent.MoveDir.Y);
	if (StillSec > 0.0)
	{
		Steered.MoveDir = FMurimVec2{};
		Steered.bJumpPressed = false;
		return Steered;
	}
	if (Wanted.ContainsNaN() || Wanted.SizeSquared() < 0.01)
	{
		return Steered;
	}
	FVector2D Direction = TurnAtBounds(Wanted.GetSafeNormal());
	if (IsMovingOnGround())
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
		double Side = FMath::Abs(Turned[Other]) > 0.2 ? FMath::Sign(Turned[Other]) : (EdgeKeptSec > 0.0 ? EdgeSide : Longer);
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
	if (!IsStandingOnObstacle() && FindFurniture(Direction, Reach, Piece))
	{
		const bool bWallFirst = FindWall(Direction, Piece.Distance, Wall) && !IsObstacle(Wall.GetComponent());
		if (!bWallFirst)
		{
			return WalkRound(Direction, Piece);
		}
	}
	const double WallReach = FMath::Max(Speed * WallLookSec, WallLookMinCm);
	if (FindWall(Direction, WallReach, Wall) &&
	    FMurimHeroSurface::Classify(Wall.GetComponent()) != EMurimHeroSurface::Door)
	{
		return FollowWall(Direction, Wall);
	}
	return Direction;
}

bool UMurimHeroMovementComponent::FindWall(const FVector2D& Direction, double ReachCm, FHitResult& OutHit) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const double Radius = Capsule->GetScaledCapsuleRadius() - GrazeCm;
	const double Top = 2.0 * Capsule->GetScaledCapsuleHalfHeight() - 2.0;
	const double Half = FMath::Max(0.5 * (Top - MaxStepHeight - 3.0), Radius);
	const FVector From = GetActorFeetLocation() + FVector(0.0, 0.0, Top - Half);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroWall), false, CharacterOwner);
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	return GetWorld()->SweepSingleByChannel(OutHit, From, From + FVector(Direction * ReachCm, 0.0), FQuat::Identity,
	                                        ECC_Pawn,
	                                        FCollisionShape::MakeCapsule(static_cast<float>(Radius), static_cast<float>(Half)),
	                                        Params, Responses) &&
	       !OutHit.bStartPenetrating;
}

bool UMurimHeroMovementComponent::FindFurniture(const FVector2D& Direction, double ReachCm, FHitResult& OutHit) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const FCollisionShape Body =
	    FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() - static_cast<float>(GrazeCm),
	                                 Capsule->GetScaledCapsuleHalfHeight() - static_cast<float>(GrazeCm));
	const FVector From = UpdatedComponent->GetComponentLocation();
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

double UMurimHeroMovementComponent::ClearTurnDeg(const FVector2D& Direction, double Side, double PieceCm) const
{
	for (double Turn = TurnStepDeg; Turn <= MaxTurnDeg; Turn += TurnStepDeg)
	{
		const FVector2D Way = Rotated(Direction, Side * Turn);
		const double Forward = FMath::Max(FMath::Cos(FMath::DegreesToRadians(Turn)), 0.25);
		const double Reach = FMath::Clamp((PieceCm + PastPieceCm) / Forward, LookMinCm, LookMaxCm);
		FHitResult Hit;
		if (!FindFurniture(Way, Reach, Hit) && !FindWall(Way, FMath::Min(Reach, LookMinCm), Hit))
		{
			return Turn;
		}
	}
	return NoTurnDeg;
}

/** Takes the smaller turn that leads clear, and stays with that side until the piece is behind. */
FVector2D UMurimHeroMovementComponent::WalkRound(const FVector2D& Direction, const FHitResult& Piece)
{
	const double Leaning = (FVector2D(Piece.Normal) | RightOf(Direction)) < 0.0 ? -1.0 : 1.0;
	const double Kept = SideKeptSec > 0.0 ? KeptSide : 0.0;
	double BestTurn = 0.0;
	double BestCost = NoTurnDeg;
	for (const double Side : {Leaning, -Leaning})
	{
		const double Turn = ClearTurnDeg(Direction, Side, Piece.Distance);
		const double Cost = Turn - (Side == Kept ? KeepSideBonusDeg : 0.0);
		if (Turn < NoTurnDeg && Cost < BestCost)
		{
			BestCost = Cost;
			BestTurn = Side * Turn;
		}
	}
	if (BestTurn == 0.0)
	{
		return FollowWall(Direction, Piece); // A row of stock without a gap is as good as a wall
	}
	KeptSide = BestTurn > 0.0 ? 1.0 : -1.0;
	SideKeptSec = KeepSideSec;
	return Rotated(Direction, BestTurn);
}

/** Turns the legs along a wall that is met at an angle. Met square on, the wall stops the hero. */
FVector2D UMurimHeroMovementComponent::FollowWall(const FVector2D& Direction, const FHitResult& Wall) const
{
	const FVector2D Normal = FVector2D(Wall.Normal).GetSafeNormal();
	const double Into = -(Direction | Normal);
	const FVector2D Along = Direction + Normal * Into;
	if (Normal.IsZero() || Into <= 0.0 || Into >= HeadOnCos)
	{
		return Direction;
	}
	return Along.GetSafeNormal();
}

// --- What the player sees of a step --------------------------------------------------------------------------------

/** How much the ground should have risen over this move on its even slope. Only the rest of the rise is a step. */
double UMurimHeroMovementComponent::ExpectedClimb(const FVector& MovedCm) const
{
	const double Distance = MovedCm.Size2D();
	const FMurimHeroStairReading& Reading = Stairs.GetReading();
	if (Reading.bStairs)
	{
		return Distance * Reading.RiseCm / Reading.TreadDepthCm;
	}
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
	return CurrentFloor.bBlockingHit && Normal.Z > 0.5 && (Normal | LastFloorNormal) > 0.9995;
}

void UMurimHeroMovementComponent::SmoothSteps(double DeltaSeconds, const FVector& MovedCm, bool bStayedOnGround)
{
	double Target = 0.0;
	if (bStayedOnGround)
	{
		const FMurimHeroStairReading& Reading = Stairs.GetReading();
		VisualOffsetCm += ExpectedClimb(MovedCm) - MovedCm.Z;
		// The reading is from before the move. Its slope and this move bring it up to date.
		Target = Reading.bStairs ? Reading.LineAboveFeetCm + ExpectedClimb(MovedCm) - MovedCm.Z : 0.0;
	}
	VisualOffsetCm = FMath::Lerp(Target, VisualOffsetCm, FMath::Exp(-DeltaSeconds / VisualTauSec));
	VisualOffsetCm = FMath::Clamp(VisualOffsetCm, -MaxVisualOffsetCm, MaxVisualOffsetCm);
	LastFloorNormal = bStayedOnGround ? CurrentFloor.HitResult.ImpactNormal : FVector::UpVector;
}
