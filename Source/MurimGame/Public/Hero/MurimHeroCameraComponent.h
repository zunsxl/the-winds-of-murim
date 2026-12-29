#pragma once

#include "Camera/CameraComponent.h"
#include "CoreMinimal.h"
#include "Engine/HitResult.h"
#include "Engine/OverlapResult.h"
#include "MurimHeroCameraModel.h"
#include "MurimHeroCameraComponent.generated.h"

class AMurimHeroCharacter;
class UMaterialInstanceDynamic;
class UMeshComponent;
class USkeletalMesh;

/** Shoulder camera of the hero. Measures the room, sweeps the lens and fades what hides the hero (v0.3.0). */
UCLASS()
class MURIMGAME_API UMurimHeroCameraComponent : public UCameraComponent
{
	GENERATED_BODY()

public:
	UMurimHeroCameraComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetCameraView(float DeltaTime, FMinimalViewInfo& DesiredView) override;

	void Configure(const FMurimHeroCameraConfig& InConfig);
	/** The player's saved settings arrive here by themselves in play. A script or test may set its own. */
	void SetOptions(const FMurimHeroCameraOptions& InOptions);
	void SnapBehindHero(double YawDeg);

	/** Look input for the coming frame, in raw mouse counts with screen down positive. Adds up until used. */
	void AddLookCounts(double XCounts, double YCounts);
	/** Moves the lens to the other shoulder and saves the choice. */
	void RequestShoulderSwap();
	/** Called by the hero once the body has moved, every frame that is not paused. */
	void StepCamera(double DeltaSeconds);

	/** Yaw that movement input is relative to, with this frame's pending look input included. */
	double GetInputYawDeg() const;
	/** Looks down the lane of the lens for a flight of steps, and how many of them lie before the hero. */
	static constexpr int32 LaneLooks = 36;
	static constexpr int32 LaneAhead = 20;

	const FMurimHeroCameraPose& GetPose() const
	{
		return Model.GetPose();
	}

#if !UE_BUILD_SHIPPING
	int32 GetOpenEnvelopeHitCount() const
	{
		return OpenEnvelopeHitCount;
	}
	int32 GetOpenEnvelopeRollbackCount() const
	{
		return OpenEnvelopeRollbackCount;
	}
#endif

private:
	AMurimHeroCharacter* GetHero() const;
	FVector GetDrawnFeetCm(const AMurimHeroCharacter& Hero) const;
	void ApplySavedOptions();

	static constexpr int32 MostLooksAFrame = 8;

	/** Bundles one StepCamera frame's motion & look delta to keep helper signatures compact. */
	struct FFrameStepArgs
	{
		FVector From = FVector::ZeroVector;
		FVector Feet = FVector::ZeroVector;
		int32 Looks = 1;
		double TotalXCounts = 0.0;
		double TotalYCounts = 0.0;
		FMurimHeroMotion Motion;
	};

	/** Recorded substep rays for exact expanded-envelope open-air verification across all substeps of a frame. */
	struct FOpenEnvelope
	{
		FVector SweepFrom[MostLooksAFrame] = {};
		FVector SweepPast[MostLooksAFrame] = {};
		FVector SideP0[MostLooksAFrame] = {};
		FVector SideP1[MostLooksAFrame] = {};
		FVector SideDir[MostLooksAFrame] = {};
		FVector LaneFeet[MostLooksAFrame] = {};
		FVector LaneForward[MostLooksAFrame] = {};
		FVector LaneAside[MostLooksAFrame] = {};
		FVector LastFollowCm = FVector::ZeroVector;
		FVector LastLensCm = FVector::ZeroVector;
		double LastWholeCm = 0.0;
		int32 Count = 0;
	};

	void LookOnce(double DeltaSeconds, FMurimHeroCameraInput& Input);
	void StepSubstepLoop(double DeltaSeconds, const FFrameStepArgs& Args, bool bSwap);
	bool TryStepOpenEnvelope(double DeltaSeconds, const FFrameStepArgs& Args);
	bool DryRunOpenSubsteps(double DeltaSeconds, const FFrameStepArgs& Args, FOpenEnvelope& OutEnv);
	bool VerifyOpenEnvelope(const FOpenEnvelope& Env);
	bool IsRayClearWithRadius(const FVector& StartCm, const FVector& EndCm, double RadiusCm);
	bool IsSideCorridorClear(const FVector& MidP0, const FVector& MidP1, const FVector& MidSide, double RadiusCm);
	bool CanReuseFrameSpace(const FMurimHeroCameraInput& Input) const;
	FMurimHeroCameraSpace ResolveFrameSpace(const FMurimHeroCameraInput& Input);
	bool CanReuseFrameSweep(const FMurimHeroCameraPose& Pose, bool bAsksUsual) const;
	void ResolveFrameSweep(const FMurimHeroCameraPose& Pose, double& OutSweptCm, double& OutUsualCm);
	FMurimHeroCameraSpace MeasureSpace(const FMurimHeroCameraInput& Input);
	bool IsInsideBuilding(const FVector& PointCm);
	double MeasureSideRoom(const FVector& ChestCm, const FVector& Back, const FVector& Side);
	/** A stretch of regular treads in the lane, by the looks at its two ends. */
	struct FTreadRun
	{
		int32 First = 0;
		int32 Last = 0;
		int32 Rises = 0;
	};
	/** The flight as her own legs report it, seen along the view. */
	struct FOwnStairs
	{
		double Tan = 0.0;    // Along the view, positive where it falls ahead
		double Along = 0.0;  // 1 while she goes where the view looks
		double LeadCm = 0.0; // How far before its first step a flight counts
		bool bStraight = false;
		bool bSeen = false; // The lane has found it too
	};
	FOwnStairs ReadOwnStairs(const FMurimHeroMotion& Motion, const FVector& Forward) const;
	bool LookDownLaneCached(const FVector& FeetCm, const FVector& Forward, const FVector& Aside);
	bool LookDownLane(const FVector& FeetCm, const FVector& Forward, const FVector& Aside);
	FTreadRun NextTreads(int32& Index) const;
	FMurimHeroCameraSpace FitTreads(const FTreadRun& Run) const;
	double HighestInLane() const;
	double LowestInLane() const;
	bool IsFlight(const FTreadRun& Run) const;
	bool IsLowFlight(const FTreadRun& Run) const;
	bool IsOnUnseenFlight(const FOwnStairs& Own, const FMurimHeroCameraSpace& Space) const;
	void WeighFlight(const FTreadRun& Run, FOwnStairs& Own, FMurimHeroCameraSpace& Space) const;
	void KeepTighterFlight(double Tan, double LiftCm, FMurimHeroCameraSpace& Space) const;
	void MeasureStairs(const FMurimHeroCameraInput& Input, const FVector& FeetCm, const FVector& Forward,
	                   const FVector& Aside, FMurimHeroCameraSpace& Space);
	double GroundHeightAt(const FVector& PointCm, double FeetZCm, double TopCm, double BottomCm);
	/** How far the probe's centre can go from Start toward End before a wall, floor, roof or door stops it. */
	double SweepClear(const FVector& StartCm, const FVector& EndCm);
	double SweepShape(const FVector& StartCm, const FVector& EndCm, bool bDrawn);

