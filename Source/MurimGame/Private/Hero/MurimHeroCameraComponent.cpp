#include "Hero/MurimHeroCameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Hero/MurimHeroSurface.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Settings/MurimUserSettings.h"
#include "UObject/ObjectKey.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
const FName HeroOpacityParam(TEXT("HeroOpacity"));

// At 95 degrees on a 21:9 screen the corner of the picture sits 1.9 times the near plane away. 8 cm keeps it at 15 cm,
// inside the 18 cm probe. Unreal's own 10 cm would put it 19 cm out, in the wall.
constexpr float NearClipCm = 8.0f;

// 1/30, 1/60 and 1/120 s all share these moments. A hitch past eight looks takes longer ones
constexpr double LooksPerSec = 120.0;

// The picture's corner is 13 cm from the lens at 75 degrees. A lens at rest wants this much room from what is drawn.
// Walls need no such ball: the 18 cm probe has met both of their shapes
constexpr float ClutterRoomCm = 16.0f;

constexpr double RestCmPerSec = 20.0; // Slower than any step she takes
constexpr double SearchStepCm = 4.0;
constexpr double SearchAgainCm = 5.0;

constexpr double BigFurnitureTallCm = 120.0;
constexpr double BigFurnitureWideCm = 90.0; // Leaves out the ladder, the training post and the wooden dummy
constexpr double EyeBandTopCm = 175.0;
constexpr int32 EyeCoarseColumns = 6;
constexpr int32 EyeCoarseRows = 4;
constexpr int32 EyeRefinedColumns = 12;
constexpr int32 EyeRefinedRows = 6;
constexpr int32 EyeColumns = 24; // Safety-net full grid only when two-stage probe lands right on the cutoff
constexpr int32 EyeRows = 11;
constexpr double ClosedShare = 0.65; // Closed pieces draw 75% and more of it, open ones 56% and less
constexpr double CoarseOpenCutoff = 0.45;
constexpr double CoarseClosedCutoff = 0.85;
constexpr double RefinedOpenCutoff = 0.58;
constexpr double RefinedClosedCutoff = 0.72;
constexpr double MaxEnvelopeMarginCm = 45.0;

constexpr double SideProbeCm = 100.0; // A little past the widest offset
constexpr double OpenSideCm = 1000.0;
constexpr double ProbeSkinCm = 1.0;
constexpr double GrazingDot = 0.05;    // A surface the lane only slides along takes no room from it
constexpr double LookBehindCm = 160.0; // Past the lens, for a hero who runs toward it and brings a jamb up behind

// The lane of the lens is looked at from above, every 23 cm from 437 before the hero to 368 behind. No tread hides
// there
constexpr double LaneStepCm = 23.0;
constexpr double LaneTopCm = 230.0; // Under the ceilings
constexpr double LaneBottomCm = -200.0;
constexpr double LaneLeastClimbCm = 25.0;
constexpr double LaneJointCm = 3.0;
constexpr double LaneLeastRiseCm = 7.0;
constexpr double LaneMostRiseCm = 25.0; // More is a wall or a ledge
constexpr int32 LaneMostLevel = 4;      // Looks on one tread, of the deepest seen from the side

constexpr int32 StairLeastRises = 3;
constexpr double StairLeastCm = 35.0;
constexpr double StairLowCm = 105.0;       // The view passes over a flight that is no higher
constexpr double StairFreeCm = 450.0;      // The longest view is 400 cm at the usual distance setting
constexpr double StairGoneCm = 230.0;      // Once its foot is this far behind, it is out of the way
constexpr double StairStraightDot = 0.985; // Within 10 degrees her own slope is the one behind the view
constexpr double StairLeadSec = 0.40;      // The view has to be near before the first treads reach it, and comes gently
constexpr double StairAirLeadSec = 0.50;   // What she will land on
constexpr double AirBottomCm = -500.0;
constexpr double StairStandCm = 15.0;
constexpr double StairDoubtCm = 4.0; // A tread more or less under the lane

double LaneAtCm(int32 Index)
{
	return (Index + 1 - UMurimHeroCameraComponent::LaneAhead) * LaneStepCm;
}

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

double ProbeEyeGrid(UStaticMeshComponent& Piece, const FTransform& Place, const FBox& Box, int32 Columns, int32 Rows)
{
	const bool bAlongX = Box.GetSize().X >= Box.GetSize().Y; // The way its broad side runs
	const double Top = FMath::Min(Box.Max.Z, EyeBandTopCm);
	const FVector2D Wide = bAlongX ? FVector2D(Box.Min.X, Box.Max.X) : FVector2D(Box.Min.Y, Box.Max.Y);
	const FVector2D Deep =
	    bAlongX ? FVector2D(Box.Min.Y - 5.0, Box.Max.Y + 5.0) : FVector2D(Box.Min.X - 5.0, Box.Max.X + 5.0);
	FHitResult Hit;
	int32 Drawn = 0;
	const int32 Total = Columns * Rows;
	for (int32 Ray = 0; Ray < Total; ++Ray)
	{
		const double Across = FMath::Lerp(Wide.X, Wide.Y, (Ray % Columns + 0.5) / Columns);
		const double Up = FMath::Lerp(BigFurnitureTallCm, Top, (Ray / Columns + 0.5) / Rows);
		const auto At = [&](double Depth)
		{ return Place.TransformPosition(bAlongX ? FVector(Across, Depth, Up) : FVector(Depth, Across, Up)); };
		const FVector Front = At(Deep.X);
		const FVector Back = At(Deep.Y);
		// A single sheet is drawn from one side only; trace the reverse ray only when the forward one misses.
		const bool bMet = Piece.LineTraceComponent(Hit, Front, Back, DrawnOnly()) ||
		                  Piece.LineTraceComponent(Hit, Back, Front, DrawnOnly());
		Drawn += bMet ? 1 : 0;
	}
	return static_cast<double>(Drawn) / Total;
}

