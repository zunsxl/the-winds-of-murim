#include "Hero/MurimHeroCameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroSurface.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Settings/MurimUserSettings.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
const FName HeroOpacityParam(TEXT("HeroOpacity"));

// At 95 degrees on a 21:9 screen the corner of the picture sits 1.9 times the near plane away. 8 cm keeps it at 15 cm,
// inside the 18 cm probe. Unreal's own 10 cm would put it 19 cm out, in the wall.
constexpr float NearClipCm = 8.0f;

// 1/30, 1/60 and 1/120 s all share these moments. A hitch past eight looks takes longer ones
constexpr double LooksPerSec = 120.0;
constexpr int32 MostLooksAFrame = 8;

// The picture's corner is 13 cm from the lens at 75 degrees. No wall may be nearer than this
constexpr float LensRoomCm = 16.0f;
constexpr double BackStepCm = 2.0;
constexpr int32 MostBackSteps = 16;

constexpr double RestCmPerSec = 20.0; // Slower than any step she takes
constexpr double SearchStepCm = 4.0;
constexpr double SearchReachCm = 240.0;
constexpr double SearchAgainCm = 5.0;

constexpr double SideProbeCm = 100.0; // A little past the widest offset
constexpr double OpenSideCm = 1000.0;
constexpr double ProbeSkinCm = 1.0;
constexpr double GrazingDot = 0.05;    // A surface the lane only slides along takes no room from it
constexpr double LookBehindCm = 160.0; // Past the lens, for a hero who runs toward it and brings a jamb up behind

constexpr double StairNearCm = 75.0;
constexpr double StairFarCm = 150.0;
constexpr double StairProbeTopCm = 170.0;
constexpr double StairProbeBottomCm = -30.0;
constexpr double StairFaintCm = 25.0; // Ground this much higher at StairFarCm starts to count as a flight behind
constexpr double StairSureCm = 75.0;
constexpr double StairLeastCm = 8.0;
constexpr double StairTooSteepCm = 140.0; // A wall or a ledge
constexpr double FootMiddleCm = 225.0;
constexpr double FootEndCm = 300.0;
constexpr double FootProbeTopCm = 230.0;
constexpr double FootFaintCm = 70.0; // A flight this high at FootEndCm starts to reach the view at rest
constexpr double FootSureCm = 120.0;
constexpr double StairSteepestCm = 67.0; // Most that a flight climbs in 75 cm

constexpr double HiddenOpacity = 0.01;

FVector ToLensVector(const FMurimVec3& V)
{
	return FVector(V.X, V.Y, V.Z);
}

FVector ViewForward(const FMurimHeroCameraPose& Pose)
{
	return FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0).Vector();
}

FCollisionObjectQueryParams SolidObjects()
{
	FCollisionObjectQueryParams Objects(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objects.AddObjectTypesToQuery(ECC_MurimDoorLeaf);
	return Objects;
}

/**
 * A piece has two shapes: the hulls that bodies meet and the triangles that are drawn. A wall's hull can stand 5 cm in
 * front of its face, and a coping can stand out of its hull. Always say which one is meant: a query without parameters
 * quietly asks the drawn one.
 */
const FCollisionQueryParams& HullsOnly()
{
	static const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroCameraHulls), false);
	return Params;
}

const FCollisionQueryParams& DrawnOnly()
{
	static const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroCameraDrawn), true);
	return Params;
}

bool IsSolidToLens(const UPrimitiveComponent* Component)
{
	return Component && Component->GetCollisionResponseToChannel(ECC_MurimGhostCamera) == ECR_Block;
}

/** Walls, floors, roofs, doors and anything unknown. Furniture, street posts and plants let the lens through. */
bool StopsLens(const UPrimitiveComponent* Component)
{
	if (!IsSolidToLens(Component))
	{
		return false;
	}
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Component);
	return Surface != EMurimHeroSurface::Furniture && Surface != EMurimHeroSurface::Foliage;
}
} // namespace

