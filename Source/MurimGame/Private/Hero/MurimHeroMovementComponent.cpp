#include "Hero/MurimHeroMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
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
constexpr double LowProbeCm = 16.0;     // Above this a piece of furniture is in the way
constexpr double HeadOnCos = 0.88;      // Within 28 degrees of square, a wall stops the hero
constexpr double SideRoomCm = 5.0;
constexpr double MaxDetourCm = 170.0;   // Further than this to the side is not walking past something
constexpr double MaxSteerDeg = 80.0;
constexpr double KeepSideBonusCm = 30.0;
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
	VisualOffsetCm = ImpactSpeedCmPerSec = SideKeptSec = KeptSide = 0.0;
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

// --- Steering ------------------------------------------------------------------------------------------------------

FMurimHeroIntent UMurimHeroMovementComponent::SteerIntent(double DeltaSeconds)
{
	FMurimHeroIntent Steered = Intent;
	StillSec = FMath::Max(0.0, StillSec - DeltaSeconds);
	SideKeptSec = FMath::Max(0.0, SideKeptSec - DeltaSeconds);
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

/** Near the edge of the map the outward part of the way fades, so the hero comes round to walk along it. */
FVector2D UMurimHeroMovementComponent::TurnAtBounds(const FVector2D& Direction) const
{
	if (!PlayableBounds.bIsValid)
	{
		return Direction;
	}
	const FVector2D At(UpdatedComponent->GetComponentLocation());
	const FVector2D Centre = PlayableBounds.GetCenter();
	FVector2D Turned = Direction;
	for (int32 Axis = 0; Axis < 2; ++Axis)
	{
		const double Outward = Turned[Axis] > 0.0 ? 1.0 : -1.0;
		const double Room = Outward > 0.0 ? PlayableBounds.Max[Axis] - At[Axis] : At[Axis] - PlayableBounds.Min[Axis];
		const double Allowed = FMath::Clamp((Room - 0.2 * BoundsMarginCm) / (0.8 * BoundsMarginCm), 0.0, 1.0);
		if (FMath::Abs(Turned[Axis]) <= Allowed)
		{
			continue;
		}
		const int32 Other = 1 - Axis;
		const double Inward = At[Other] > Centre[Other] ? -1.0 : 1.0;
		const double Side = FMath::Abs(Turned[Other]) > 0.2 ? FMath::Sign(Turned[Other]) : Inward;
		Turned[Axis] = Outward * Allowed;
		Turned[Other] = Side * FMath::Sqrt(1.0 - Allowed * Allowed);
	}
	return Turned.GetSafeNormal();
}

FVector2D UMurimHeroMovementComponent::SteerPast(const FVector2D& Direction)
{
	const double Speed = Model.GetMotion().SpeedCmPerSec;
	FObstacle Obstacle;
	const double Reach = FMath::Clamp(Speed * LookSec, LookMinCm, LookMaxCm);
	if (FindObstacle(Direction, Reach, LowProbeCm, Obstacle) && IsObstacle(Obstacle.Hit.GetComponent()))
	{
		MeasureObstacle(Direction, Obstacle);
		return Obstacle.bSmall ? WalkRound(Direction, Obstacle) : FollowWall(Direction, Obstacle);
	}
	const double WallReach = FMath::Max(Speed * WallLookSec, WallLookMinCm);
	if (FindObstacle(Direction, WallReach, MaxStepHeight + 3.0, Obstacle) &&
	    FMurimHeroSurface::Classify(Obstacle.Hit.GetComponent()) != EMurimHeroSurface::Door)
	{
		return FollowWall(Direction, Obstacle);
	}
	return Direction;
}

bool UMurimHeroMovementComponent::FindObstacle(const FVector2D& Direction, double ReachCm, double BottomCm,
                                               FObstacle& Out) const
{
	const UCapsuleComponent* Capsule = CharacterOwner->GetCapsuleComponent();
	const double Radius = Capsule->GetScaledCapsuleRadius() - 1.0;
	const double Top = 2.0 * Capsule->GetScaledCapsuleHalfHeight() - 2.0;
	const double Half = FMath::Max(0.5 * (Top - BottomCm), Radius);
	const FVector From = GetActorFeetLocation() + FVector(0.0, 0.0, Top - Half);
	const FVector To = From + FVector(Direction * ReachCm, 0.0);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroSteer), false, CharacterOwner);
	const FCollisionShape Shape =
	    FCollisionShape::MakeCapsule(static_cast<float>(Radius), static_cast<float>(Half));
	const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
	if (!GetWorld()->SweepSingleByChannel(Out.Hit, From, To, FQuat::Identity, ECC_Pawn, Shape, Params, Responses) ||
	    Out.Hit.bStartPenetrating)
	{
		return false;
	}
	Out.AlongCm = Out.Hit.Distance + Radius;
	return true;
}