/** How much of a piece's broad side is drawn at eye level, 0 to 1. Two-stage probe resolves clear meshes in 24 rays. */
double DrawnShareAtEyeLevel(UStaticMeshComponent& Piece, const FBox& Box)
{
	FTransform Place = Piece.GetComponentTransform();
	if (const UInstancedStaticMeshComponent* Batch = Cast<UInstancedStaticMeshComponent>(&Piece))
	{
		Batch->GetInstanceTransform(0, Place, true);
	}
	const double Coarse = ProbeEyeGrid(Piece, Place, Box, EyeCoarseColumns, EyeCoarseRows);
	if (Coarse < CoarseOpenCutoff || Coarse > CoarseClosedCutoff)
	{
		return Coarse;
	}
	const double Refined = ProbeEyeGrid(Piece, Place, Box, EyeRefinedColumns, EyeRefinedRows);
	if (Refined < RefinedOpenCutoff || Refined > RefinedClosedCutoff)
	{
		return Refined;
	}
	return ProbeEyeGrid(Piece, Place, Box, EyeColumns, EyeRows);
}

/**
 * Furniture as tall and as wide as a person that she cannot be seen through is a wall to a view: cabinets, screens, a
 * shelf with a back. An open rack or the frame of a bed is clutter, however big its hull. The rest of the game sees
 * furniture in all of them, so this is the camera's own rule, by what is drawn and not by name.
 */
bool IsClosedFurniture(UPrimitiveComponent* Component)
{
	UStaticMeshComponent* Piece = Cast<UStaticMeshComponent>(Component);
	const UStaticMesh* Mesh = Piece ? Piece->GetStaticMesh() : nullptr;
	if (!Mesh)
	{
		return false;
	}
	static TMap<TObjectKey<UStaticMesh>, bool> Known; // Game thread only, like the classes themselves
	if (const bool* Found = Known.Find(Mesh))
	{
		return *Found;
	}
	const FBox Box = Mesh->GetBoundingBox();
	const FVector Size = Box.GetSize();
	const bool bBig = Mesh->GetPathName().Contains(TEXT("/Meshes/Furniture/"), ESearchCase::CaseSensitive) &&
	                  Size.Z > BigFurnitureTallCm && FMath::Max(Size.X, Size.Y) > BigFurnitureWideCm;
	const double Share = bBig ? DrawnShareAtEyeLevel(*Piece, Box) : 0.0;
#if !UE_BUILD_SHIPPING
	if (bBig)
	{
		UE_LOG(LogMurimGame, Display, TEXT("[HeroLens] %s: %.0f%% drawn at eye level, %s"), *Mesh->GetName(),
		       Share * 100.0, Share > ClosedShare ? TEXT("stops the lens") : TEXT("lets it through"));
	}
#endif
	return Known.Add(Mesh, Share > ClosedShare);
}

/**
 * Walls, floors, roofs, doors and anything unknown. Street posts, trade goods, plants, open racks and small furniture
 * let the lens through. Closed furniture stops it by what is drawn of it.
 */
bool StopsLens(UPrimitiveComponent* Component, bool bDrawn)
{
	if (!IsSolidToLens(Component))
	{
		return false;
	}
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Component);
	const bool bClutter = Surface == EMurimHeroSurface::Furniture || Surface == EMurimHeroSurface::Foliage;
	return !bClutter || (bDrawn && IsClosedFurniture(Component));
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

/** On stairs the body is drawn on an even slope while its capsule drops from tread to tread. The view follows the body.
 */