UMurimHeroCameraComponent::UMurimHeroCameraComponent()
{
	SetUsingAbsoluteLocation(true);
	SetUsingAbsoluteRotation(true);
	SetUsingAbsoluteScale(true);
	bUsePawnControlRotation = false;
	bOverrideAspectRatioAxisConstraint = true;
	SetAspectRatioAxisConstraint(AspectRatio_MaintainYFOV); // 46.7 degrees of height on every screen
}

void UMurimHeroCameraComponent::BeginPlay()
{
	Super::BeginPlay();
	Hits.Reserve(32);
	Overlaps.Reserve(8);
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		SettingsChangedHandle =
		    Settings->OnSettingsChanged().AddUObject(this, &UMurimHeroCameraComponent::ApplySavedOptions);
		ApplySavedOptions();
	}
}

void UMurimHeroCameraComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->OnSettingsChanged().Remove(SettingsChangedHandle);
	}
	SettingsChangedHandle.Reset();
#if !UE_BUILD_SHIPPING
	WriteLensStretch();
#endif
	Super::EndPlay(EndPlayReason);
}

void UMurimHeroCameraComponent::ApplySavedOptions()
{
	SetOptions(UMurimUserSettings::GetHeroCameraOptions());
}

void UMurimHeroCameraComponent::GetCameraView(float DeltaTime, FMinimalViewInfo& DesiredView)
{
	Super::GetCameraView(DeltaTime, DesiredView);
	DesiredView.PerspectiveNearClipPlane = NearClipCm;
}

AMurimHeroCharacter* UMurimHeroCameraComponent::GetHero() const
{
	return Cast<AMurimHeroCharacter>(GetOwner());
}

void UMurimHeroCameraComponent::Configure(const FMurimHeroCameraConfig& InConfig)
{
	Model.Configure(InConfig);
	SetFieldOfView(static_cast<float>(Model.GetOptions().FovDeg));
}

void UMurimHeroCameraComponent::SetOptions(const FMurimHeroCameraOptions& InOptions)
{
	Model.SetOptions(InOptions);
	SetFieldOfView(static_cast<float>(Model.GetOptions().FovDeg));
	PostProcessSettings.bOverride_MotionBlurAmount = !InOptions.bMotionBlur;
	PostProcessSettings.MotionBlurAmount = 0.0f;
}

void UMurimHeroCameraComponent::SnapBehindHero(double YawDeg)
{
	if (const AMurimHeroCharacter* Hero = GetHero())
	{
		const FVector Feet = Hero->GetFeetCm();
		PendingXCounts = PendingYCounts = 0.0;
		LastFeetCm = Feet;
		Model.Snap(FMurimVec3{Feet.X, Feet.Y, Feet.Z}, YawDeg);
		StepCamera(0.0);
	}
}

void UMurimHeroCameraComponent::AddLookCounts(double XCounts, double YCounts)
{
	PendingXCounts += XCounts;
	PendingYCounts += YCounts;
}

void UMurimHeroCameraComponent::RequestShoulderSwap()
{
	bPendingSwap = !bPendingSwap;
}

double UMurimHeroCameraComponent::GetInputYawDeg() const
{
	return Model.GetPose().YawDeg +
	       PendingXCounts * Model.GetConfig().MouseDegPerCount * Model.GetOptions().Sensitivity;
}

/**
 * The view looks at the world at a fixed rate and not once a frame. At 30 fps a hero runs 13 cm between frames, so a
 * single look would miss how near a wall came and hear late that it had ended, and the lens would take another path.
 */
