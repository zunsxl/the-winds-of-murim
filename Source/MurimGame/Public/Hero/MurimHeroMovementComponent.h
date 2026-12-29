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

	const FMurimHeroMotion& GetMotion() const
	{
		return Model.GetMotion();
	}
	const FMurimHeroMovementConfig& GetHeroConfig() const
	{
		return Model.GetConfig();
	}

	/** The edges of the playable ground. The hero is turned along them, never held against them. */
	void SetPlayableBounds(const FBox2D& InBoundsCm, double InMarginCm);
	/** Stands still for this long whatever the player holds, after a rescue. */
	void HoldStill(double Seconds)
	{
		StillSec = Seconds;
	}
	/** Set speed of the gait in use on the ground under the hero, for telemetry. */
	double GetSetSpeedCmPerSec() const
	{
		return Model.GetSetSpeedCmPerSec(Model.GetMotion().Gait);
	}
	/** Speed asked of the world over the last frame. Moving much slower than this is a snag. */
	double GetProposedSpeedCmPerSec() const
	{
		return StepVelocity.Size();
	}
	/**
	 * The nearest real floor with room for the body, never the top of furniture, up to a step above these feet or a
	 * storey below. With bWalkThere the body also has to be able to walk over to it from here.
	 */
	bool FindFreeFloor(const FVector& FeetCm, const FVector2D& Prefer, bool bWalkThere, FVector& OutFeetCm) const;
	/** Level all round the feet and above this height: no kerb, tread or sill. For a place to come back to. */
	bool StandsOnLevelGround(double LowestZCm) const;
	/** No drop deeper than this within the distance. Walls and steps up do not matter. */
	bool IsEdgeFar(double AwayCm, double DropCm, double LowestZCm) const;
	/** True while the hero stands on a piece of furniture and is on the way off it. */
	bool IsLeavingPiece() const
	{
		return bOnPiece || GlideLeftSec > 0.0;
	}
	/** True once if there was no way down from a piece. The hero then has to go back to safe ground. */
	bool ConsumeRescueRequest();
	const FMurimHeroStairReading& GetStairReading() const
	{
		return Stairs.GetReading();
	}
	/** How far the visible body is from the capsule, so that a step up does not show as a jump. */
	double GetVisualOffsetCm() const
	{
		return VisualOffsetCm;
	}
	/** Clear corridor distance already verified ahead of the hero this frame along her facing, or 0 if unknown. */
	double GetOpenAheadCm() const
	{
		return OpenAheadCm;
	}
	/** The capsule hovers this far above the floor. */
	static constexpr double FloorGapCm = 2.15;

	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	virtual bool IsWalkable(const FHitResult& Hit) const override;
	virtual bool CanStepUp(const FHitResult& Hit) const override;
	virtual bool StepUp(const FVector& GravDir, const FVector& Delta, const FHitResult& Hit,
	                    FStepDownResult* OutStepDownResult = nullptr) override;
	virtual bool CheckFall(const FFindFloorResult& OldFloor, const FHitResult& Hit, const FVector& Delta,
	                       const FVector& OldLocation, float RemainingTime, float TimeTick, int32 Iterations,
	                       bool bMustJump) override;
	virtual bool ShouldCatchAir(const FFindFloorResult& OldFloor, const FFindFloorResult& NewFloor) override;
	virtual void HandleImpact(const FHitResult& Hit, float TimeSlice = 0.0f,
	                          const FVector& MoveDelta = FVector::ZeroVector) override;
	virtual void ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations) override;

protected:
	virtual void ControlledCharacterMove(const FVector& InputVector, float DeltaSeconds) override;
	virtual FVector ComputeGroundMovementDelta(const FVector& Delta, const FHitResult& RampHit,
	                                           const bool bHitFromLineTrace) const override;

