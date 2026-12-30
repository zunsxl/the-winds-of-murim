#include "World/MurimDoorActor.h"
#include "Camera/MurimGhostCamera.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
// Max 3D UE world-space distance (cm) between a placed SlidingLattice actor and its spec
// locationCm still treated as the same mount (absorbs +/-1 cm per-axis whole-cm rounding).
constexpr double SlidingMountLocationToleranceCm = 2.0;
constexpr double SlidingMountLocationToleranceSqCm = SlidingMountLocationToleranceCm * SlidingMountLocationToleranceCm;

bool IsFiniteVector(const FVector& Vec)
{
	return FMath::IsFinite(Vec.X) && FMath::IsFinite(Vec.Y) && FMath::IsFinite(Vec.Z);
}

int32 ResolveHingeSignForMetadata(EMurimDoorVariant Variant, int32 SerializedHingeSign, const FVector& ActorLocationCm,
                                  const FMurimDoorInstanceSpec& Spec)
{
	const int32 NormalizedSerializedSign = (SerializedHingeSign < 0) ? -1 : 1;
	const int32 NormalizedSpecSign = (Spec.HingeSign < 0) ? -1 : 1;
	if (Variant == EMurimDoorVariant::SlidingLattice)
	{
		const bool bMatchesSpecMount =
		    IsFiniteVector(ActorLocationCm) && IsFiniteVector(Spec.LocationCm) &&
		    FVector::DistSquared(ActorLocationCm, Spec.LocationCm) <= SlidingMountLocationToleranceSqCm;
		if (!bMatchesSpecMount)
		{
			return NormalizedSerializedSign;
		}
	}
	return NormalizedSpecSign;
}

/** Room kept between a body and a leaf before the leaf passes or turns solid again. */
constexpr double BodyLeafMarginCm = 8.0;

double DistanceToLeaf(const FVector2D& Point, double LeafLengthCm, double AngleDeg)
{
	const FVector2D Along(FMath::Cos(FMath::DegreesToRadians(AngleDeg)), FMath::Sin(FMath::DegreesToRadians(AngleDeg)));
	const double Nearest = FMath::Clamp(FVector2D::DotProduct(Point, Along), 0.0, LeafLengthCm);
	return FVector2D::Distance(Point, Along * Nearest);
}

/** Door-local Y range a closing leaf still sweeps, padded by the room the camera needs (§2.3). */
struct FSweptRangeY
{
	double Min = 0.0;
	double Max = 0.0;

	/** A sliding leaf stays in its track and has no swept depth. A hinged one sweeps toward its hinge sign. */
	FSweptRangeY(double SweptDepthCm, int32 HingeSign, double PadCm)
	    : Min(HingeSign >= 0 ? -PadCm : -(SweptDepthCm + PadCm)), Max(HingeSign >= 0 ? SweptDepthCm + PadCm : PadCm)
	{
	}

	bool Contains(double Y) const { return Y > Min && Y < Max; }
};

/** Lets the ghost camera through a door's own leaves while in scope, then restores their responses. */
class FScopedLeafCameraOverlap : public FNoncopyable
{
public:
	explicit FScopedLeafCameraOverlap(TConstArrayView<UPrimitiveComponent*> InLeaves) : Leaves(InLeaves)
	{
		for (UPrimitiveComponent* const Leaf : Leaves)
		{
			PreviousResponses.Add(Leaf ? Leaf->GetCollisionResponseToChannel(ECC_MurimGhostCamera) : ECR_Ignore);
			if (Leaf)
			{
				Leaf->SetCollisionResponseToChannel(ECC_MurimGhostCamera, ECR_Overlap);
			}
		}
	}

	~FScopedLeafCameraOverlap()
	{
		for (int32 Idx = 0; Idx < Leaves.Num(); ++Idx)
		{
			if (Leaves[Idx])
			{
				Leaves[Idx]->SetCollisionResponseToChannel(ECC_MurimGhostCamera, PreviousResponses[Idx]);
			}
		}
	}

private:
	TConstArrayView<UPrimitiveComponent*> Leaves;
	TArray<ECollisionResponse, TInlineAllocator<4>> PreviousResponses;
};

/** One hinged leaf on the X axis, hinge at the origin, opening toward +Y. */
struct FLeafSwing
{
	double LengthCm = 0.0;
	double AngleDeg = 0.0;
	double ReachCm = 0.0; // Radius of the body with its margin

	bool IsTouching(const FVector2D& Point) const { return DistanceToLeaf(Point, LengthCm, AngleDeg) < ReachCm; }
	bool IsInPathToClosed(const FVector2D& Point) const
	{
		if (Point.SizeSquared() >= FMath::Square(LengthCm + ReachCm))
		{
			return false;
		}
		if (IsTouching(Point) || DistanceToLeaf(Point, LengthCm, 0.0) < ReachCm)
		{
			return true;
		}
		const double BodyDeg = FMath::RadiansToDegrees(FMath::Atan2(Point.Y, Point.X));
		return BodyDeg > 0.0 && BodyDeg < AngleDeg;
	}
};