void UMurimHeroCameraComponent::StepCamera(double DeltaSeconds)
{
	const AMurimHeroCharacter* Hero = GetHero();
	if (!Hero || !GetWorld())
	{
		return;
	}
#if !UE_BUILD_SHIPPING
	ReportDrawnLens(); // Of the frame before, which has been drawn by now
	LastFrameSec = DeltaSeconds;
#endif
	const FVector Feet = Hero->GetFeetCm();
	const FVector From = LastFeetCm.Get(Feet);
	const int32 Looks = FMath::Clamp(FMath::CeilToInt32(DeltaSeconds * LooksPerSec - 1e-3), 1, MostLooksAFrame);
	FMurimHeroCameraInput Input;
	Input.Motion = Hero->GetMotion();
	Input.MouseDeltaXCounts = PendingXCounts / Looks;
	Input.MouseDeltaYCounts = PendingYCounts / Looks;
	const bool bSwap = bPendingSwap;
	PendingXCounts = PendingYCounts = 0.0;
	bPendingSwap = false;
	for (int32 Look = 1; Look <= Looks; ++Look)
	{
		const FVector At = FMath::Lerp(From, Feet, static_cast<double>(Look) / Looks);
		Input.FeetCm = FMurimVec3{At.X, At.Y, At.Z};
		Input.bSwapShoulder = bSwap && Look == Looks;
		LookOnce(DeltaSeconds / Looks, Input);
	}
	LastFeetCm = Feet;

	const FMurimHeroCameraPose& Pose = Model.GetPose();
	SetWorldLocationAndRotation(ToLensVector(Pose.LensCm), FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0));
	RefreshFadeTargets(*Hero);
	ApplyHeroOpacity(Pose.HeroOpacity);
	if (bSwap)
	{
		UMurimUserSettings::RememberHeroShoulder(Model.GetOptions().bLeftShoulder);
	}
}

/** Measures the room, lets the model propose a lens and tells it how far the way there is clear. */
void UMurimHeroCameraComponent::LookOnce(double DeltaSeconds, FMurimHeroCameraInput& Input)
{
	Input.Space = MeasureSpace(Input);
	Input.Space.ClutterNudgeCm = RestNudgeCm;
	const FMurimHeroCameraPose& Pose = Model.Step(DeltaSeconds, Input);
	const FVector From = ToLensVector(Pose.FollowPointCm);
	const FVector To = ToLensVector(Pose.WallLensCm);
	const double SweptCm = SweepClear(From, To);
	const double ClearCm = LeaveRoomForLens(From, To, SweptCm);
	int32 BackSteps = LastBackSteps;
	Model.CommitResolved(ClearCm);

	// The lens may still be on its way out, short of the place that was just checked
	const double ReachCm = FVector::Dist(From, ToLensVector(Pose.WallLensCm));
	const double RoomCm = LeaveRoomForLens(From, To, ReachCm);
	if (RoomCm < ReachCm)
	{
		Model.CommitResolved(RoomCm);
		BackSteps += LastBackSteps;
	}
	LeaveClutterAtRest(DeltaSeconds);
#if !UE_BUILD_SHIPPING
	LensCheck.FeetCm = ToLensVector(Input.FeetCm);
	LensCheck.FollowCm = From;
	LensCheck.LensCm = ToLensVector(Pose.LensCm);
	LensCheck.WholeCm = FVector::Dist(From, To);
	LensCheck.SweptCm = SweptCm;
	LensCheck.RoomCm = ClearCm;
	LensCheck.ReachCm = FVector::Dist(From, ToLensVector(Pose.WallLensCm));
	LensCheck.BackSteps = BackSteps;
	LensCheck.Frame = GFrameCounter;
#endif
}

FMurimHeroCameraSpace UMurimHeroCameraComponent::MeasureSpace(const FMurimHeroCameraInput& Input)
{
	const FMurimHeroCameraPose& Last = Model.GetPose();
	const double TurnDeg =
	    Input.MouseDeltaXCounts * Model.GetConfig().MouseDegPerCount * Model.GetOptions().Sensitivity;
	const FRotator View(Last.PitchDeg, Last.YawDeg + TurnDeg, 0.0);
	const FRotator Level(0.0, View.Yaw, 0.0);
	const bool bLeft = Model.GetOptions().bLeftShoulder != Input.bSwapShoulder;
	const FVector Side = FRotationMatrix(Level).GetUnitAxis(EAxis::Y) * (bLeft ? -1.0 : 1.0);
	const FVector Feet = ToLensVector(Input.FeetCm);
	const FVector Chest = Feet + FVector(0.0, 0.0, Model.GetConfig().Explore.FollowHeightCm);

	FMurimHeroCameraSpace Space;
	Space.bIndoors = IsInsideBuilding(Chest);
	Space.SideRoomCm = MeasureSideRoom(Chest, -View.Vector() * Last.WantedDistanceCm, Side);
	Space.StairDescent = MeasureStairDescent(Feet, Level.Vector(), Input.Motion);
	return Space;
}