private:
	/** Let down onto the edge of a slab whose side leans in under its top. */
	bool RestsOnEdge(const FHitResult& Hit) const;
	FMurimHeroGround ReadGround(double DeltaSeconds);
	FMurimHeroIntent SteerIntent(double DeltaSeconds);
	FVector2D TurnAtBounds(const FVector2D& Direction);
	double RoomToEdge(int32 Axis, double Sign) const;
	FVector2D SteerPast(const FVector2D& Direction);
	FVector2D WalkRound(const FVector2D& Direction, const FHitResult& Piece);
	/** Smallest turn to this side, in degrees, that leads clear of the furniture and is not walled off. While the side
	   is still open, one that ends in a pocket behind the piece counts for more, so that the other side wins if it goes
	   on. */
	double ClearTurnDeg(const FVector2D& Direction, double Side, const FHitResult& Piece) const;
	/** True if nothing blocks the wanted way for this far from a place to the side. */
	bool GoesOnFrom(const FVector2D& Aside, const FVector2D& Direction, double ReachCm) const;
	FVector2D FollowWall(const FVector2D& Direction, const FHitResult& Wall) const;
	double EdgeReachCm() const;
	FVector2D BesidePost(const FVector2D& Direction, const FHitResult& Post) const;
	bool PassEdge(FVector2D& InOutWay) const;
	bool PassEdgeWithHit(FVector2D& InOutWay, const FHitResult& Edge) const;
	bool TryReuseWalkRound(const FVector2D& Direction, const FHitResult& Piece, FVector2D& OutWay) const;
	bool IsSquareOn(const FVector2D& Direction, const FHitResult& Wall) const;
	bool IsCorner(const FVector2D& Way, const FHitResult& Wall) const;
	double WallAheadCm(const FMurimHeroIntent& Steered);
	void UpdateOpenAhead(const FMurimHeroGround& Ground, const FMurimHeroMotion& Motion);
	/** The first thing ahead that is too tall to step on. */
	bool FindWall(const FVector2D& Direction, double ReachCm, FHitResult& OutHit,
	              const FVector2D& Aside = FVector2D::ZeroVector) const;
	/** The first piece of furniture or plant the body would touch, seen past sills, steps and slopes. */
	bool FindFurniture(const FVector2D& Direction, double ReachCm, FHitResult& OutHit,
	                   const FVector2D& Aside = FVector2D::ZeroVector) const;
	enum class EFooting : uint8
	{
		None,
		Floor,
		Piece,
		Wedged
	};
	EFooting GetFooting() const;
	void SetOnPiece(bool bNow);
	FMurimHeroIntent StepOffIntent();
	void WatchFooting(double DeltaSeconds);
	/** Held up by the rim of a piece, whatever floor the engine finds further down. */
	bool RestsOnPiece() const;
	void BeginGlide();
	void StepGlide(double DeltaSeconds);
	struct FEdgeRayResult
	{
		double AwayRim = UE_BIG_NUMBER;
		double AwayAny = UE_BIG_NUMBER;
	};
	struct FEdgeSampleSet
	{
		FVector Dirs[10] = {};
		FEdgeRayResult Rays[10];
		int32 Count = 0;
		int32 NearestIdx = 0;
		bool bNarrowGap = false;
	};
	void StepBackFromEdge(double DeltaSeconds);
	bool FindWayBack(FVector2D& OutBackCm) const;
	bool IsHeldBesideMiddle(FHitResult& OutRim, double& OutMiddleZ) const;
	FEdgeRayResult MeasureEdgeAlong(const FVector& Way, const FHitResult& Rim, double MiddleZ) const;
	FEdgeSampleSet SampleEdgesAround(const FHitResult& Rim, double MiddleZ) const;
	bool MoveAtRest(const FVector2D& AsideCm, double PastCm);
	double SunkCm(double OutCm) const;
	/** Height of the ground beside the feet, above them. False if there is none within the drop. */
	bool GroundBeside(const FVector& Aside, double DropCm, double& OutAboveFeetCm) const;
	bool HasFreeFloorAt(const FVector& FeetCm, const FVector& Aside, FVector& OutFeetCm) const;
	bool IsWayThere(const FVector& FeetCm, const FVector& Aside, bool bWalkThere) const;
	void SmoothSteps(double DeltaSeconds, const FVector& MovedCm, bool bStayedOnGround);
	double ExpectedClimb(const FVector& MovedCm) const;
	bool IsEvenSlope() const;
	/** Ground near the middle of the body, for the moments when everything straight below is the bevel of a joint. */
	bool FindFloorNearMiddle(FFindFloorResult& OutFloor) const;

	FMurimHeroLocomotionModel Model;
	FMurimHeroIntent Intent;
	FMurimHeroStairProbe Stairs;
	FVector2D StepVelocity = FVector2D::ZeroVector;
	FBox2D PlayableBounds = FBox2D(ForceInit);
	double BoundsMarginCm = 600.0;
	double VisualOffsetCm = 0.0;
	double ImpactSpeedCmPerSec = 0.0;
	double StillSec = 0.0;
	FVector2D AskedWay = FVector2D::ZeroVector; // Before the steering
	bool bAlongWall = false;
	bool bStandsAtWall = false; // With the key held
	FVector2D AlongKept = FVector2D::ZeroVector; // The way along the last wall, for a moment
	double AlongKeptSec = 0.0;
	double PieceAheadCm = 0.0; // Free way to a piece that she stands square to and that has no way round
	double SideKeptSec = 0.0;
	double KeptSide = 0.0; // The side taken past an obstacle. Kept until it is behind
	double EdgeKeptSec = 0.0;
	double EdgeSide = 0.0; // The way taken along the edge of the map
	// Furniture is no place to stay. bOnPiece makes its top walkable for as long as it takes to step off.
	bool bOnPiece = false;
	double SincePieceSec = 1.0e3; // Since something held the hero up that was furniture
	bool bSteppingUp = false;
	bool bHasExit = false;
	bool bRescueWanted = false;
	FVector ExitFeetCm = FVector::ZeroVector;
	double PieceSec = 0.0;
	FVector FallAnchorCm = FVector::ZeroVector; // A fall that stays near here is no fall
	double FallStuckSec = 0.0;
	FVector GlideFromCm = FVector::ZeroVector;
	double GlideLeftSec = 0.0;
	/** Back from the edge of a drop, once she has come to rest there. Any key ends it. */
	struct FStepBack
	{
		FVector2D FromCm = FVector2D::ZeroVector;
		FVector2D ToCm = FVector2D::ZeroVector;
		FVector2D LookedAtCm = FVector2D::ZeroVector;
		double DoneSec = 0.0;
		double LengthSec = 0.0; // 0 while there is none
		int32 Count = 0;
		bool bLooked = false;
	};
	FStepBack StepBack;
	/** Per-frame forward wall sweep cache shared between SteerPast, PassEdge, WallAheadCm, and GiveWay. */
	struct FFrameWallCache
	{
		FVector2D Dir = FVector2D::ZeroVector;
		double ReachCm = 0.0;
		FHitResult Hit;
		bool bValid = false;
		bool bHit = false;
	};
	FFrameWallCache FrameWallCache;
	double OpenAheadCm = 0.0;
	/** Short-lived steer-around decision cache to avoid repeating 30-80 WalkRound capsule sweeps every frame. */
	struct FWalkRoundCache
	{
		TWeakObjectPtr<const UPrimitiveComponent> PieceComp;
		FVector2D InputDir = FVector2D::ZeroVector;
		FVector2D SteeredDir = FVector2D::ZeroVector;
		FVector AnchorFeetCm = FVector::ZeroVector;
		double AgeSec = 0.0;
		bool bValid = false;
	};
	FWalkRoundCache WalkRoundCache;
	FVector LastFloorNormal = FVector::UpVector;
	mutable TArray<FHitResult> Touched; // Kept, so that looking ahead allocates nothing once it is warm
};