FVector UMurimHeroCameraComponent::GetDrawnFeetCm(const AMurimHeroCharacter& Hero) const
{
	return Hero.GetFeetCm() + FVector(0.0, 0.0, Hero.GetHeroMovement()->GetVisualOffsetCm());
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
		const FVector Feet = GetDrawnFeetCm(*Hero);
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
	const FVector Feet = GetDrawnFeetCm(*Hero);
	const FVector From = LastFeetCm.Get(Feet);
	MoveCmPerSec = DeltaSeconds > 0.0 ? (Feet - From) / DeltaSeconds : FVector::ZeroVector;
	const int32 Looks = FMath::Clamp(FMath::CeilToInt32(DeltaSeconds * LooksPerSec - 1e-3), 1, MostLooksAFrame);
	const double TotalXCounts = PendingXCounts;
	const double TotalYCounts = PendingYCounts;
	const bool bSwap = bPendingSwap;
	const bool bStationary = Feet.Equals(From, 1e-3) && TotalXCounts == 0.0 && TotalYCounts == 0.0 && !bSwap;
	PendingXCounts = PendingYCounts = 0.0;
	bPendingSwap = false;
	FrameCache = FFrameCache{};
	FrameCache.bStationary = bStationary;
	FrameCache.bIndoors = IsInsideBuilding(Feet + FVector(0.0, 0.0, Model.GetConfig().Explore.FollowHeightCm));
	const FFrameStepArgs Args{From, Feet, Looks, TotalXCounts, TotalYCounts, Hero->GetMotion()};
	if (bStationary || bSwap || !TryStepOpenEnvelope(DeltaSeconds, Args))
	{
		StepSubstepLoop(DeltaSeconds, Args, bSwap);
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

void UMurimHeroCameraComponent::StepSubstepLoop(double DeltaSeconds, const FFrameStepArgs& Args, bool bSwap)
{
	FMurimHeroCameraInput Input;
	Input.Motion = Args.Motion;
	Input.MouseDeltaXCounts = Args.TotalXCounts / Args.Looks;
	Input.MouseDeltaYCounts = Args.TotalYCounts / Args.Looks;
	for (int32 Look = 1; Look <= Args.Looks; ++Look)
	{
		const FVector At = FMath::Lerp(Args.From, Args.Feet, static_cast<double>(Look) / Args.Looks);
		Input.FeetCm = FMurimVec3{At.X, At.Y, At.Z};
		Input.bSwapShoulder = bSwap && Look == Args.Looks;
		LookOnce(DeltaSeconds / Args.Looks, Input);
	}
}

bool UMurimHeroCameraComponent::DryRunOpenSubsteps(double DeltaSeconds, const FFrameStepArgs& Args,
                                                   FOpenEnvelope& OutEnv)
{
	const double SubDt = DeltaSeconds / Args.Looks;
	const double StepX = Args.TotalXCounts / Args.Looks;
	const double TurnDeg = StepX * Model.GetConfig().MouseDegPerCount * Model.GetOptions().Sensitivity;
	const bool bLeft = Model.GetOptions().bLeftShoulder;
	const FMurimHeroCameraFraming& Framing = FrameCache.bIndoors ? Model.GetConfig().Room : Model.GetConfig().Explore;
	const double FollowHeightCm = Model.GetConfig().Explore.FollowHeightCm;

	FMurimHeroCameraInput Input;
	Input.Motion = Args.Motion;
	Input.MouseDeltaXCounts = StepX;
	Input.MouseDeltaYCounts = Args.TotalYCounts / Args.Looks;
	Input.Space.bIndoors = FrameCache.bIndoors;
	Input.Space.SideRoomCm = OpenSideCm;
	OutEnv.Count = Args.Looks;
	for (int32 Look = 1; Look <= Args.Looks; ++Look)
	{
		const int32 Slot = Look - 1;
		const FVector At = FMath::Lerp(Args.From, Args.Feet, static_cast<double>(Look) / Args.Looks);
		const FMurimHeroCameraPose& Last = Model.GetPose();
		const FRotator View(Last.PitchDeg, Last.YawDeg + TurnDeg, 0.0);
		const FRotator Level(0.0, View.Yaw, 0.0);
		const FVector Side = FRotationMatrix(Level).GetUnitAxis(EAxis::Y) * (bLeft ? -1.0 : 1.0);
		const FVector Chest = At + FVector(0.0, 0.0, FollowHeightCm);
		const FVector Back = -View.Vector() * Last.WantedDistanceCm;
		OutEnv.SideP0[Slot] = Chest;
		OutEnv.SideP1[Slot] = Chest + Back.GetSafeNormal() * (Back.Size() + LookBehindCm);
		OutEnv.SideDir[Slot] = Side;
		OutEnv.LaneFeet[Slot] = At;
		OutEnv.LaneForward[Slot] = Level.Vector();
		OutEnv.LaneAside[Slot] = Side * Framing.SideOffsetCm;

		Input.FeetCm = FMurimVec3{At.X, At.Y, At.Z};
		const FMurimHeroCameraPose& Pose = Model.Step(SubDt, Input);
		if (Model.AsksUsualView())
		{
			return false;
		}
		const FVector From = ToLensVector(Pose.FollowPointCm);
		const FVector To = ToLensVector(Pose.WallLensCm);
		const double WholeCm = FVector::Dist(From, To);
		Model.CommitResolved(WholeCm + FMurimHeroCameraModel::MostNudgeCm, -1.0);
		if (Model.GetPose().bPulledIn || FVector::Dist(To, LastPlaceCm) < RestCmPerSec * SubDt)
		{
			return false;
		}
		LastPlaceCm = To;
		OutEnv.SweepFrom[Slot] = From;
		OutEnv.SweepPast[Slot] = To + (To - From).GetSafeNormal() * FMurimHeroCameraModel::MostNudgeCm;
		OutEnv.LastFollowCm = From;
		OutEnv.LastLensCm = ToLensVector(Model.GetPose().LensCm);
		OutEnv.LastWholeCm = WholeCm;
	}
	return true;
}

bool UMurimHeroCameraComponent::IsRayClearWithRadius(const FVector& StartCm, const FVector& EndCm, double RadiusCm)
{
	if (FVector::DistSquared(StartCm, EndCm) < UE_KINDA_SMALL_NUMBER)
	{
		return false;
	}
	const FCollisionShape Probe = FCollisionShape::MakeSphere(static_cast<float>(RadiusCm));
	for (const bool bDrawn : {false, true})
	{
		Hits.Reset();
		GetWorld()->SweepMultiByObjectType(Hits, StartCm, EndCm, FQuat::Identity, SolidObjects(), Probe,
		                                   bDrawn ? DrawnOnly() : HullsOnly());
		for (const FHitResult& Hit : Hits)
		{
			if (StopsLens(Hit.GetComponent(), bDrawn))
			{
				return false;
			}
		}
	}
	return true;
}

bool UMurimHeroCameraComponent::IsSideCorridorClear(const FVector& MidP0, const FVector& MidP1, const FVector& MidSide,
                                                    double RadiusCm)
{
	if (!IsRayClearWithRadius(MidP0, MidP1, RadiusCm))
	{
		return false;
	}
	const FVector Delta = MidP1 - MidP0;
	const double Whole = Delta.Size();
	if (Whole < UE_KINDA_SMALL_NUMBER)
	{
		return false;
	}
	const FVector Middle = 0.5 * (MidP0 + MidP1);
	const FQuat Along = FRotationMatrix::MakeFromZ(Delta / Whole).ToQuat();
	const FCollisionShape Shape =
	    FCollisionShape::MakeCapsule(static_cast<float>(RadiusCm), static_cast<float>(Whole * 0.5 + RadiusCm));
	for (const bool bDrawn : {false, true})
	{
		Hits.Reset();
		GetWorld()->SweepMultiByObjectType(Hits, Middle, Middle + MidSide * SideProbeCm, Along, SolidObjects(), Shape,
		                                   bDrawn ? DrawnOnly() : HullsOnly());
		for (const FHitResult& Hit : Hits)
		{
			if (Hit.Distance < SideProbeCm && StopsLens(Hit.GetComponent(), bDrawn))
			{
				return false;
			}
		}
	}
	return true;
}

bool UMurimHeroCameraComponent::VerifyOpenEnvelope(const FOpenEnvelope& Env)
{
	const int32 Last = Env.Count - 1;
	const FVector MidFrom = 0.5 * (Env.SweepFrom[0] + Env.SweepFrom[Last]);
	const FVector MidPast = 0.5 * (Env.SweepPast[0] + Env.SweepPast[Last]);
	const FVector MidP0 = 0.5 * (Env.SideP0[0] + Env.SideP0[Last]);
	const FVector MidP1 = 0.5 * (Env.SideP1[0] + Env.SideP1[Last]);
	const FVector MidSide = (Env.SideDir[0] + Env.SideDir[Last]).GetSafeNormal();
	if (MidSide.IsNearlyZero())
	{
		return false;
	}
	double MaxSweepDev = 0.0;
	double MaxSideDev = 0.0;
	for (int32 i = 0; i <= Last; ++i)
	{
		MaxSweepDev =
		    FMath::Max3(MaxSweepDev, FVector::Dist(Env.SweepFrom[i], MidFrom), FVector::Dist(Env.SweepPast[i], MidPast));
		MaxSideDev = FMath::Max3(MaxSideDev, FVector::Dist(Env.SideP0[i], MidP0), FVector::Dist(Env.SideP1[i], MidP1));
		MaxSideDev = FMath::Max3(MaxSideDev,
		                         FVector::Dist(Env.SideP0[i] + Env.SideDir[i] * SideProbeCm,
		                                       MidP0 + MidSide * SideProbeCm),
		                         FVector::Dist(Env.SideP1[i] + Env.SideDir[i] * SideProbeCm,
		                                       MidP1 + MidSide * SideProbeCm));
	}
	if (MaxSweepDev > MaxEnvelopeMarginCm || MaxSideDev > MaxEnvelopeMarginCm)
	{
		return false;
	}
	const double ProbeRadius = Model.GetConfig().ProbeRadiusCm;
	if (!IsRayClearWithRadius(MidFrom, MidPast, ProbeRadius + MaxSweepDev + 1.0) ||
	    !IsSideCorridorClear(MidP0, MidP1, MidSide, ProbeRadius + MaxSideDev + 1.0))
	{
		return false;
	}
	for (int32 i = 0; i <= Last; ++i)
	{
		if (LookDownLaneCached(Env.LaneFeet[i], Env.LaneForward[i], Env.LaneAside[i]))
		{
			return false;
		}
	}
	return true;
}

bool UMurimHeroCameraComponent::TryStepOpenEnvelope(double DeltaSeconds, const FFrameStepArgs& Args)
{
	if (Args.Looks <= 1 || Model.GetPose().bPulledIn || Model.AsksUsualView() || RestNudgeCm != 0.0 ||
	    !Args.Motion.bGrounded || Args.Motion.bStairs)
	{
		return false;
	}
	const FMurimHeroCameraModel SavedModel = Model;
	const FVector SavedLastPlace = LastPlaceCm;
	const FFrameCache SavedFrameCache = FrameCache;
	FOpenEnvelope Env;
	if (DryRunOpenSubsteps(DeltaSeconds, Args, Env) && VerifyOpenEnvelope(Env))
	{
		RestNudgeCm = 0.0;
		SearchedAtCm.Reset();
#if !UE_BUILD_SHIPPING
		NoteStopper(nullptr);
		LensCheck.FeetCm = Args.Feet;
		LensCheck.FollowCm = Env.LastFollowCm;
		LensCheck.LensCm = Env.LastLensCm;
		LensCheck.WholeCm = Env.LastWholeCm;
		LensCheck.SweptCm = Env.LastWholeCm + FMurimHeroCameraModel::MostNudgeCm;
		LensCheck.ReachCm = Env.LastWholeCm;
		LensCheck.Frame = GFrameCounter;
		++OpenEnvelopeHitCount;
#endif
		return true;
	}
	Model = SavedModel;
	LastPlaceCm = SavedLastPlace;
	FrameCache = SavedFrameCache;
#if !UE_BUILD_SHIPPING
	++OpenEnvelopeRollbackCount;
#endif
	return false;
}

bool UMurimHeroCameraComponent::CanReuseFrameSpace(const FMurimHeroCameraInput& Input) const
{
	if (!FrameCache.bStationary || !FrameCache.bHasSpace)
	{
		return false;
	}
	const FMurimHeroCameraPose& Last = Model.GetPose();
	const bool bLeft = Model.GetOptions().bLeftShoulder != Input.bSwapShoulder;
	return bLeft == FrameCache.bSpaceLeft && !Last.bAutoTurning &&
	       FMath::IsNearlyEqual(Last.YawDeg, FrameCache.SpaceYawDeg, 1e-4) &&
	       FMath::IsNearlyEqual(Last.PitchDeg, FrameCache.SpacePitchDeg, 1e-4) &&
	       FMath::IsNearlyEqual(Last.WantedDistanceCm, FrameCache.SpaceWantedDistCm, 1e-4);
}

FMurimHeroCameraSpace UMurimHeroCameraComponent::ResolveFrameSpace(const FMurimHeroCameraInput& Input)
{
	if (CanReuseFrameSpace(Input))
	{
		return FrameCache.Space;
	}
	const FMurimHeroCameraSpace Space = MeasureSpace(Input);
	if (FrameCache.bStationary)
	{
		const FMurimHeroCameraPose& Last = Model.GetPose();
		FrameCache.Space = Space;
		FrameCache.SpaceYawDeg = Last.YawDeg;
		FrameCache.SpacePitchDeg = Last.PitchDeg;
		FrameCache.SpaceWantedDistCm = Last.WantedDistanceCm;
		FrameCache.bSpaceLeft = Model.GetOptions().bLeftShoulder != Input.bSwapShoulder;
		FrameCache.bHasSpace = true;
	}
	return Space;
}

bool UMurimHeroCameraComponent::CanReuseFrameSweep(const FMurimHeroCameraPose& Pose, bool bAsksUsual) const
{
	if (!FrameCache.bStationary || !FrameCache.bHasSweep || bAsksUsual != FrameCache.bSweepAsksUsual)
	{
		return false;
	}
	if (!ToLensVector(Pose.FollowPointCm).Equals(FrameCache.SweepFollowCm, 1e-4) ||
	    !ToLensVector(Pose.WallLensCm).Equals(FrameCache.SweepWallLensCm, 1e-4))
	{
		return false;
	}
	return !bAsksUsual || (ToLensVector(Pose.UsualFollowCm).Equals(FrameCache.SweepUsualFollowCm, 1e-4) &&
	                       ToLensVector(Pose.UsualLensCm).Equals(FrameCache.SweepUsualLensCm, 1e-4));
}

void UMurimHeroCameraComponent::ResolveFrameSweep(const FMurimHeroCameraPose& Pose, double& OutSweptCm,
                                                  double& OutUsualCm)
{
	const bool bAsksUsual = Model.AsksUsualView();
	if (CanReuseFrameSweep(Pose, bAsksUsual))
	{
		OutSweptCm = FrameCache.SweptCm;
		OutUsualCm = FrameCache.UsualCm;
		return;
	}
	const FVector From = ToLensVector(Pose.FollowPointCm);
	const FVector To = ToLensVector(Pose.WallLensCm);
	// A little past the lens, so that one sweep also tells how far it may move away out of clutter
	const FVector Past = To + (To - From).GetSafeNormal() * FMurimHeroCameraModel::MostNudgeCm;
	OutUsualCm = bAsksUsual ? SweepClear(ToLensVector(Pose.UsualFollowCm), ToLensVector(Pose.UsualLensCm)) : -1.0;
	OutSweptCm = SweepClear(From, Past); // Last, so that the report names what stopped this one
	if (FrameCache.bStationary)
	{
		FrameCache.SweptCm = OutSweptCm;
		FrameCache.UsualCm = OutUsualCm;
		FrameCache.bSweepAsksUsual = bAsksUsual;
		FrameCache.SweepFollowCm = From;
		FrameCache.SweepWallLensCm = To;
		FrameCache.SweepUsualFollowCm = ToLensVector(Pose.UsualFollowCm);
		FrameCache.SweepUsualLensCm = ToLensVector(Pose.UsualLensCm);
		FrameCache.bHasSweep = true;
	}
}

/** Measures the room, lets the model propose a lens and tells it how far the way there is clear. */
void UMurimHeroCameraComponent::LookOnce(double DeltaSeconds, FMurimHeroCameraInput& Input)
{
	Input.Space = ResolveFrameSpace(Input);
	Input.Space.ClutterNudgeCm = RestNudgeCm;
	const FMurimHeroCameraPose& Pose = Model.Step(DeltaSeconds, Input);
#if !UE_BUILD_SHIPPING
	const FVector From = ToLensVector(Pose.FollowPointCm);
	const double WholeCm = FVector::Dist(From, ToLensVector(Pose.WallLensCm));
#endif
	double SweptCm = 0.0;
	double UsualCm = -1.0;
	ResolveFrameSweep(Pose, SweptCm, UsualCm);
	Model.CommitResolved(SweptCm, UsualCm);
	LeaveClutterAtRest(DeltaSeconds, SweptCm);
#if !UE_BUILD_SHIPPING
	LensCheck.FeetCm = ToLensVector(Input.FeetCm);
	LensCheck.FollowCm = From;
	LensCheck.LensCm = ToLensVector(Pose.LensCm);
	LensCheck.WholeCm = WholeCm;
	LensCheck.SweptCm = SweptCm;
	LensCheck.ReachCm = FVector::Dist(From, ToLensVector(Pose.WallLensCm));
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
	Space.bIndoors = FrameCache.bIndoors;
	Space.SideRoomCm = MeasureSideRoom(Chest, -View.Vector() * Last.WantedDistanceCm, Side);
	const FMurimHeroCameraFraming& Framing = Space.bIndoors ? Model.GetConfig().Room : Model.GetConfig().Explore;
	const double Fits = FMath::Clamp(Space.SideRoomCm - Model.GetConfig().ProbeRadiusCm, 0.0, Framing.SideOffsetCm);
	MeasureStairs(Input, Feet, Level.Vector(), Side * Fits, Space);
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
 *
 * It has to see exactly what the lens sweep sees, both shapes by the same rule. Whatever only one of them sees pulls
 * the view in, is slid past, lets it out, and pulls it in again.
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
	const FQuat Along = FRotationMatrix::MakeFromZ(Behind).ToQuat();
	const FCollisionShape Shape =
	    FCollisionShape::MakeCapsule(static_cast<float>(Radius), static_cast<float>(Lane * 0.5 + Radius));
	double Clear = SideProbeCm;
	for (const bool bDrawn : {false, true})
	{
		if (bDrawn && Clear <= 0.0)
		{
			break;
		}
		Hits.Reset();
		GetWorld()->SweepMultiByObjectType(Hits, Middle, Middle + Side * Clear, Along, SolidObjects(), Shape,
		                                   bDrawn ? DrawnOnly() : HullsOnly());
		for (const FHitResult& Hit : Hits)
		{
			const bool bFacesLane = (Hit.Normal | Side) < -GrazingDot;
			if (Hit.Distance < Clear && bFacesLane && StopsLens(Hit.GetComponent(), bDrawn))
			{
				Clear = Hit.Distance;
			}
		}
	}
	return Clear >= SideProbeCm ? OpenSideCm : FMath::Max(0.0, Clear - ProbeSkinCm) + Radius;
}

/** What her own legs know of the flight, and how early one counts. The slope is 0 off the stairs. */
UMurimHeroCameraComponent::FOwnStairs UMurimHeroCameraComponent::ReadOwnStairs(const FMurimHeroMotion& Motion,
                                                                               const FVector& Forward) const
{
	const FVector Velocity(Motion.VelocityCmPerSec.X, Motion.VelocityCmPerSec.Y, 0.0);
	const FVector Way =
	    Motion.SpeedCmPerSec > 1.0 ? Velocity / Motion.SpeedCmPerSec : FRotator(0.0, Motion.FacingYawDeg, 0.0).Vector();
	FOwnStairs Own;
	Own.Along = Way | Forward;
	const bool bRead = Motion.bStairs && Motion.TreadDepthCm > 1.0;
	Own.Tan = bRead ? -Motion.RiseCm / Motion.TreadDepthCm * Own.Along : 0.0;
	Own.bStraight = Own.Tan > 0.0 && Own.Along > StairStraightDot;
	const double LeadSec = Motion.bGrounded ? StairLeadSec : StairAirLeadSec;
	// The view may point well aside, and she still gets to the first step as soon
	const double Speed = FMath::Sqrt(MoveCmPerSec | MoveCmPerSec);
	Own.LeadCm = FMath::Max(StairStandCm, LeadSec * FMath::Min(Speed, 2.0 * (MoveCmPerSec | Forward)));
	return Own;
}

/** Reuses the lane sample across substeps of the same frame while feet stay within 12 cm and yaw within 2 deg. */
bool UMurimHeroCameraComponent::LookDownLaneCached(const FVector& FeetCm, const FVector& Forward, const FVector& Aside)
{
	constexpr double LaneReuseDistSqCm = 12.0 * 12.0;
	constexpr double LaneReuseAsideSqCm = 2.0 * 2.0;
	constexpr double LaneReuseForwardDot = 0.9993908270190958; // cos(2 deg)
	if (FrameCache.bHasLane && FVector::DistSquared(FeetCm, FrameCache.LaneFeetCm) < LaneReuseDistSqCm &&
	    FVector::DistSquared(Aside, FrameCache.LaneAsideCm) < LaneReuseAsideSqCm &&
	    FVector::DotProduct(Forward, FrameCache.LaneForward) > LaneReuseForwardDot)
	{
		return FrameCache.bLaneResult;
	}
	FrameCache.bLaneResult = LookDownLane(FeetCm, Forward, Aside);
	FrameCache.LaneFeetCm = FeetCm;
	FrameCache.LaneForward = Forward;
	FrameCache.LaneAsideCm = Aside;
	FrameCache.bHasLane = true;
	return FrameCache.bLaneResult;
}

/** The ground under the lane of the lens, from before the hero to behind the lens. Three looks settle level ground. */
bool UMurimHeroCameraComponent::LookDownLane(const FVector& FeetCm, const FVector& Forward, const FVector& Aside)
{
	const auto Look = [&](int32 Index)
	{ return GroundHeightAt(FeetCm + Aside - Forward * LaneAtCm(Index), FeetCm.Z, LaneTopCm, LaneBottomCm); };
	LaneCm[0] = Look(0);
	LaneCm[LaneAhead] = Look(LaneAhead);
	LaneCm[LaneLooks - 1] = Look(LaneLooks - 1);
	const double Climb =
	    FMath::Max(LaneCm[LaneLooks - 1], LaneCm[LaneAhead]) - FMath::Min(LaneCm[0], LaneCm[LaneAhead]);
	if (Climb < LaneLeastClimbCm)
	{
		return false;
	}
	for (int32 Index = 1; Index < LaneLooks - 1; ++Index)
	{
		LaneCm[Index] = Index == LaneAhead ? LaneCm[Index] : Look(Index);
	}
	return true;
}

/** The next stretch of regular treads that climbs away behind the hero, from this look on. */
UMurimHeroCameraComponent::FTreadRun UMurimHeroCameraComponent::NextTreads(int32& Index) const
{
	FTreadRun Run;
	int32 Level = 0;
	int32 LongestLevel = 0;
	for (; Index + 1 < LaneLooks; ++Index)
	{
		const double Rise = LaneCm[Index + 1] - LaneCm[Index];
		if (Rise < -LaneJointCm || Rise > LaneMostRiseCm)
		{
			++Index;
			break;
		}
		if (Rise > LaneLeastRiseCm)
		{
			LongestLevel = Run.Rises > 0 ? FMath::Max(LongestLevel, Level) : 0;
			Run.First = Run.Rises > 0 ? Run.First : Index;
			Run.Last = Index + 1;
			++Run.Rises;
			Level = 0;
		}
		else if (Run.Rises > 0 && ++Level > (Run.Rises < 2 ? LaneMostLevel : LongestLevel + 1))
		{
			break; // A landing
		}
	}
	return Run;
}

/** The least squares line through a stretch of treads: its slope, and its height beside the hero. */
FMurimHeroCameraSpace UMurimHeroCameraComponent::FitTreads(const FTreadRun& Run) const
{
	const double Count = Run.Last - Run.First + 1;
	const double MiddleCm = 0.5 * (LaneAtCm(Run.First) + LaneAtCm(Run.Last));
	double Height = 0.0;
	double Along = 0.0;
	double Square = 0.0;
	for (int32 Index = Run.First; Index <= Run.Last; ++Index)
	{
		const double Off = LaneAtCm(Index) - MiddleCm;
		Height += LaneCm[Index] / Count;
		Along += Off * LaneCm[Index];
		Square += Off * Off;
	}
	FMurimHeroCameraSpace Fit;
	Fit.StairTan = Along / Square;
	// Before her first steps down the line is not yet the ground behind her
	const bool bBehind = LaneCm[Run.Last] - FMath::Max(LaneCm[Run.First], 0.0) >= StairLeastCm;
	Fit.StairLiftCm = bBehind ? Height - Fit.StairTan * MiddleCm : 0.0;
	return Fit;
}

/** Of two flights the view keeps to the one that leaves less room, and to none that leaves enough. */
void UMurimHeroCameraComponent::KeepTighterFlight(double Tan, double LiftCm, FMurimHeroCameraSpace& Space) const
{
	FMurimHeroCameraSpace Next = Space;
	Next.StairTan = Tan;
	Next.StairLiftCm = LiftCm;
	Next.StairDescent = 1.0;
	const double RoomCm = Model.StairDistance(Next);
	if (RoomCm < StairFreeCm && (Space.StairDescent <= 0.0 || RoomCm < Model.StairDistance(Space)))
	{
		Space = Next;
	}
}

double UMurimHeroCameraComponent::HighestInLane() const
{
	double TopCm = LaneCm[0];
	for (const double Height : LaneCm)
	{
		TopCm = FMath::Max(TopCm, Height);
	}
	return TopCm;
}

double UMurimHeroCameraComponent::LowestInLane() const
{
	double LowCm = LaneCm[0];
	for (const double Height : LaneCm)
	{
		LowCm = FMath::Min(LowCm, Height);
	}
	return LowCm;
}

/** Too few steps for a flight are none. */
bool UMurimHeroCameraComponent::IsFlight(const FTreadRun& Run) const
{
	return Run.Rises >= StairLeastRises && LaneCm[Run.Last] - LaneCm[Run.First] >= StairLeastCm;
}

/** A porch or a few street steps, seen from end to end. The view passes over all of it. */
bool UMurimHeroCameraComponent::IsLowFlight(const FTreadRun& Run) const
{
	return Run.First > 0 && Run.Last < LaneLooks - 1 && HighestInLane() - LaneCm[Run.First] < StairLowCm;
}

/** One flight in the lane. Straight down her own slope is exact, and the lane only tells how much it leans aside. */
void UMurimHeroCameraComponent::WeighFlight(const FTreadRun& Run, FOwnStairs& Own, FMurimHeroCameraSpace& Space) const
{
	const double FirstCm = LaneAtCm(Run.First);
	if (IsLowFlight(Run))
	{
		Own.bSeen |= FirstCm <= 2.0 * LaneStepCm;
		return;
	}
	if (LaneAtCm(Run.Last) <= -Own.LeadCm || FirstCm >= StairGoneCm)
	{
		return;
	}
	const FMurimHeroCameraSpace Fit = FitTreads(Run);
	if (!Own.bStraight || FirstCm > 0.0)
	{
		KeepTighterFlight(Fit.StairTan, Fit.StairLiftCm + StairDoubtCm, Space);
		return;
	}
	Own.bSeen = true;
	const double Sure = FMath::Max(0.0, FMath::Abs(Fit.StairLiftCm) - StairDoubtCm);
	KeepTighterFlight(Own.Tan / Own.Along, Fit.StairLiftCm > 0.0 ? 1.25 * Sure : -Sure, Space);
}

/** Too worn or too narrow for the lane, but her feet are on it. */
bool UMurimHeroCameraComponent::IsOnUnseenFlight(const FOwnStairs& Own, const FMurimHeroCameraSpace& Space) const
{
	const bool bDown = Own.Tan > 0.0 && Own.Along > 0.5;
	const bool bMissed = !Own.bSeen && (Own.bStraight || Space.StairDescent <= 0.0);
	return bDown && bMissed && HighestInLane() - LowestInLane() >= StairLowCm;
}

/**
 * The flight that stands in the way of the view, if there is one, by the ground itself. The treads under the lens rise
 * with the angle between the view and the flight, and off to the side they lie higher or lower than hers. So neither
 * her own slope nor that of another flight will do. Her own only makes the straight way down exact.
 */
void UMurimHeroCameraComponent::MeasureStairs(const FMurimHeroCameraInput& Input, const FVector& FeetCm,
                                              const FVector& Forward, const FVector& Aside,
                                              FMurimHeroCameraSpace& Space)
{
	// In a jump the flight is where it was, though her feet are not on it
	FVector GroundCm = FeetCm;
	GroundCm.Z += Input.Motion.bGrounded ? 0.0 : GroundHeightAt(FeetCm, FeetCm.Z, StairStandCm, AirBottomCm);
	if (!LookDownLaneCached(GroundCm, Forward, Aside))
	{
		return;
	}
	FOwnStairs Own = ReadOwnStairs(Input.Motion, Forward);
	for (int32 Index = 0; Index + 1 < LaneLooks;)
	{
		const FTreadRun Run = NextTreads(Index);
		if (IsFlight(Run))
		{
			WeighFlight(Run, Own, Space);
		}
	}
	if (IsOnUnseenFlight(Own, Space))
	{
		KeepTighterFlight(Own.Tan, 0.0, Space);
	}
}

/** Height of the first solid surface below chest height here, above the feet. Large inside a wall, low over a drop. */
double UMurimHeroCameraComponent::GroundHeightAt(const FVector& PointCm, double FeetZCm, double TopCm, double BottomCm)
{
	const FVector Top(PointCm.X, PointCm.Y, FeetZCm + TopCm);
	const FVector Bottom(PointCm.X, PointCm.Y, FeetZCm + BottomCm);
	Hits.Reset();
	GetWorld()->LineTraceMultiByObjectType(Hits, Top, Bottom, FCollisionObjectQueryParams(ECC_WorldStatic),
	                                       DrawnOnly()); // Treads, not the ramp under them
	double Height = BottomCm;
	for (const FHitResult& Hit : Hits)
	{
		if (StopsLens(Hit.GetComponent(), false)) // No cabinet is a flight of steps
		{
			Height = FMath::Max(Height, Hit.bStartPenetrating ? TopCm : Hit.ImpactPoint.Z - FeetZCm);
		}
	}
	return Height;
}

/** To the first wall, floor, roof or door that this one shape of every piece puts in the way, or the whole length. */
double UMurimHeroCameraComponent::SweepShape(const FVector& StartCm, const FVector& EndCm, bool bDrawn)
{
	double Clear = FVector::Dist(StartCm, EndCm);
	if (Clear < UE_KINDA_SMALL_NUMBER)
	{
		return 0.0;
	}
	const FCollisionShape Probe = FCollisionShape::MakeSphere(static_cast<float>(Model.GetConfig().ProbeRadiusCm));
	Hits.Reset();
	GetWorld()->SweepMultiByObjectType(Hits, StartCm, EndCm, FQuat::Identity, SolidObjects(), Probe,
	                                   bDrawn ? DrawnOnly() : HullsOnly());
	for (const FHitResult& Hit : Hits)
	{
		if (Hit.Distance < Clear && StopsLens(Hit.GetComponent(), bDrawn))
		{
			Clear = Hit.bStartPenetrating ? 0.0 : Hit.Distance;
#if !UE_BUILD_SHIPPING
			NoteStopper(&Hit);
#endif
		}
	}
	return Clear;
}

/** The nearer of both shapes. The drawn one is only asked as far as the hulls leave the way open. */
double UMurimHeroCameraComponent::SweepClear(const FVector& StartCm, const FVector& EndCm)
{
#if !UE_BUILD_SHIPPING
	NoteStopper(nullptr);
#endif
	const double ToHull = SweepShape(StartCm, EndCm, false);
	const FVector Way = (EndCm - StartCm).GetSafeNormal();
	return ToHull > 0.0 ? SweepShape(StartCm, StartCm + Way * ToHull, true) : 0.0;
}

/**
 * A lens on the move crosses posts and plants as if they were not there. One that comes to rest with something drawn
 * right in front of it asks the model for a small move, and gives it up when the hero or the view moves on.
 */
void UMurimHeroCameraComponent::LeaveClutterAtRest(double DeltaSeconds, double SweptCm)
{
	const FVector Place = ToLensVector(Model.GetPose().WallLensCm);
	const bool bResting = DeltaSeconds > 0.0 && FVector::Dist(Place, LastPlaceCm) < RestCmPerSec * DeltaSeconds;
	LastPlaceCm = Place;
	if (!bResting)
	{
		RestNudgeCm = 0.0;
		SearchedAtCm.Reset();
	}
	else if (!SearchedAtCm.IsSet() || FVector::Dist(Place, SearchedAtCm.GetValue()) > SearchAgainCm)
	{
		RestNudgeCm = FindRoomOnTheWay(Place, SweptCm);
		SearchedAtCm = Place;
	}
}

/**
 * The shortest move that frees the picture, nearer or farther on the line that was just swept. 0 when nothing drawn is
 * near, as in the open middle of a stall, and when 40 cm are not enough: the baseline lets a post pass.
 */
double UMurimHeroCameraComponent::FindRoomOnTheWay(const FVector& PlaceCm, double SweptCm)
{
	if (!IsClutterDrawnAt(PlaceCm))
	{
		return 0.0;
	}
	const FVector Follow = ToLensVector(Model.GetPose().FollowPointCm);
	const FVector Away = (PlaceCm - Follow).GetSafeNormal();
	const double Reach = FVector::Dist(PlaceCm, Follow);
	for (double Step = SearchStepCm; Step <= FMurimHeroCameraModel::MostNudgeCm; Step += SearchStepCm)
	{
		if (Reach - Step > Model.GetConfig().CloseDistanceCm && !IsClutterDrawnAt(PlaceCm - Away * Step))
		{
			return -Step;
		}
		if (Reach + Step < SweptCm && !IsClutterDrawnAt(PlaceCm + Away * Step))
		{
			return Step;
		}
	}
	return 0.0;
}

/** True when a post, a plant or furniture as it is drawn reaches into the ball that the picture needs round the lens.
 */
bool UMurimHeroCameraComponent::IsClutterDrawnAt(const FVector& LensCm)
{
	Overlaps.Reset();
	GetWorld()->OverlapMultiByObjectType(Overlaps, LensCm, FQuat::Identity, SolidObjects(),
	                                     FCollisionShape::MakeSphere(ClutterRoomCm), DrawnOnly());
	return Overlaps.ContainsByPredicate(
	    [](const FOverlapResult& Overlap)
	    { return IsSolidToLens(Overlap.GetComponent()) && !StopsLens(Overlap.GetComponent(), true); });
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
    TEXT("murim.HeroLensReport"), 0,
    TEXT("Log a line for each stretch of frames whose drawn lens has something solid within 13 cm. 0 turns it off."));

constexpr float LensCornerCm = 13.0f; // The same ball and channel as the playtest's lensIn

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
	                                  FCollisionShape::MakeSphere(LensCornerCm), Params);
	const FOverlapResult* Touch = Overlaps.FindByPredicate([](const FOverlapResult& Overlap)
	                                                       { return Overlap.bBlockingHit && Overlap.GetComponent(); });
	if (!Touch)
	{
		WriteLensStretch();
		return;
	}
	double Gap = 0.0;
	const FString Touched = DescribeTouch(Drawn, *Touch->GetComponent(), Gap);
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
	    TEXT("feet %s, follow %s, drawn %s, checked %s, apart %.2f, whole %.1f, swept %.1f, ")
	    TEXT("reach %.1f, stopped by %s with normal %s and started inside %d, ")
	    TEXT("offset %.1f, nudge %.1f, pulled in %d, yaw %.1f, touches %s"),
	    // clang-format on
	    *Short(LensCheck.FeetCm), *Short(LensCheck.FollowCm), *Short(Drawn), *Short(LensCheck.LensCm),
	    FVector::Dist(Drawn, LensCheck.LensCm), LensCheck.WholeCm, LensCheck.SweptCm, LensCheck.ReachCm,
	    *PieceName(LensCheck.Stopper.Get()), *Short(LensCheck.StopperNormal), LensCheck.bStartedInside ? 1 : 0,
	    Pose.SideOffsetCm, Pose.NudgeCm, Pose.bPulledIn ? 1 : 0, Pose.YawDeg, *Touched);
}