/** The turned volumes that the weather keeps dry, one for each building. A shed is a roof on posts and no room. */
bool UMurimHeroCameraComponent::IsInsideBuilding(const FVector& PointCm)
{
	const UMurimTimeWeatherSubsystem* Weather = GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
	Overlaps.Reset();
	GetWorld()->OverlapMultiByObjectType(Overlaps, PointCm, FQuat::Identity,
	                                     FCollisionObjectQueryParams(ECC_MurimInteriorShelter),
	                                     FCollisionShape::MakeSphere(1.0f), HullsOnly());
	for (const FOverlapResult& Overlap : Overlaps)
	{
		const AMurimInteriorShelterVolume* Volume = Cast<AMurimInteriorShelterVolume>(Overlap.GetActor());
		if (Volume && Volume->ContainsWorldPoint(PointCm) &&
		    !(Weather && Weather->IsOpenAirBuilding(Volume->GetBuildingId())))
		{
			return true;
		}
	}
	return false;
}

/**
 * The tightest space on the shoulder in use, anywhere from beside the hero to a stretch past the lens. The whole lane
 * is swept sideways as one long capsule, so no jamb or post can sit between two probes. A doorway counts from the
 * moment the hero is in it, which leaves the lens its whole distance to slide inward.
 */
double UMurimHeroCameraComponent::MeasureSideRoom(const FVector& ChestCm, const FVector& Back, const FVector& Side)
{
	const FVector Behind = Back.GetSafeNormal();
	const double Radius = Model.GetConfig().ProbeRadiusCm;
	const double Whole = Back.Size() + LookBehindCm;
	const double Free = SweepClear(ChestCm, ChestCm + Behind * Whole);
	// What ends the lane is behind, not beside. Stop short of it, so that the capsule does not rest on a tread
	const double Lane = Free < Whole ? FMath::Max(0.0, Free - Radius) : Whole;
	const FVector Middle = ChestCm + Behind * (Lane * 0.5);
	const FCollisionShape Shape =
	    FCollisionShape::MakeCapsule(static_cast<float>(Radius), static_cast<float>(Lane * 0.5 + Radius));
	Hits.Reset();
	GetWorld()->SweepMultiByObjectType(Hits, Middle, Middle + Side * SideProbeCm,
	                                   FRotationMatrix::MakeFromZ(Behind).ToQuat(), SolidObjects(), Shape, HullsOnly());
	double Clear = SideProbeCm;
	for (const FHitResult& Hit : Hits)
	{
		const bool bFacesLane = (Hit.Normal | Side) < -GrazingDot;
		if (Hit.Distance < Clear && bFacesLane && StopsLens(Hit.GetComponent()))
		{
			Clear = Hit.Distance;
		}
	}
	return Clear >= SideProbeCm ? OpenSideCm : FMath::Max(0.0, Clear - ProbeSkinCm) + Radius;
}