struct FDoorBoxBoundsSpec
{
	FVector Extent;
	FVector RelativeLocation;
	bool bCollisionActive = true;
};

void UpdateBoxExtentAndLocationIfChanged(UBoxComponent* Box, const FVector& Extent, const FVector& Location)
{
	if (!Box)
	{
		return;
	}
	if (!Box->GetUnscaledBoxExtent().Equals(Extent, 1e-3))
	{
		Box->SetBoxExtent(Extent, false);
	}
	if (!Box->GetRelativeLocation().Equals(Location, 1e-3))
	{
		Box->SetRelativeLocation(Location);
	}
}

void UpdateRelativePoseIfChanged(USceneComponent* Comp, const FVector& Location, const FRotator& Rotation)
{
	if (!Comp)
	{
		return;
	}
	if (!Comp->GetRelativeLocation().Equals(Location, 1e-4))
	{
		Comp->SetRelativeLocation(Location);
	}
	if (!Comp->GetRelativeRotation().Equals(Rotation, 1e-4))
	{
		Comp->SetRelativeRotation(Rotation);
	}
}

void ConfigureDoorLeafBox(UBoxComponent* Box, const FDoorBoxBoundsSpec& Spec)
{
	if (!Box)
	{
		return;
	}
	UpdateBoxExtentAndLocationIfChanged(Box, Spec.Extent, Spec.RelativeLocation);
	const ECollisionEnabled::Type TargetCollision =
	    Spec.bCollisionActive ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
	if (Box->GetCollisionEnabled() != TargetCollision)
	{
		Box->SetCollisionEnabled(TargetCollision);
	}
}

struct FSecondaryLeafLayoutParams
{
	USceneComponent* Pivot = nullptr;
	UStaticMeshComponent* Mesh = nullptr;
	UBoxComponent* CollisionBox = nullptr;
	double SpanCm = 0.0;
	bool bPaired = false;
	bool bHasStaticMesh = false;
};

void ConfigureSecondaryLeafPair(const FSecondaryLeafLayoutParams& Params, const FDoorBoxBoundsSpec& BoxSpec)
{
	if (Params.Pivot)
	{
		if (Params.Pivot->IsVisible() != Params.bPaired)
		{
			Params.Pivot->SetVisibility(Params.bPaired, true);
		}
		const FVector TargetLoc = Params.bPaired ? FVector(Params.SpanCm, 0.0, 0.0) : FVector::ZeroVector;
		if (!Params.Pivot->GetRelativeLocation().Equals(TargetLoc, 1e-3))
		{
			Params.Pivot->SetRelativeLocation(TargetLoc);
		}
		// ART-024: positive-scale (1,1,1) paired leaf rotated 180 deg yaw at opposite jamb (never negative scale).
		const FRotator TargetRot = Params.bPaired ? FRotator(0.0, 180.0, 0.0) : FRotator::ZeroRotator;
		if (!Params.Pivot->GetRelativeRotation().Equals(TargetRot, 1e-3))
		{
			Params.Pivot->SetRelativeRotation(TargetRot);
		}
	}
	if (Params.Mesh)
	{
		if (!Params.Mesh->GetRelativeScale3D().Equals(FVector::OneVector, 1e-4))
		{
			Params.Mesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
		}
		if (Params.Mesh->IsVisible() != Params.bPaired)
		{
			Params.Mesh->SetVisibility(Params.bPaired);
		}
		const ECollisionEnabled::Type TargetCollision =
		    (Params.bPaired && Params.bHasStaticMesh) ? ECollisionEnabled::QueryAndPhysics
		                                              : ECollisionEnabled::NoCollision;
		if (Params.Mesh->GetCollisionEnabled() != TargetCollision)
		{
			Params.Mesh->SetCollisionEnabled(TargetCollision);
		}
	}
	ConfigureDoorLeafBox(Params.CollisionBox, BoxSpec);
}

const TMap<FString, FMurimDoorInstanceSpec>& GetCachedShuangjinDoorSpecs()
{
	struct FCityDoorSpecs
	{
		TMap<FString, FMurimDoorInstanceSpec> Specs;
		bool bLoaded = false;
	};
	static FCityDoorSpecs Cities[2];
	FCityDoorSpecs& City = Cities[static_cast<int32>(UMurimConfigFileLoader::GetActiveCityData())];
	TMap<FString, FMurimDoorInstanceSpec>& CachedSpecs = City.Specs;
	if (!City.bLoaded)
	{
		City.bLoaded = true;
		TArray<FMurimDoorInstanceSpec> Specs;
		UMurimConfigFileLoader::LoadShuangjinDoorsConfig(Specs);
		CachedSpecs.Reserve(Specs.Num());
		for (const FMurimDoorInstanceSpec& Spec : Specs)
		{
			if (!Spec.DoorId.IsEmpty())
			{
				CachedSpecs.Add(Spec.DoorId, Spec);
			}
		}
	}
	return CachedSpecs;
}

