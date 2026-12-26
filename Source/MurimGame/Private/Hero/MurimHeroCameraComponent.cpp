#include "Hero/MurimHeroCameraComponent.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroSurface.h"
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

// The picture's corner is 13 cm from the lens at 75 degrees. Nothing solid may be nearer than this, clutter included
constexpr float LensRoomCm = 16.0f;
constexpr double BackStepCm = 2.0;
constexpr int32 MostBackSteps = 16;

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

FCollisionObjectQueryParams SolidObjects()
{
	FCollisionObjectQueryParams Objects(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objects.AddObjectTypesToQuery(ECC_MurimDoorLeaf);
	return Objects;
}

bool IsSolidToLens(const UPrimitiveComponent* Component)
{
	return Component && Component->GetCollisionResponseToChannel(ECC_MurimGhostCamera) == ECR_Block;
}

/** Walls, floors, roofs, doors and anything unknown. Furniture, street posts and plants let the lens through. */
bool StopsLens(const FHitResult& Hit)
{
	const UPrimitiveComponent* Component = Hit.GetComponent();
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
	const FMurimHeroCameraPose& Pose = Model.GetPose();
	const bool bWasIn = Pose.bPulledIn;
	const double WasCm = FVector::Dist(ToLensVector(Pose.LensCm), ToLensVector(Pose.FollowPointCm));
	Model.Step(DeltaSeconds, Input);
	const FVector From = ToLensVector(Pose.FollowPointCm);
	const FVector To = ToLensVector(Pose.LensCm);
	double Clear = SweepClear(From, To);
	Clear = bWasIn ? StopBeforeClutter(WasCm, Clear) : Clear;
	Model.CommitResolved(LeaveRoomForLens(From, To, Clear));

	// The lens may still be on its way out, short of the place that was just checked
	const double ReachCm = FVector::Dist(From, ToLensVector(Pose.LensCm));
	const double RoomCm = LeaveRoomForLens(From, To, ReachCm);
	if (RoomCm < ReachCm)
	{
		Model.CommitResolved(RoomCm);
	}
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
	                                     FCollisionShape::MakeSphere(1.0f));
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
	                                   FRotationMatrix::MakeFromZ(Behind).ToQuat(), SolidObjects(), Shape);
	double Clear = SideProbeCm;
	for (const FHitResult& Hit : Hits)
	{
		const bool bFacesLane = (Hit.Normal | Side) < -GrazingDot;
		if (Hit.Distance < Clear && bFacesLane && StopsLens(Hit))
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
	GetWorld()->LineTraceMultiByObjectType(Hits, Top, Bottom, SolidObjects());
	double Height = StairProbeBottomCm;
	for (const FHitResult& Hit : Hits)
	{
		if (StopsLens(Hit))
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
	Hits.Reset();
	const FCollisionShape Probe = FCollisionShape::MakeSphere(static_cast<float>(Model.GetConfig().ProbeRadiusCm));
	GetWorld()->SweepMultiByObjectType(Hits, StartCm, EndCm, FQuat::Identity, SolidObjects(), Probe);
	double Clear = Length;
	for (const FHitResult& Hit : Hits)
	{
		if (Hit.Distance < Clear && StopsLens(Hit))
		{
			Clear = Hit.bStartPenetrating ? 0.0 : Hit.Distance;
		}
	}
	return Clear;
}

/** A lens that was pulled in does not travel back out through a post. It waits until the post has left the way. */
double UMurimHeroCameraComponent::StopBeforeClutter(double LensCm, double ClearCm) const
{
	for (const FHitResult& Hit : Hits)
	{
		const bool bAhead = Hit.Distance > LensCm - BackStepCm && Hit.Distance < ClearCm;
		ClearCm = bAhead && IsSolidToLens(Hit.GetComponent()) ? Hit.Distance : ClearCm;
	}
	return ClearCm;
}

/**
 * Looks at the lens's own place, and brings it nearer until nothing solid reaches into the picture. A post may stand
 * between hero and lens, but the lens may not sit in it, so there it stops where the probe first met the post. Call it
 * straight after the sweep along the same way, whose hits it uses.
 */
double UMurimHeroCameraComponent::LeaveRoomForLens(const FVector& StartCm, const FVector& EndCm, double ClearCm)
{
	const FVector Way = (EndCm - StartCm).GetSafeNormal();
	for (int32 Try = 0; Try < MostBackSteps && ClearCm > 0.0; ++Try)
	{
		Overlaps.Reset();
		GetWorld()->OverlapMultiByObjectType(Overlaps, StartCm + Way * ClearCm, FQuat::Identity, SolidObjects(),
		                                     FCollisionShape::MakeSphere(LensRoomCm));
		const FOverlapResult* TooNear = Overlaps.FindByPredicate([](const FOverlapResult& Overlap)
		                                                         { return IsSolidToLens(Overlap.GetComponent()); });
		if (!TooNear)
		{
			break;
		}
		double Before = -1.0;
		for (const FHitResult& Hit : Hits)
		{
			const bool bSamePiece = Hit.GetComponent() == TooNear->GetComponent();
			Before = bSamePiece && Hit.Distance < ClearCm - BackStepCm ? FMath::Max(Before, Hit.Distance) : Before;
		}
		ClearCm = Before >= 0.0 ? Before : FMath::Max(0.0, ClearCm - BackStepCm);
	}
	return ClearCm;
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