/** 1 while a flight that climbs behind the hero would stand in the way of the full distance. Works at rest too. */
double UMurimHeroCameraComponent::MeasureStairDescent(const FVector& FeetCm, const FVector& Forward,
                                                      const FMurimHeroMotion& Motion)
{
	const double Ahead = Motion.VelocityCmPerSec.X * Forward.X + Motion.VelocityCmPerSec.Y * Forward.Y;
	if (Motion.bStairs && Motion.RiseCm < 0.0 && Ahead > 0.5 * Motion.SpeedCmPerSec && Motion.SpeedCmPerSec > 1.0)
	{
		return 1.0;
	}
	const auto Behind = [&](double DistanceCm, double TopCm)
	{ return GroundHeightAt(FeetCm - Forward * DistanceCm, FeetCm.Z, TopCm); };
	const double Near = Behind(StairNearCm, StairProbeTopCm);
	const double Far = Behind(StairFarCm, StairProbeTopCm);
	const bool bFlight = Near > StairLeastCm && Far > Near + StairLeastCm && Far < StairTooSteepCm;
	const double OnFlight = bFlight ? FMath::Clamp((Far - StairFaintCm) / (StairSureCm - StairFaintCm), 0.0, 1.0) : 0.0;

	// Past the foot of the flight its last treads still stand where the longer view would go
	const double Beyond = Behind(FootMiddleCm, FootProbeTopCm);
	const double End = Behind(FootEndCm, FootProbeTopCm);
	const bool bClimbs = Far > -1.0 && Beyond > Far - 1.0 && End > Beyond - 1.0 && End > Far + 2.0 * StairLeastCm;
	const bool bWall = Beyond - Far > StairSteepestCm || End - Beyond > StairSteepestCm;
	const double PastFoot =
	    bClimbs && !bWall ? FMath::Clamp((End - FootFaintCm) / (FootSureCm - FootFaintCm), 0.0, 1.0) : 0.0;
	return FMath::Max(OnFlight, PastFoot);
}

/** Height of the first solid surface below chest height here, above the feet. Large inside a wall, low over a drop. */
double UMurimHeroCameraComponent::GroundHeightAt(const FVector& PointCm, double FeetZCm, double TopCm)
{
	const FVector Top(PointCm.X, PointCm.Y, FeetZCm + TopCm);
	const FVector Bottom(PointCm.X, PointCm.Y, FeetZCm + StairProbeBottomCm);
	Hits.Reset();
	GetWorld()->LineTraceMultiByObjectType(Hits, Top, Bottom, SolidObjects(),
	                                       DrawnOnly()); // Treads, not the ramp under them
	double Height = StairProbeBottomCm;
	for (const FHitResult& Hit : Hits)
	{
		if (StopsLens(Hit.GetComponent()))
		{
			Height = FMath::Max(Height, Hit.bStartPenetrating ? TopCm : Hit.ImpactPoint.Z - FeetZCm);
		}
	}
	return Height;
}

double UMurimHeroCameraComponent::SweepClear(const FVector& StartCm, const FVector& EndCm)
{
	const double Length = FVector::Dist(StartCm, EndCm);
	if (Length < UE_KINDA_SMALL_NUMBER)
	{
		return 0.0;
	}
	const FCollisionShape Probe = FCollisionShape::MakeSphere(static_cast<float>(Model.GetConfig().ProbeRadiusCm));
	double Clear = Length;
#if !UE_BUILD_SHIPPING
	NoteStopper(nullptr);
#endif
	for (const FCollisionQueryParams* Shape : {&HullsOnly(), &DrawnOnly()})
	{
		Hits.Reset();
		GetWorld()->SweepMultiByObjectType(Hits, StartCm, EndCm, FQuat::Identity, SolidObjects(), Probe, *Shape);
		for (const FHitResult& Hit : Hits)
		{
			if (Hit.Distance < Clear && StopsLens(Hit.GetComponent()))
			{
				Clear = Hit.bStartPenetrating ? 0.0 : Hit.Distance;
#if !UE_BUILD_SHIPPING
				NoteStopper(&Hit);
#endif
			}
		}
	}
	return Clear;
}

/** True when something reaches into the ball that the picture needs round the lens. Clutter counts only if asked. */
bool UMurimHeroCameraComponent::IsTooNear(const FVector& LensCm, bool bClutterToo)
{
	const auto Counts = [bClutterToo](const FOverlapResult& Overlap)
	{ return bClutterToo ? IsSolidToLens(Overlap.GetComponent()) : StopsLens(Overlap.GetComponent()); };
	for (const FCollisionQueryParams* Shape : {&HullsOnly(), &DrawnOnly()})
	{
		Overlaps.Reset();
		GetWorld()->OverlapMultiByObjectType(Overlaps, LensCm, FQuat::Identity, SolidObjects(),
		                                     FCollisionShape::MakeSphere(LensRoomCm), *Shape);
		if (Overlaps.ContainsByPredicate(Counts))
		{
			return true;
		}
	}
	return false;
}