/** How far the placed piece reaches to each side of the way, from its own box. */
void UMurimHeroMovementComponent::MeasureObstacle(const FVector2D& Direction, FObstacle& Obstacle) const
{
	const UStaticMeshComponent* Component = Cast<UStaticMeshComponent>(Obstacle.Hit.GetComponent());
	const UStaticMesh* Mesh = Component ? Component->GetStaticMesh() : nullptr;
	if (!Mesh)
	{
		return;
	}
	FTransform Place = Component->GetComponentTransform();
	const UInstancedStaticMeshComponent* Batch = Cast<UInstancedStaticMeshComponent>(Component);
	if (Batch && !Batch->GetInstanceTransform(Obstacle.Hit.Item, Place, true))
	{
		return;
	}
	const FBox Box = Mesh->GetBoundingBox();
	const FVector2D Right = RightOf(Direction);
	const FVector2D At(UpdatedComponent->GetComponentLocation());
	Obstacle.LeftCm = TNumericLimits<double>::Max();
	Obstacle.RightCm = -Obstacle.LeftCm;
	for (int32 Corner = 0; Corner < 4; ++Corner)
	{
		const FVector Local((Corner & 1) ? Box.Max.X : Box.Min.X, (Corner & 2) ? Box.Max.Y : Box.Min.Y, Box.Min.Z);
		const double Across = FVector2D::DotProduct(FVector2D(Place.TransformPosition(Local)) - At, Right);
		Obstacle.LeftCm = FMath::Min(Obstacle.LeftCm, Across);
		Obstacle.RightCm = FMath::Max(Obstacle.RightCm, Across);
	}
	Obstacle.bSmall = true;
}

FVector2D UMurimHeroMovementComponent::WalkRound(const FVector2D& Direction, const FObstacle& Obstacle)
{
	const double Radius = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius() + SideRoomCm;
	const double Shifts[] = {Obstacle.LeftCm - Radius, Obstacle.RightCm + Radius};
	const double Kept = SideKeptSec > 0.0 ? KeptSide : 0.0;
	const auto Cost = [&](int32 Side)
	{ return FMath::Abs(Shifts[Side]) - ((Side == 1) == (Kept > 0.0) && Kept != 0.0 ? KeepSideBonusCm : 0.0); };
	const int32 Best = Cost(1) < Cost(0) ? 1 : 0;
	for (const int32 Side : {Best, 1 - Best})
	{
		const double Shift = Shifts[Side];
		if (FMath::Abs(Shift) > MaxDetourCm)
		{
			continue;
		}
		const double Angle = FMath::RadiansToDegrees(FMath::Atan2(Shift, FMath::Max(Obstacle.AlongCm - 0.5 * Radius, 1.0)));
		const FVector2D Way = Rotated(Direction, FMath::Clamp(Angle, -MaxSteerDeg, MaxSteerDeg));
		FObstacle Next;
		const double Clear = FMath::Min(FMath::Abs(Shift), LookMinCm);
		const bool bBlocked = FindObstacle(Way, Clear, LowProbeCm, Next) &&
		                      Next.Hit.Distance < 0.6 * Clear &&
		                      (-FVector2D(Next.Hit.Normal) | Way) > 0.5;
		if (!bBlocked)
		{
			KeptSide = Side == 1 ? 1.0 : -1.0;
			SideKeptSec = KeepSideSec;
			return Way;
		}
	}
	return FollowWall(Direction, Obstacle);
}

/** Turns the legs along a wall that is met at an angle. Met square on, the wall stops the hero. */
FVector2D UMurimHeroMovementComponent::FollowWall(const FVector2D& Direction, const FObstacle& Obstacle) const
{
	const FVector2D Normal = FVector2D(Obstacle.Hit.Normal).GetSafeNormal();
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
	const FVector Normal = CurrentFloor.HitResult.ImpactNormal;
	return CurrentFloor.bBlockingHit && Normal.Z > 0.5 ? -(MovedCm.X * Normal.X + MovedCm.Y * Normal.Y) / Normal.Z : 0.0;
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
}
