#include "World/MurimBerthActor.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/World.h"

namespace
{
	const FName BerthLineASocketName(TEXT("LineA"));
	const FName BerthLineBSocketName(TEXT("LineB"));
	const FName BerthRigRootSocketName(TEXT("RigRoot"));
	constexpr double BerthDefaultMaxHeaveCm = 15.0;
}

AMurimBerthActor::AMurimBerthActor()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
	Tags.AddUnique(MurimSceneTags::Berth);

	BerthRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BerthRoot"));
	SetRootComponent(BerthRoot);

	StationaryEnvelopeCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("StationaryEnvelopeCollision"));
	StationaryEnvelopeCollision->SetupAttachment(BerthRoot);
	StationaryEnvelopeCollision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	StationaryEnvelopeCollision->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	StationaryEnvelopeCollision->SetGenerateOverlapEvents(false);

	HullPivot = CreateDefaultSubobject<USceneComponent>(TEXT("HullPivot"));
	HullPivot->SetupAttachment(BerthRoot);

	HullMeshComponent = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HullMeshComponent"));
	HullMeshComponent->SetupAttachment(HullPivot);
	HullMeshComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HullMeshComponent->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
	HullMeshComponent->SetGenerateOverlapEvents(false);

	RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
	RigRoot->SetupAttachment(HullPivot);

	LineASocket = CreateDefaultSubobject<USceneComponent>(TEXT("LineA"));
	LineASocket->SetupAttachment(HullPivot);

	LineBSocket = CreateDefaultSubobject<USceneComponent>(TEXT("LineB"));
	LineBSocket->SetupAttachment(HullPivot);

	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
}

void AMurimBerthActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
}

void AMurimBerthActor::BeginPlay()
{
	Super::BeginPlay();
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* Sub = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			Sub->RegisterBerthActor(this);
		}
	}
}

void AMurimBerthActor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* Sub = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			Sub->UnregisterBerthActor(this);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AMurimBerthActor::ConfigureBerth(
	const FString& InBerthId,
	int32 InWaterSettingIndex,
	float InHalfLengthCm,
	float InHalfBeamCm,
	float InHullHeightCm,
	const FVector& InShoreAnchorAWorldCm,
	const FVector& InShoreAnchorBWorldCm)
{
	BerthId = InBerthId;
	WaterSettingIndex = FMath::Clamp(InWaterSettingIndex, 0, 5);
	HalfLengthCm = FMath::Max(100.0f, InHalfLengthCm);
	HalfBeamCm = FMath::Max(60.0f, InHalfBeamCm);
	HullHeightCm = FMath::Max(80.0f, InHullHeightCm);
	ShoreAnchorAWorldCm = InShoreAnchorAWorldCm;
	ShoreAnchorBWorldCm = InShoreAnchorBWorldCm;

	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
}

void AMurimBerthActor::AssignHullMesh(UStaticMesh* InHullMesh)
{
	if (HullMeshComponent)
	{
		HullMeshComponent->SetStaticMesh(InHullMesh);
		HullMeshComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HullMeshComponent->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
	}
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
}

void AMurimBerthActor::SetExplicitSocketOverrides(
	const FVector& InLineALocalCm,
	const FVector& InLineBLocalCm,
	const FVector& InRigRootLocalCm)
{
	bUseExplicitSocketOverrides = true;
	LineALocalCm = InLineALocalCm;
	LineBLocalCm = InLineBLocalCm;
	RigRootLocalCm = InRigRootLocalCm;
	SyncSocketsFromMeshOrOverrides();
}

void AMurimBerthActor::ClearExplicitSocketOverrides()
{
	bUseExplicitSocketOverrides = false;
	SyncSocketsFromMeshOrOverrides();
}

void AMurimBerthActor::SyncSocketsFromMeshOrOverrides()
{
	// Catalog_005.json / shuangjin_common.py::_waterfront vessel socket defaults:
	// LineA = (-length*0.35, 0, round(beam*0.4)) == (-HalfLength*0.70, 0, round(HalfBeam*0.80))
	const double DefaultSocketZ = FMath::RoundToDouble(static_cast<double>(HalfBeamCm) * 0.8);
	const double DefaultLineX = static_cast<double>(HalfLengthCm) * 0.70;
	const FVector CatalogLineA(-DefaultLineX, 0.0, DefaultSocketZ);
	const FVector CatalogLineB(DefaultLineX, 0.0, DefaultSocketZ);
	const FVector CatalogRigRoot(0.0, 0.0, DefaultSocketZ);

	const UStaticMesh* StaticMesh = HullMeshComponent ? HullMeshComponent->GetStaticMesh() : nullptr;
	const FTransform MeshRelTransform = HullMeshComponent ? HullMeshComponent->GetRelativeTransform() : FTransform::Identity;

	auto ResolveSocketLocal = [&](const FName SocketName, const FVector& ExplicitOverride, const FVector& CatalogFallback) -> FVector
	{
		if (bUseExplicitSocketOverrides)
		{
			return ExplicitOverride;
		}
		if (StaticMesh)
		{
			if (const UStaticMeshSocket* MeshSocket = StaticMesh->FindSocket(SocketName))
			{
				return MeshRelTransform.TransformPosition(MeshSocket->RelativeLocation);
			}
		}
		return CatalogFallback;
	};

	const FVector ResolvedLineA = ResolveSocketLocal(BerthLineASocketName, LineALocalCm, CatalogLineA);
	const FVector ResolvedLineB = ResolveSocketLocal(BerthLineBSocketName, LineBLocalCm, CatalogLineB);
	const FVector ResolvedRigRoot = ResolveSocketLocal(BerthRigRootSocketName, RigRootLocalCm, CatalogRigRoot);

	if (LineASocket)
	{
		LineASocket->SetRelativeLocation(ResolvedLineA);
	}
	if (LineBSocket)
	{
		LineBSocket->SetRelativeLocation(ResolvedLineB);
	}
	if (RigRoot)
	{
		RigRoot->SetRelativeLocation(ResolvedRigRoot);
	}
}