/** Looks at the lens's own place and brings it nearer, at once, until no wall, floor, roof or door cuts the picture. */
double UMurimHeroCameraComponent::LeaveRoomForLens(const FVector& StartCm, const FVector& EndCm, double ClearCm)
{
	const FVector Way = (EndCm - StartCm).GetSafeNormal();
	LastBackSteps = 0;
	while (LastBackSteps < MostBackSteps && ClearCm > 0.0 && IsTooNear(StartCm + Way * ClearCm, false))
	{
		++LastBackSteps;
		ClearCm = FMath::Max(0.0, ClearCm - BackStepCm);
	}
	return ClearCm;
}

/**
 * A lens on the move crosses posts and plants as if they were not there. One that comes to rest inside a piece asks the
 * model for a gentle move along the view, and gives it up when the hero or the view moves on.
 */
void UMurimHeroCameraComponent::LeaveClutterAtRest(double DeltaSeconds)
{
	const FMurimHeroCameraPose& Pose = Model.GetPose();
	const FVector Place = ToLensVector(Pose.WallLensCm);
	const bool bResting = DeltaSeconds > 0.0 && FVector::Dist(Place, LastPlaceCm) < RestCmPerSec * DeltaSeconds;
	LastPlaceCm = Place;
	if (Pose.NudgeCm != 0.0 && IsTooNear(ToLensVector(Pose.LensCm), false))
	{
		Model.DropNudge();
		RestNudgeCm = 0.0; // Stays so until the lens has moved, since this rest has been searched
	}
	if (!bResting)
	{
		RestNudgeCm = 0.0;
		SearchedAtCm.Reset();
	}
	else if (!SearchedAtCm.IsSet() || FVector::Dist(Place, SearchedAtCm.GetValue()) > SearchAgainCm)
	{
		RestNudgeCm = FindRoomAlongView(Place, ToLensVector(Pose.FollowPointCm));
		SearchedAtCm = Place;
	}
}

/** The shortest way out of clutter along the view, nearer or farther. No way leads through a wall. 0 when it is free.
 */
double UMurimHeroCameraComponent::FindRoomAlongView(const FVector& PlaceCm, const FVector& FollowCm)
{
	if (!IsTooNear(PlaceCm, true))
	{
		return 0.0;
	}
	const FVector Away = -ViewForward(Model.GetPose());
	const FMurimHeroCameraConfig& Config = Model.GetConfig();
	bool bOpen[2] = {true, true};
	for (double Step = SearchStepCm; Step <= SearchReachCm && (bOpen[0] || bOpen[1]); Step += SearchStepCm)
	{
		for (const int32 Out : {0, 1})
		{
			const double Shift = Out ? Step : -Step;
			const FVector Place = PlaceCm + Away * Shift;
			const double ToHero = FVector::Dist2D(Place, FollowCm);
			bOpen[Out] = bOpen[Out] && ToHero > Config.CloseDistanceCm && ToHero < Config.MaxDistanceCm &&
			             !IsTooNear(Place, false);
			if (bOpen[Out] && !IsTooNear(Place, true))
			{
				return Shift;
			}
		}
	}
	return 0.0;
}

/** Gathers her materials when her mesh arrives or changes, so that a fade only has to set numbers. */
void UMurimHeroCameraComponent::RefreshFadeTargets(const AMurimHeroCharacter& Hero)
{
	USkeletalMesh* Source = Hero.GetMesh() ? Hero.GetMesh()->GetSkeletalMeshAsset() : nullptr;
	if (FadeSource.Get() == Source)
	{
		return;
	}
	SetBodyDrawn(true); // The next ApplyHeroOpacity decides again
	FadeSource = Source;
	FadeMaterials.Reset();
	FadeMeshes.Reset();
	TInlineComponentArray<UMeshComponent*> Meshes(&Hero);
	for (UMeshComponent* Mesh : Meshes)
	{
		FadeMeshes.Add(Mesh);
		for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* Material =
			        Mesh->GetMaterial(Slot) ? Mesh->CreateAndSetMaterialInstanceDynamic(Slot) : nullptr)
			{
				FadeMaterials.Add(Material);
			}
		}
	}
	ShownOpacity = -1.0; // New materials have not been told yet
}