	void LeaveClutterAtRest(double DeltaSeconds, double SweptCm);
	double FindRoomOnTheWay(const FVector& PlaceCm, double SweptCm);
	bool IsClutterDrawnAt(const FVector& LensCm);

#if !UE_BUILD_SHIPPING
	/** What the last look of a frame decided, kept until that frame has been drawn. */
	struct FLensCheck
	{
		FVector FeetCm = FVector::ZeroVector;
		FVector FollowCm = FVector::ZeroVector;
		FVector LensCm = FVector::ZeroVector;
		double WholeCm = 0.0;                              // Follow point to the wanted lens
		double SweptCm = 0.0;                              // Clear by the sweep
		double ReachCm = 0.0;                              // In use
		TWeakObjectPtr<const UPrimitiveComponent> Stopper; // The nearest hit that stops the lens
		FVector StopperNormal = FVector::ZeroVector;
		bool bStartedInside = false;
		uint64 Frame = 0;
	};

	void ReportDrawnLens();
	void WriteLensStretch();
	FString DescribeTouch(const FVector& DrawnCm, UPrimitiveComponent& Touched, double& OutGapCm) const;
	void NoteStopper(const FHitResult* Hit);

	FLensCheck LensCheck;
	FString LensStretch; // The worst frame of the stretch that is under way
	double LensStretchGapCm = 0.0;
	double LensStretchSec = 0.0;
	double LastFrameSec = 0.0;
	int32 LensStretchFrames = 0;
	int32 OpenEnvelopeHitCount = 0;
	int32 OpenEnvelopeRollbackCount = 0;
#endif

	void RefreshFadeTargets(const AMurimHeroCharacter& Hero);
	void ApplyHeroOpacity(double Opacity);
	void SetBodyDrawn(bool bDraw);

	/** Per-frame substep query cache; reset at the start of every StepCamera call. */
	struct FFrameCache
	{
		bool bIndoors = false;
		bool bStationary = false;
		bool bHasSpace = false;
		double SpaceYawDeg = 0.0;
		double SpacePitchDeg = 0.0;
		double SpaceWantedDistCm = 0.0;
		bool bSpaceLeft = false;
		FMurimHeroCameraSpace Space;

		bool bHasLane = false;
		bool bLaneResult = false;
		FVector LaneFeetCm = FVector::ZeroVector;
		FVector LaneForward = FVector::ForwardVector;
		FVector LaneAsideCm = FVector::ZeroVector;

		bool bHasSweep = false;
		bool bSweepAsksUsual = false;
		FVector SweepFollowCm = FVector::ZeroVector;
		FVector SweepWallLensCm = FVector::ZeroVector;
		FVector SweepUsualFollowCm = FVector::ZeroVector;
		FVector SweepUsualLensCm = FVector::ZeroVector;
		double SweptCm = 0.0;
		double UsualCm = -1.0;
	};

	FMurimHeroCameraModel Model;
	FFrameCache FrameCache;
	double PendingXCounts = 0.0;
	double PendingYCounts = 0.0;
	bool bPendingSwap = false;
	double LaneCm[LaneLooks] = {}; // Ground under the lane, above her feet
	FVector MoveCmPerSec = FVector::ZeroVector;
	TOptional<FVector> LastFeetCm; // Where the last frame left the hero
	FVector LastPlaceCm = FVector::ZeroVector;
	TOptional<FVector> SearchedAtCm; // This rest has been looked at from here
	double RestNudgeCm = 0.0;
	FDelegateHandle SettingsChangedHandle;

	// Kept between frames so that a query does not allocate
	TArray<FHitResult> Hits;
	TArray<FOverlapResult> Overlaps;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> FadeMaterials;

	TArray<TWeakObjectPtr<UMeshComponent>> FadeMeshes;
	TWeakObjectPtr<USkeletalMesh> FadeSource;
	double ShownOpacity = 1.0;
	bool bBodyDrawn = true;
};