bool TryParseVariantTag(const AActor* Actor, EMurimDoorVariant& OutVariant)
{
	if (!Actor)
	{
		return false;
	}
	static const TPair<FName, EMurimDoorVariant> TagVariants[] = {
	    {FName(TEXT("SingleHinged")), EMurimDoorVariant::SingleHinged},
	    {FName(TEXT("DoubleHinged")), EMurimDoorVariant::DoubleHinged},
	    {FName(TEXT("SlidingLattice")), EMurimDoorVariant::SlidingLattice},
	    {FName(TEXT("CourtyardGate")), EMurimDoorVariant::CourtyardGate},
	};
	for (const TPair<FName, EMurimDoorVariant>& Entry : TagVariants)
	{
		if (Actor->ActorHasTag(Entry.Key))
		{
			OutVariant = Entry.Value;
			return true;
		}
	}
	return false;
}
bool HasBakedDoorMetadata(const UStaticMeshComponent* PrimaryMesh, double ClearOpeningCm, int32 HingeSign)
{
	return PrimaryMesh && PrimaryMesh->GetStaticMesh() != nullptr && ClearOpeningCm > 0.0 &&
	       (HingeSign == 1 || HingeSign == -1);
}
} // namespace

AMurimDoorActor::AMurimDoorActor()
{
	PrimaryActorTick.bCanEverTick = false;

	DoorRoot = CreateDefaultSubobject<USceneComponent>(TEXT("DoorRoot"));
	RootComponent = DoorRoot;

	PrimaryLeafPivot = CreateDefaultSubobject<USceneComponent>(TEXT("PrimaryLeafPivot"));
	PrimaryLeafPivot->SetupAttachment(DoorRoot);

	PrimaryLeafMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryLeafMesh"));
	PrimaryLeafMesh->SetupAttachment(PrimaryLeafPivot);
	PrimaryLeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
	PrimaryLeafMesh->SetCollisionProfileName(MurimCollisionProfiles::GetDoorLeafProfileName());

	PrimaryLeafCollisionBox = CreateDefaultSubobject<UBoxComponent>(TEXT("PrimaryLeafCollisionBox"));
	PrimaryLeafCollisionBox->SetupAttachment(PrimaryLeafPivot);
	PrimaryLeafCollisionBox->SetCollisionProfileName(MurimCollisionProfiles::GetDoorLeafProfileName());
	PrimaryLeafCollisionBox->SetHiddenInGame(true);

	SecondaryLeafPivot = CreateDefaultSubobject<USceneComponent>(TEXT("SecondaryLeafPivot"));
	SecondaryLeafPivot->SetupAttachment(DoorRoot);

	SecondaryLeafMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryLeafMesh"));
	SecondaryLeafMesh->SetupAttachment(SecondaryLeafPivot);
	SecondaryLeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
	SecondaryLeafMesh->SetCollisionProfileName(MurimCollisionProfiles::GetDoorLeafProfileName());

	SecondaryLeafCollisionBox = CreateDefaultSubobject<UBoxComponent>(TEXT("SecondaryLeafCollisionBox"));
	SecondaryLeafCollisionBox->SetupAttachment(SecondaryLeafPivot);
	SecondaryLeafCollisionBox->SetCollisionProfileName(MurimCollisionProfiles::GetDoorLeafProfileName());
	SecondaryLeafCollisionBox->SetHiddenInGame(true);

	InteractHitBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractHitBox"));
	InteractHitBox->SetupAttachment(DoorRoot);
	InteractHitBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractHitBox->SetCollisionObjectType(ECC_WorldDynamic);
	InteractHitBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractHitBox->SetCollisionResponseToChannel(ECC_MurimInteractable, ECR_Block);
	InteractHitBox->SetGenerateOverlapEvents(false);
	InteractHitBox->SetHiddenInGame(true);

	ClearanceZone = CreateDefaultSubobject<UBoxComponent>(TEXT("ClearanceZone"));
	ClearanceZone->SetupAttachment(DoorRoot);
	ClearanceZone->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	ClearanceZone->SetCollisionObjectType(ECC_WorldDynamic);
	ClearanceZone->SetCollisionResponseToAllChannels(ECR_Ignore);
	ClearanceZone->SetGenerateOverlapEvents(false);
	ClearanceZone->SetHiddenInGame(true);

	ConfigureGeometryLayout();
}

void AMurimDoorActor::BeginPlay()
{
	Super::BeginPlay();
	ResolveVariantFromMetadata();
	DoorModel.Configure(DoorVariant, DoorConfig);
	ConfigureGeometryLayout();
	ResetDoorToClosed();

	if (UWorld* World = GetWorld())
	{
		if (UMurimDoorRegistrySubsystem* Registry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			Registry->RegisterDoor(this);
		}
	}
}