/** Thins the hero out, and stops drawing her once she is gone. Her shadow stays. */
void UMurimHeroCameraComponent::ApplyHeroOpacity(double Opacity)
{
	if (FMath::IsNearlyEqual(Opacity, ShownOpacity, 0.001))
	{
		return;
	}
	ShownOpacity = Opacity;
	for (UMaterialInstanceDynamic* Material : FadeMaterials)
	{
		Material->SetScalarParameterValue(HeroOpacityParam, static_cast<float>(Opacity));
	}
	SetBodyDrawn(Opacity > HiddenOpacity);
}

void UMurimHeroCameraComponent::SetBodyDrawn(bool bDraw)
{
	if (bDraw == bBodyDrawn)
	{
		return;
	}
	bBodyDrawn = bDraw;
	for (const TWeakObjectPtr<UMeshComponent>& Mesh : FadeMeshes)
	{
		if (Mesh.IsValid())
		{
			Mesh->SetRenderInMainPass(bDraw);
			Mesh->SetRenderInDepthPass(bDraw);
		}
	}
}

#if !UE_BUILD_SHIPPING
namespace
{
TAutoConsoleVariable<int32> CVarLensReport(
    TEXT("murim.HeroLensReport"), 1,
    TEXT("Log a line for each stretch of frames whose drawn lens has something solid within 13 cm. 0 turns it off."));

constexpr float PictureCornerCm = 13.0f; // The same ball and channel as the playtest's lensIn

FString Short(const FVector& V)
{
	return FString::Printf(TEXT("(%.1f, %.1f, %.1f)"), V.X, V.Y, V.Z);
}

FString PieceName(const UPrimitiveComponent* Component)
{
	const UStaticMeshComponent* Piece = Cast<UStaticMeshComponent>(Component);
	return Component ? GetNameSafe(Piece ? static_cast<const UObject*>(Piece->GetStaticMesh()) : Component)
	                 : FString(TEXT("nothing"));
}
} // namespace

/** Remembers what the latest sweep stopped at, or that nothing did. */
void UMurimHeroCameraComponent::NoteStopper(const FHitResult* Hit)
{
	LensCheck.Stopper = Hit ? Hit->GetComponent() : nullptr;
	LensCheck.StopperNormal = Hit ? FVector(Hit->Normal) : FVector::ZeroVector;
	LensCheck.bStartedInside = Hit && Hit->bStartPenetrating;
}

/**
 * Compares the frame that was drawn with the lens that was checked for it. Asks the playtest's question (visibility
 * channel) and the camera's own (object types) at both places, so that a difference names itself.
 */
