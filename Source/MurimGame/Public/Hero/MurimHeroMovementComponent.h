#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Hero/MurimHeroStairProbe.h"
#include "MurimHeroLocomotionModel.h"
#include "MurimHeroMovementComponent.generated.h"

/** Sweeps the hero through the world with the velocity FMurimHeroLocomotionModel proposes (v0.3.0). */
UCLASS()
class MURIMGAME_API UMurimHeroMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	UMurimHeroMovementComponent();

	void Configure(const FMurimHeroMovementConfig& InConfig);
	/** Intent for the coming frame. A jump press is held until the model has used it. */
	void SetIntent(const FMurimHeroIntent& InIntent);
	void ResetMotion(double FacingYawDeg);

	const FMurimHeroMotion& GetMotion() const { return Model.GetMotion(); }
	const FMurimHeroMovementConfig& GetHeroConfig() const { return Model.GetConfig(); }

	/** The edges of the playable ground. The hero is turned along them, never held against them. */
	void SetPlayableBounds(const FBox2D& InBoundsCm, double InMarginCm);
	/** Stands still for this long whatever the player holds, after a rescue. */
	void HoldStill(double Seconds) { StillSec = Seconds; }
	/** Set speed of the gait in use on the ground under the hero, for telemetry. */
	double GetSetSpeedCmPerSec() const { return Model.GetSetSpeedCmPerSec(Model.GetMotion().Gait); }
	/** Speed asked of the world over the last frame. Moving much slower than this is a snag. */
	double GetProposedSpeedCmPerSec() const { return StepVelocity.Size(); }
	const FMurimHeroStairReading& GetStairReading() const { return Stairs.GetReading(); }
	/** How far the visible body is from the capsule, so that a step up does not show as a jump. */
	double GetVisualOffsetCm() const { return VisualOffsetCm; }
	/** The capsule hovers this far above the floor. */
	static constexpr double FloorGapCm = 2.15;

	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	virtual bool IsWalkable(const FHitResult& Hit) const override;
	virtual bool CanStepUp(const FHitResult& Hit) const override;
	virtual void ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations) override;

protected:
	virtual void ControlledCharacterMove(const FVector& InputVector, float DeltaSeconds) override;

private:
	struct FObstacle
	{
		FHitResult Hit;
		double AlongCm = 0.0; // To the front of the obstacle from the middle of the body
		double LeftCm = 0.0;  // Its reach across the way, negative to the left
		double RightCm = 0.0;
		bool bSmall = false;  // One placed piece with two ends to walk round
	};

	FMurimHeroGround ReadGround(double DeltaSeconds);
	FMurimHeroIntent SteerIntent(double DeltaSeconds);
	FVector2D TurnAtBounds(const FVector2D& Direction) const;
	FVector2D SteerPast(const FVector2D& Direction);
	bool FindObstacle(const FVector2D& Direction, double ReachCm, double BottomCm, FObstacle& Out) const;
	void MeasureObstacle(const FVector2D& Direction, FObstacle& Obstacle) const;
	FVector2D WalkRound(const FVector2D& Direction, const FObstacle& Obstacle);
	FVector2D FollowWall(const FVector2D& Direction, const FObstacle& Obstacle) const;
	bool IsStandingOnObstacle() const;
	void SmoothSteps(double DeltaSeconds, const FVector& MovedCm, bool bStayedOnGround);
	double ExpectedClimb(const FVector& MovedCm) const;

	FMurimHeroLocomotionModel Model;
	FMurimHeroIntent Intent;
	FMurimHeroStairProbe Stairs;
	FVector2D StepVelocity = FVector2D::ZeroVector;
	FBox2D PlayableBounds = FBox2D(ForceInit);
	double BoundsMarginCm = 600.0;
	double VisualOffsetCm = 0.0;
	double ImpactSpeedCmPerSec = 0.0;
	double StillSec = 0.0;
	double SideKeptSec = 0.0;
	double KeptSide = 0.0; // The side taken past an obstacle. Kept until it is behind
};