void AMurimDoorActor::ResolveVariantFromMetadata()
{
	EMurimDoorVariant TagVariant = DoorVariant;
	const bool bHasVariantTag = TryParseVariantTag(this, TagVariant);
	if (bHasVariantTag && HasBakedDoorMetadata(PrimaryLeafMesh, ClearOpeningCm, HingeSign))
	{
		// Crossings doors baked by assemble.py carry variant tag, opening width, hinge/slide sign, and leaf mesh;
		// skip loading and SHA-256 verifying all SJ_Doors_*.json pages on boot.
		DoorVariant = TagVariant;
	}
	else if (const FMurimDoorInstanceSpec* Spec =
	             !DoorId.IsEmpty() ? GetCachedShuangjinDoorSpecs().Find(DoorId) : nullptr)
	{
		DoorVariant = Spec->Variant;
		ClearOpeningCm = (ClearOpeningCm <= 0.0 && Spec->ClearOpeningCm > 0.0) ? Spec->ClearOpeningCm : ClearOpeningCm;
		HingeSign = ResolveHingeSignForMetadata(DoorVariant, HingeSign, GetActorLocation(), *Spec);
	}
	else if (bHasVariantTag)
	{
		DoorVariant = TagVariant;
	}

	if (IsPaired() && PrimaryLeafMesh && SecondaryLeafMesh && PrimaryLeafMesh->GetStaticMesh() &&
	    !SecondaryLeafMesh->GetStaticMesh())
	{
		SecondaryLeafMesh->SetStaticMesh(PrimaryLeafMesh->GetStaticMesh());
		SecondaryLeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
	}
}

void AMurimDoorActor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	PassageWalkers.Reset();
	if (UWorld* World = GetWorld())
	{
		if (UMurimDoorRegistrySubsystem* Registry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			Registry->UnregisterDoor(this);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AMurimDoorActor::InitializeFromSpec(const FMurimDoorInstanceSpec& Spec, const FMurimDoorConfig& InDoorConfig)
{
	PassageWalkers.Reset();
	SetLeavesBlockPawns(true);
	DoorId = Spec.DoorId;
	BuildingId = Spec.BuildingId;
	DoorVariant = Spec.Variant;
	ClearOpeningCm = Spec.ClearOpeningCm > 0.0 ? Spec.ClearOpeningCm : 170.0;
	HingeSign = (Spec.HingeSign < 0) ? -1 : 1;
	DoorConfig = InDoorConfig;

	SetActorLocationAndRotation(Spec.LocationCm, FRotator(0.0, Spec.YawDeg, 0.0));
	DoorModel.Configure(DoorVariant, DoorConfig);
	DoorModel.SetTargetState(Spec.InitialState);
	if (Spec.InitialState == EMurimDoorTargetState::Closed)
	{
		DoorModel.ResetToClosed();
	}
	ConfigureGeometryLayout();
	ApplyLeafTransforms();
	if (NeedsStep())
	{
		NotifyRegistryActive();
	}
}

void AMurimDoorActor::AssignLeafStaticMesh(UStaticMesh* LeafMesh)
{
	const bool bHasMesh = (LeafMesh != nullptr);
	if (PrimaryLeafMesh)
	{
		PrimaryLeafMesh->SetStaticMesh(LeafMesh);
		PrimaryLeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
		PrimaryLeafMesh->SetCollisionEnabled(bHasMesh ? ECollisionEnabled::QueryAndPhysics
		                                              : ECollisionEnabled::NoCollision);
	}
	if (PrimaryLeafCollisionBox)
	{
		PrimaryLeafCollisionBox->SetCollisionEnabled(bHasMesh ? ECollisionEnabled::NoCollision
		                                                      : ECollisionEnabled::QueryAndPhysics);
	}

	const bool bPaired =
	    (DoorVariant == EMurimDoorVariant::DoubleHinged || DoorVariant == EMurimDoorVariant::CourtyardGate);
	if (SecondaryLeafMesh)
	{
		SecondaryLeafMesh->SetStaticMesh(bPaired ? LeafMesh : nullptr);
		SecondaryLeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, 1.0));
		SecondaryLeafMesh->SetCollisionEnabled((bPaired && bHasMesh) ? ECollisionEnabled::QueryAndPhysics
		                                                             : ECollisionEnabled::NoCollision);
	}
	if (SecondaryLeafCollisionBox)
	{
		SecondaryLeafCollisionBox->SetCollisionEnabled((bPaired && !bHasMesh) ? ECollisionEnabled::QueryAndPhysics
		                                                                      : ECollisionEnabled::NoCollision);
	}
}