/** The piece, its gap to the drawn lens, and everything that decides whether the camera's own queries can see it. */
FString UMurimHeroCameraComponent::DescribeTouch(const FVector& DrawnCm, UPrimitiveComponent& Touched,
                                                 double& OutGapCm) const
{
	// A batch has a body for each instance, which GetClosestPointOnCollision does not look at. Halving a ball does
	const auto GapTo = [&](const FCollisionQueryParams& Shape)
	{
		double Low = 0.0;
		double High = 2.0 * LensCornerCm;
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
	return FString::Printf(
	    TEXT("%s of %s (%s), gap to hull %.2f and to drawn face %.2f (26 is none), object type %d, "
	         "response to ghost camera %d, to visibility %d, ") TEXT("profile %s, surface %d, stops lens %d"),
	    *PieceName(&Touched), *GetNameSafe(Touched.GetOwner()), *Touched.GetClass()->GetName(), OutGapCm, DrawnGapCm,
	    static_cast<int32>(Touched.GetCollisionObjectType()),
	    static_cast<int32>(Touched.GetCollisionResponseToChannel(ECC_MurimGhostCamera)),
	    static_cast<int32>(Touched.GetCollisionResponseToChannel(ECC_Visibility)),
	    *Touched.GetCollisionProfileName().ToString(), static_cast<int32>(FMurimHeroSurface::Classify(&Touched)),
	    StopsLens(&Touched, true) ? 1 : 0);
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