void UMurimHeroCameraComponent::ReportDrawnLens()
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	const APlayerController* Player = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
	const bool bSameFrame = LensCheck.Frame + 1 == GFrameCounter; // Not after a cut, a pause or the first frame
	if (CVarLensReport.GetValueOnGameThread() == 0 || !bSameFrame || !Player || !Player->PlayerCameraManager)
	{
		return;
	}
	const FVector Drawn = Player->PlayerCameraManager->GetCameraCacheView().Location;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroLensReport), false, Pawn);
	Overlaps.Reset();
	GetWorld()->OverlapMultiByChannel(Overlaps, Drawn, FQuat::Identity, ECC_Visibility,
	                                  FCollisionShape::MakeSphere(PictureCornerCm), Params);
	const FOverlapResult* Touch = Overlaps.FindByPredicate([](const FOverlapResult& Overlap)
	                                                       { return Overlap.bBlockingHit && Overlap.GetComponent(); });
	if (!Touch)
	{
		WriteLensStretch();
		return;
	}
	double Gap = 0.0;
	const FString Touched = DescribeTouch(Drawn, *Touch->GetComponent(), Gap);
	const bool bMineAtDrawn = IsTooNear(Drawn, false); // These two reuse the overlap list
	const bool bMineAtChecked = IsTooNear(LensCheck.LensCm, false);
	++LensStretchFrames;
	LensStretchSec += LastFrameSec;
	if (!LensStretch.IsEmpty() && Gap >= LensStretchGapCm)
	{
		return;
	}
	const FMurimHeroCameraPose& Pose = Model.GetPose();
	LensStretchGapCm = Gap;
	LensStretch = FString::Printf(
	    // clang-format off
	    TEXT("feet %s, follow %s, drawn %s, checked %s, apart %.2f, whole %.1f, swept %.1f, room %.1f, ")
	    TEXT("reach %.1f, back steps %d, stopped by %s with normal %s and started inside %d, ")
	    TEXT("offset %.1f, nudge %.1f, pulled in %d, yaw %.1f, my 16 cm ball at drawn %d, at checked %d, touches %s"),
	    // clang-format on
	    *Short(LensCheck.FeetCm), *Short(LensCheck.FollowCm), *Short(Drawn), *Short(LensCheck.LensCm),
	    FVector::Dist(Drawn, LensCheck.LensCm), LensCheck.WholeCm, LensCheck.SweptCm, LensCheck.RoomCm,
	    LensCheck.ReachCm, LensCheck.BackSteps, *PieceName(LensCheck.Stopper.Get()), *Short(LensCheck.StopperNormal),
	    LensCheck.bStartedInside ? 1 : 0, Pose.SideOffsetCm, Pose.NudgeCm, Pose.bPulledIn ? 1 : 0, Pose.YawDeg,
	    bMineAtDrawn ? 1 : 0, bMineAtChecked ? 1 : 0, *Touched);
}

/** The piece, its gap to the drawn lens, and everything that decides whether the camera's own queries can see it. */
FString UMurimHeroCameraComponent::DescribeTouch(const FVector& DrawnCm, const UPrimitiveComponent& Touched,
                                                 double& OutGapCm) const
{
	// A batch has a body for each instance, which GetClosestPointOnCollision does not look at. Halving a ball does
	const auto GapTo = [&](const FCollisionQueryParams& Shape)
	{
		double Low = 0.0;
		double High = 2.0 * PictureCornerCm;
		TArray<FOverlapResult> Found;
		for (int32 Try = 0; Try < 9; ++Try)
		{
			const double Middle = 0.5 * (Low + High);
			GetWorld()->OverlapMultiByChannel(Found, DrawnCm, FQuat::Identity, ECC_Visibility,
			                                  FCollisionShape::MakeSphere(static_cast<float>(Middle)), Shape);
			const bool bReaches = Found.ContainsByPredicate([&Touched](const FOverlapResult& Overlap)
			                                                { return Overlap.GetComponent() == &Touched; });
			(bReaches ? High : Low) = Middle;
		}
		return High;
	};
	const double DrawnGapCm = GapTo(DrawnOnly());
	OutGapCm = GapTo(HullsOnly());
	return FString::Printf(TEXT("%s of %s (%s), gap to hull %.2f and to drawn face %.2f (26 is none), object type %d, "
	                            "response to ghost camera %d, to visibility %d, ")
	                           TEXT("profile %s, surface %d, stops lens %d"),
	                       *PieceName(&Touched), *GetNameSafe(Touched.GetOwner()), *Touched.GetClass()->GetName(),
	                       OutGapCm, DrawnGapCm, static_cast<int32>(Touched.GetCollisionObjectType()),
	                       static_cast<int32>(Touched.GetCollisionResponseToChannel(ECC_MurimGhostCamera)),
	                       static_cast<int32>(Touched.GetCollisionResponseToChannel(ECC_Visibility)),
	                       *Touched.GetCollisionProfileName().ToString(),
	                       static_cast<int32>(FMurimHeroSurface::Classify(&Touched)), StopsLens(&Touched) ? 1 : 0);
}

void UMurimHeroCameraComponent::WriteLensStretch()
{
	if (LensStretchFrames > 0)
	{
		UE_LOG(LogMurimGame, Display, TEXT("[HeroLens] %d frames, %.2f s, worst: %s"), LensStretchFrames,
		       LensStretchSec, *LensStretch);
	}
	LensStretch.Reset();
	LensStretchFrames = 0;
	LensStretchSec = 0.0;
}
#endif