void AMurimBerthActor::RebuildStationaryEnvelope(double MaxHeaveCm)
{
	if (!StationaryEnvelopeCollision)
	{
		return;
	}

	FBox BaseLocalBox(
		FVector(-static_cast<double>(HalfLengthCm), -static_cast<double>(HalfBeamCm), 0.0),
		FVector(static_cast<double>(HalfLengthCm), static_cast<double>(HalfBeamCm), static_cast<double>(HullHeightCm)));

	if (HullMeshComponent)
	{
		if (const UStaticMesh* Mesh = HullMeshComponent->GetStaticMesh())
		{
			FBox MeshLocalBox = Mesh->GetBoundingBox();
			if (!MeshLocalBox.IsValid || MeshLocalBox.GetExtent().IsNearlyZero())
			{
				MeshLocalBox = Mesh->GetBounds().GetBox();
			}
			if (MeshLocalBox.IsValid && !MeshLocalBox.GetExtent().IsNearlyZero())
			{
				BaseLocalBox = MeshLocalBox.TransformBy(HullMeshComponent->GetRelativeTransform());
			}
		}
	}

	const double SinMaxTilt = FMath::Sin(FMath::DegreesToRadians(FMurimMotionModel::MaxBerthTiltDeg));
	const double MaxAbsX = FMath::Max(FMath::Abs(BaseLocalBox.Min.X), FMath::Abs(BaseLocalBox.Max.X));
	const double MaxAbsY = FMath::Max(FMath::Abs(BaseLocalBox.Min.Y), FMath::Abs(BaseLocalBox.Max.Y));
	const double MaxAbsZ = FMath::Max(FMath::Abs(BaseLocalBox.Min.Z), FMath::Abs(BaseLocalBox.Max.Z));

	const double PadX = MaxAbsZ * SinMaxTilt + 8.0;
	const double PadY = MaxAbsZ * SinMaxTilt + 8.0;
	const double PadZ = FMath::Max(0.0, MaxHeaveCm) + (MaxAbsX + MaxAbsY) * SinMaxTilt + 8.0;

	const FVector Center = BaseLocalBox.GetCenter();
	const FVector Extent = BaseLocalBox.GetExtent() + FVector(PadX, PadY, PadZ);
	StationaryEnvelopeCollision->SetBoxExtent(Extent, true);
	StationaryEnvelopeCollision->SetRelativeLocation(Center);
}

void AMurimBerthActor::ApplyMotionPose(const FMurimMotionModel& MotionModel, double PhaseSec)
{
	const FVector RootLoc = GetActorLocation();
	const double YawDeg = static_cast<double>(GetActorRotation().Yaw);
	MotionModel.EvaluateBerthPose(
		PhaseSec,
		RootLoc.X,
		RootLoc.Y,
		YawDeg,
		static_cast<double>(HalfLengthCm),
		static_cast<double>(HalfBeamCm),
		WaterSettingIndex,
		LastHeaveCm,
		LastPitchDeg,
		LastRollDeg);

	if (HullPivot)
	{
		HullPivot->SetRelativeLocation(FVector(0.0, 0.0, LastHeaveCm));
		HullPivot->SetRelativeRotation(FRotator(LastPitchDeg, 0.0, LastRollDeg));
	}
}

FVector AMurimBerthActor::GetLineASocketWorldLocation() const
{
	return LineASocket ? LineASocket->GetComponentLocation() : GetActorLocation();
}

FVector AMurimBerthActor::GetLineBSocketWorldLocation() const
{
	return LineBSocket ? LineBSocket->GetComponentLocation() : GetActorLocation();
}

FVector AMurimBerthActor::GetRigRootWorldLocation() const
{
	return RigRoot ? RigRoot->GetComponentLocation() : GetActorLocation();
}

FVector AMurimBerthActor::GetLineASocketLocalLocation() const
{
	return LineASocket ? LineASocket->GetRelativeLocation() : FVector::ZeroVector;
}

FVector AMurimBerthActor::GetLineBSocketLocalLocation() const
{
	return LineBSocket ? LineBSocket->GetRelativeLocation() : FVector::ZeroVector;
}

FVector AMurimBerthActor::GetRigRootLocalLocation() const
{
	return RigRoot ? RigRoot->GetRelativeLocation() : FVector::ZeroVector;
}

FVector AMurimBerthActor::EvaluateMooringLinePoint(bool bLineB, double S01, const FMurimMotionModel& MotionModel) const
{
	const double S = FMath::Clamp(S01, 0.0, 1.0);
	const FVector Start = bLineB ? GetLineBSocketWorldLocation() : GetLineASocketWorldLocation();
	const FVector End = bLineB ? ShoreAnchorBWorldCm : ShoreAnchorAWorldCm;
	FVector Pt = FMath::Lerp(Start, End, S);
	Pt.Z += MotionModel.EvaluateMooringSagCm(S);
	return Pt;
}