void AMurimDoorActor::ConfigureGeometryLayout()
{
	const int32 VariantIdx = FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3);
	const FMurimDoorVariantConfig& VCfg = DoorConfig.Variants[VariantIdx];
	const double SpanCm = ClearOpeningCm > 0.0 ? ClearOpeningCm : VCfg.ClearWidthCm;
	const double HeightCm = VCfg.ClearHeightCm > 0.0 ? VCfg.ClearHeightCm : 255.0;
	const bool bPaired =
	    (DoorVariant == EMurimDoorVariant::DoubleHinged || DoorVariant == EMurimDoorVariant::CourtyardGate);
	const bool bHasStaticMesh = (PrimaryLeafMesh && PrimaryLeafMesh->GetStaticMesh() != nullptr);
	const double LeafWidthCm = bPaired ? (SpanCm * 0.5) : SpanCm;
	constexpr double HalfThicknessCm = 6.0;

	UpdateRelativePoseIfChanged(PrimaryLeafPivot, FVector::ZeroVector, FRotator::ZeroRotator);
	const bool bSliding = (DoorVariant == EMurimDoorVariant::SlidingLattice);
	const double SlideDistCm = bSliding ? (VCfg.SlideDistanceCm * static_cast<double>(HingeSign)) : 0.0;
	const double PrimaryBoxCenterX = bSliding ? 0.0 : (LeafWidthCm * 0.5);
	const FVector LeafExtent(LeafWidthCm * 0.5, HalfThicknessCm, HeightCm * 0.5);
	ConfigureDoorLeafBox(PrimaryLeafCollisionBox,
	                     FDoorBoxBoundsSpec{LeafExtent, FVector(PrimaryBoxCenterX, 0.0, HeightCm * 0.5), !bHasStaticMesh});
	ConfigureSecondaryLeafPair(
	    FSecondaryLeafLayoutParams{SecondaryLeafPivot, SecondaryLeafMesh, SecondaryLeafCollisionBox, SpanCm, bPaired,
	                               bHasStaticMesh},
	    FDoorBoxBoundsSpec{LeafExtent, FVector(LeafWidthCm * 0.5, 0.0, HeightCm * 0.5), bPaired && !bHasStaticMesh});

	const double CenterX = bSliding ? 0.0 : (SpanCm * 0.5);
	UpdateBoxExtentAndLocationIfChanged(InteractHitBox, FVector(SpanCm * 0.5, 28.0, HeightCm * 0.5),
	                                    FVector(CenterX, 0.0, HeightCm * 0.5));
	// Cover full 105-deg swing arc (+27% leaf width past jamb X, LeafWidth + 6 cm in Y) and full lateral slide travel.
	const double ClearanceCenterX = CenterX + SlideDistCm * 0.5;
	const double ClearanceXHalfCm = (SpanCm + FMath::Abs(SlideDistCm)) * 0.5 + (bSliding ? 0.0 : (LeafWidthCm * 0.27));
	const double ClearanceYHalfCm = bSliding ? 35.0 : FMath::Max(75.0, LeafWidthCm + 6.0);
	UpdateBoxExtentAndLocationIfChanged(ClearanceZone, FVector(ClearanceXHalfCm, ClearanceYHalfCm, HeightCm * 0.5),
	                                    FVector(ClearanceCenterX, 0.0, HeightCm * 0.5));
}

void AMurimDoorActor::NotifyRegistryActive()
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimDoorRegistrySubsystem* Registry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			Registry->MarkDoorActive(this);
		}
	}
}

void AMurimDoorActor::ToggleDoor(AMurimGhostCamera* RequestingCamera)
{
	if (!PassageWalkers.IsEmpty())
	{
		return; // A close is already due as soon as the last walker crosses.
	}
	DoorModel.Toggle();
	bNudgeAttemptedThisClose = false;
	NotifyRegistryActive();
	if (DoorModel.GetTargetState() == EMurimDoorTargetState::Closed && RequestingCamera)
	{
		TryNudgeCameraClearOnClose(RequestingCamera, RequestingCamera->GetCameraConfig().DoorNudgeMarginCm);
	}
}

void AMurimDoorActor::BeginPassage(AActor* Walker)
{
	if (!IsValid(Walker) || Walker == this || Walker->GetWorld() != GetWorld() || PassageWalkers.Contains(Walker))
	{
		return;
	}
	PassageWalkers.Add(Walker);
	DoorModel.SetTargetState(EMurimDoorTargetState::Open);
	bNudgeAttemptedThisClose = false;
	NotifyRegistryActive(); // Even a fully open door has to notice a walker being destroyed.
}

void AMurimDoorActor::EndPassage(AActor* Walker)
{
	ReleaseWalkers(Walker);
}

void AMurimDoorActor::ReleaseWalkers(AActor* Leaving)
{
	const int32 Released = PassageWalkers.RemoveAll([Leaving](const TWeakObjectPtr<AActor>& Walker)
	                                                { return !Walker.IsValid() || Walker.Get() == Leaving; });
	if (Released > 0 && PassageWalkers.IsEmpty())
	{
		DoorModel.SetTargetState(EMurimDoorTargetState::Closed);
		bNudgeAttemptedThisClose = false;
		bPulled = false;
	}
}

void AMurimDoorActor::ResetDoorToClosed()
{
	PassageWalkers.Reset();
	const bool bAlreadyClosed = bLeafTransformsSynced && !DoorModel.IsMoving() &&
	                            DoorModel.GetTargetState() == EMurimDoorTargetState::Closed &&
	                            FMath::IsNearlyZero(DoorModel.GetCurrentYawOffsetDeg(), 1e-4) &&
	                            FMath::IsNearlyZero(DoorModel.GetCurrentSlideOffsetCm(), 1e-4);
	DoorModel.ResetToClosed();
	bNudgeAttemptedThisClose = false;
	bPulled = false;
	if (!bAlreadyClosed)
	{
		ApplyLeafTransforms();
	}
	SetLeavesBlockPawns(true);
}

void AMurimDoorActor::StepDoor(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera,
                               double DoorNudgeMarginCm)
{
	if (!bPaused)
	{
		StepPassage(DeltaSeconds, nullptr, ActiveCamera, DoorNudgeMarginCm);
	}
}

void AMurimDoorActor::StepDoor(float DeltaSeconds, bool bPaused, const FMurimDoorBody& Body)
{
	if (!bPaused)
	{
		StepPassage(DeltaSeconds, &Body, nullptr, 0.0);
	}
}

void AMurimDoorActor::StepPassage(float DeltaSeconds, const FMurimDoorBody* Hero, AMurimGhostCamera* ActiveCamera,
                                  double DoorNudgeMarginCm)
{
	ReleaseWalkers();
	if (DoorModel.IsMoving())
	{
		SetLeavesBlockPawns(false);
		if (DoorModel.GetTargetState() == EMurimDoorTargetState::Closed &&
		    (IsAnyoneInLeafPath(Hero, false) || !TryNudgeCameraClearOnClose(ActiveCamera, DoorNudgeMarginCm)))
		{
			return;
		}
		DoorModel.Step(DeltaSeconds * GetPaceShare(), false);
		bPulled &= !DoorModel.IsFullyOpen();
		ApplyLeafTransforms();
	}
	if (!bLeavesBlockPawns && !DoorModel.IsMoving() && !IsAnyoneInLeafPath(Hero, true))
	{
		SetLeavesBlockPawns(true);
	}
}

bool AMurimDoorActor::EntersClosingSweep(const FVector& From, const FMurimDoorBody& Next) const
{
	return DoorModel.GetTargetState() == EMurimDoorTargetState::Closed && DoorModel.IsMoving() &&
	       IsBodyInLeafPath(Next, false) && !IsBodyInLeafPath({From, Next.RadiusCm, Next.HeightCm}, false);
}

bool AMurimDoorActor::OpensTowards(const FVector& Feet) const
{
	return DoorVariant != EMurimDoorVariant::SlidingLattice &&
	       GetActorTransform().InverseTransformPosition(Feet).Y * static_cast<double>(HingeSign) > 0.0;
}

FVector AMurimDoorActor::LeafNormal(const FVector& Feet, bool bLeftLeaf, double Turned) const
{
	const double Face = GetActorTransform().InverseTransformPosition(Feet).Y > 0.0 ? 1.0 : -1.0;
	const bool bSlides = DoorVariant == EMurimDoorVariant::SlidingLattice;
	const FMurimDoorVariantConfig& Variant = DoorConfig.Variants[FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3)];
	const double Yaw = bSlides ? 0.0 : Turned * Variant.OpenAngleDeg * static_cast<double>(HingeSign);
	FVector Local = FRotator(0.0, Yaw, 0.0).RotateVector(FVector(0.0, Face, 0.0));
	Local.X *= IsPaired() && bLeftLeaf != (Face > 0.0) ? -1.0 : 1.0;
	return GetActorTransform().TransformVectorNoScale(Local);
}

FVector AMurimDoorActor::PalmOnLeaf(const FVector& Feet, bool bLeftLeaf, double HeightCm, double AheadSec,
                                    double& Turned) const
{
	constexpr double PalmCm = 2.0;
	constexpr double EdgeCm = 12.0; // The palm lies this far in from the free edge
	const FMurimDoorVariantConfig& Variant = DoorConfig.Variants[FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3)];
	const FVector From = GetActorTransform().InverseTransformPosition(Feet);
	// Whoever asks ahead of time is about to open it, and slowly if they pull.
	const double Share = GetPaceShare();
	const double Goal = AheadSec > 0.0 || DoorModel.GetTargetState() == EMurimDoorTargetState::Open ? 1.0 : 0.0;
	Turned = FMath::FInterpConstantTo(DoorModel.GetOpenAmount01(), Goal, AheadSec * Share,
	                                  1.0 / FMath::Max(0.05, Variant.DurationSec));
	const UStaticMesh* Shape = PrimaryLeafMesh ? PrimaryLeafMesh->GetStaticMesh() : nullptr;
	const double Half = Shape ? FMath::Min(8.0, Shape->GetBounds().BoxExtent.Y) : 4.0;
	const double Face = (From.Y > 0.0 ? 1.0 : -1.0) * (Half + PalmCm);
	const double Sign = static_cast<double>(HingeSign);
	const double Span = GetSpanCm();
	if (DoorVariant == EMurimDoorVariant::SlidingLattice)
	{
		const double Along = FMath::Clamp(From.X, EdgeCm - 0.5 * Span, 0.5 * Span - EdgeCm);
		return GetActorTransform().TransformPosition(
		    FVector(Along + Turned * Variant.SlideDistanceCm * Sign, Face, From.Z + HeightCm));
	}
	const FRotator Swing(0.0, Turned * Variant.OpenAngleDeg * Sign, 0.0);
	const double Leaf = IsPaired() ? 0.5 * Span : Span;
	FVector Local = Swing.RotateVector(FVector(Leaf - EdgeCm, Face, 0.0));
	// Seen from +Y the first leaf is the left one, from -Y the right one.
	if (IsPaired() && bLeftLeaf != (From.Y > 0.0))
	{
		Local.X = Span - Local.X;
	}
	return GetActorTransform().TransformPosition(FVector(Local.X, Local.Y, From.Z + HeightCm));
}

bool AMurimDoorActor::IsAnyoneInLeafPath(const FMurimDoorBody* Hero, bool bOnlyTouching) const
{
	if (Hero && IsBodyInLeafPath(*Hero, bOnlyTouching))
	{
		return true;
	}
	const UWorld* World = GetWorld();
	const auto* Registry = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	if (!Registry)
	{
		return false;
	}
	// A cancelled crossing releases the request immediately, but the walker may still stand in the swing.
	for (const auto& Entry : Registry->GetWalkingBodies())
	{
		const UCapsuleComponent* Capsule = Entry.Get();
		if (!Capsule || !Capsule->IsRegistered())
		{
			continue;
		}
		const double Half = Capsule->GetScaledCapsuleHalfHeight();
		const FVector Feet = Capsule->GetComponentLocation() - FVector::UpVector * Half;
		if (IsBodyInLeafPath({Feet, Capsule->GetScaledCapsuleRadius(), 2.0 * Half}, bOnlyTouching))
		{
			return true;
		}
	}
	return false;
}

double AMurimDoorActor::GetPaceShare() const
{
	constexpr double SlowUntil = 0.35;
	constexpr double SlowShare = 0.40;
	return bPulled && DoorModel.GetOpenAmount01() < SlowUntil ? SlowShare : 1.0;
}

bool AMurimDoorActor::IsPaired() const
{
	return DoorVariant == EMurimDoorVariant::DoubleHinged || DoorVariant == EMurimDoorVariant::CourtyardGate;
}

double AMurimDoorActor::GetSpanCm() const
{
	const int32 VariantIdx = FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3);
	return ClearOpeningCm > 0.0 ? ClearOpeningCm : DoorConfig.Variants[VariantIdx].ClearWidthCm;
}

bool AMurimDoorActor::IsBodyInLeafPath(const FMurimDoorBody& Body, bool bOnlyTouching) const
{
	const FMurimDoorVariantConfig& Variant = DoorConfig.Variants[FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3)];
	const FVector Feet = GetActorTransform().InverseTransformPosition(Body.FeetCm);
	const double HeightCm = Variant.ClearHeightCm > 0.0 ? Variant.ClearHeightCm : 255.0;
	if (Feet.Z > HeightCm || Feet.Z + Body.HeightCm < 0.0)
	{
		return false;
	}
	const double ReachCm = Body.RadiusCm + BodyLeafMarginCm;
	const double SpanCm = GetSpanCm();
	if (DoorVariant == EMurimDoorVariant::SlidingLattice)
	{
		const double SlideCm = DoorModel.GetCurrentSlideOffsetCm() * static_cast<double>(HingeSign);
		const double FromX = (bOnlyTouching ? SlideCm : FMath::Min(SlideCm, 0.0)) - SpanCm * 0.5;
		const double ToX = (bOnlyTouching ? SlideCm : FMath::Max(SlideCm, 0.0)) + SpanCm * 0.5;
		return FMath::Abs(Feet.Y) < ReachCm && Feet.X > FromX - ReachCm && Feet.X < ToX + ReachCm;
	}
	const FLeafSwing Leaf{IsPaired() ? SpanCm * 0.5 : SpanCm, DoorModel.GetCurrentYawOffsetDeg(), ReachCm};
	const FVector2D Primary(Feet.X, Feet.Y * static_cast<double>(HingeSign));
	const FVector2D Secondary(SpanCm - Feet.X, Primary.Y); // The second leaf mirrors the first at the other jamb
	const auto IsMet = [&Leaf, bOnlyTouching](const FVector2D& Point)
	{ return bOnlyTouching ? Leaf.IsTouching(Point) : Leaf.IsInPathToClosed(Point); };
	return IsMet(Primary) || (IsPaired() && IsMet(Secondary));
}

void AMurimDoorActor::SetLeavesBlockPawns(bool bBlock)
{
	if (bLeavesBlockPawns == bBlock)
	{
		return;
	}
	bLeavesBlockPawns = bBlock;
	UPrimitiveComponent* const Leaves[] = {PrimaryLeafMesh, SecondaryLeafMesh, PrimaryLeafCollisionBox,
	                                       SecondaryLeafCollisionBox};
	for (UPrimitiveComponent* const Leaf : Leaves)
	{
		if (Leaf)
		{
			Leaf->SetCollisionResponseToChannel(ECC_Pawn, bBlock ? ECR_Block : ECR_Ignore);
		}
	}
}

void AMurimDoorActor::ApplyLeafTransforms()
{
	bLeafTransformsSynced = true;
	const bool bPaired =
	    (DoorVariant == EMurimDoorVariant::DoubleHinged || DoorVariant == EMurimDoorVariant::CourtyardGate);

	if (DoorVariant == EMurimDoorVariant::SlidingLattice)
	{
		const double SlideCm = DoorModel.GetCurrentSlideOffsetCm() * static_cast<double>(HingeSign);
		UpdateRelativePoseIfChanged(PrimaryLeafPivot, FVector(SlideCm, 0.0, 0.0), FRotator::ZeroRotator);
		return;
	}

	const double YawOffsetDeg = DoorModel.GetCurrentYawOffsetDeg() * static_cast<double>(HingeSign);
	UpdateRelativePoseIfChanged(PrimaryLeafPivot, FVector::ZeroVector, FRotator(0.0, YawOffsetDeg, 0.0));
	if (bPaired)
	{
		const int32 VariantIdx = FMath::Clamp(static_cast<int32>(DoorVariant), 0, 3);
		const double SpanCm = ClearOpeningCm > 0.0 ? ClearOpeningCm : DoorConfig.Variants[VariantIdx].ClearWidthCm;
		UpdateRelativePoseIfChanged(SecondaryLeafPivot, FVector(SpanCm, 0.0, 0.0),
		                            FRotator(0.0, 180.0 - YawOffsetDeg, 0.0));
	}
}

bool AMurimDoorActor::TryNudgeCameraClearOnClose(AMurimGhostCamera* ActiveCamera, double DoorNudgeMarginCm)
{
	if (!ActiveCamera || !ClearanceZone)
	{
		return true;
	}

	const FVector CamPos = ActiveCamera->GetActorLocation();
	const FTransform ZoneXform = ClearanceZone->GetComponentTransform();
	const FVector LocalCam = ZoneXform.InverseTransformPosition(CamPos);
	const FVector HalfExtent = ClearanceZone->GetUnscaledBoxExtent();
	const double SphereRadiusCm = ActiveCamera->GetCameraConfig().CollisionSphereRadiusCm;
	const double PadY = SphereRadiusCm + DoorNudgeMarginCm;

	// Compute remaining swept leaf extent along local Y for hinged arcs vs sliding tracks (§2.3).
	const double LeafLenCm = IsPaired() ? (GetSpanCm() * 0.5) : GetSpanCm();
	const double CurYawRad = FMath::DegreesToRadians(FMath::Abs(DoorModel.GetCurrentYawOffsetDeg()));
	const double SweptDepthCm = DoorVariant == EMurimDoorVariant::SlidingLattice
	                                ? 0.0
	                                : LeafLenCm * FMath::Sin(FMath::Min(CurYawRad, PI * 0.5));
	const FSweptRangeY SweptY(SweptDepthCm, HingeSign, PadY);

	const bool bInsideSpanX = FMath::Abs(LocalCam.X) <= (HalfExtent.X + SphereRadiusCm);
	const bool bInsideHeightZ = FMath::Abs(LocalCam.Z) <= (HalfExtent.Z + SphereRadiusCm);
	if (!bInsideSpanX || !SweptY.Contains(LocalCam.Y) || !bInsideHeightZ)
	{
		return true;
	}

	bNudgeAttemptedThisClose = true;
	const double DistToPos = SweptY.Max - LocalCam.Y;
	const double DistToNeg = LocalCam.Y - SweptY.Min;
	// Push toward nearer clear side; tie breaks to local +Y (§2.3).
	const double PushDirSign = (DistToPos <= DistToNeg) ? 1.0 : -1.0;
	const FVector DoorForwardOutY = ZoneXform.GetUnitAxis(EAxis::Y) * PushDirSign;
	const FVector DoorLateralX = ZoneXform.GetUnitAxis(EAxis::X);
	const double NeededDistance = ((PushDirSign > 0.0) ? DistToPos : DistToNeg) + 2.0;

	// Ignore our own closing leaves while sweeping the camera clear of the threshold; walls/frames still block.
	UPrimitiveComponent* const LeafPrimitives[] = {PrimaryLeafMesh, SecondaryLeafMesh, PrimaryLeafCollisionBox,
	                                               SecondaryLeafCollisionBox};
	const FScopedLeafCameraOverlap LeafOverlap(LeafPrimitives);
	return ActiveCamera->NudgeClearOfClosingDoor(DoorForwardOutY, DoorLateralX, NeededDistance);
}
