#include "World/MurimBerthActor.h"

#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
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
	constexpr int32 MooringSegmentCount = 6;
	constexpr double MooringRopeRadiusCm = 3.5;
	constexpr double BasicCylinderHalfHeightCm = 50.0;
	constexpr double BasicCylinderRadiusCm = 50.0;
	constexpr double DefaultMooringMaxSagCm = 18.0;
	constexpr double MooringEndpointDirtyThresholdCm = 0.25;
	constexpr double MooringEndpointDirtyThresholdSqCm =
	    MooringEndpointDirtyThresholdCm * MooringEndpointDirtyThresholdCm;
	constexpr double MooringNearDistCm = 4000.0;
	constexpr double MooringMidDistCm = 10000.0;
	constexpr double MooringMidDeadbandCm = 1.5;
	constexpr double MooringFarDeadbandCm = 4.0;
	constexpr double HullHeaveDeadbandCm = 0.05;
	constexpr double HullAngleDeadbandDeg = 0.02;
	constexpr double CollarHeaveDeadbandCm = 0.5;
	constexpr float CollarIntensityDeadband = 0.02f;
	constexpr double CollarPhaseStepSec = 0.1;

	double ResolveMooringDeadbandSqCm(double DistanceToCameraCm)
	{
		if (DistanceToCameraCm > MooringMidDistCm)
		{
			return MooringFarDeadbandCm * MooringFarDeadbandCm;
		}
		if (DistanceToCameraCm > MooringNearDistCm)
		{
			return MooringMidDeadbandCm * MooringMidDeadbandCm;
		}
		return MooringEndpointDirtyThresholdSqCm;
	}

	bool AreMooringEndpointsWithinDeadband(const FVector& Start, const FVector& End, const FVector& CachedStart,
	                                       const FVector& CachedEnd, double ThresholdSqCm)
	{
		return FVector::DistSquared(Start, CachedStart) < ThresholdSqCm &&
		       FVector::DistSquared(End, CachedEnd) < ThresholdSqCm;
	}

	bool ShouldSkipFarUnrenderedMooring(const UInstancedStaticMeshComponent& LineMesh, double DistanceToCameraCm,
	                                    bool bForceUpdate)
	{
		return !bForceUpdate && DistanceToCameraCm > MooringMidDistCm && LineMesh.IsVisible() &&
		       !LineMesh.WasRecentlyRendered(0.5f);
	}

	bool NeedsFullMooringRenderState(const UInstancedStaticMeshComponent& LineMesh, bool bForceUpdate)
	{
		return bForceUpdate || !LineMesh.IsVisible() || LineMesh.GetInstanceCount() != MooringSegmentCount;
	}

	/** A part that is only seen: no collision, overlaps, navigation or shadow. */
	void SetUpVisualOnlyMesh(UStaticMeshComponent* Comp, USceneComponent* Parent)
	{
		Comp->SetupAttachment(Parent);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(false);
	}

	void EnsureBasicCylinderMesh(UStaticMeshComponent* Comp)
	{
		if (!Comp || Comp->GetStaticMesh() != nullptr)
		{
			return;
		}
		static const FSoftObjectPath BasicCylinderPath(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
		const TSoftObjectPtr<UStaticMesh> SoftCylinder(BasicCylinderPath);
		UStaticMesh* CylinderMesh = SoftCylinder.Get();
		if (!CylinderMesh)
		{
			CylinderMesh = SoftCylinder.LoadSynchronous();
		}
		if (CylinderMesh)
		{
			Comp->SetStaticMesh(CylinderMesh);
		}
	}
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

	MooringLineAMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("MooringLineAMesh"));
	SetUpVisualOnlyMesh(MooringLineAMesh, BerthRoot);
	MooringLineBMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("MooringLineBMesh"));
	SetUpVisualOnlyMesh(MooringLineBMesh, BerthRoot);
	WaterDisturbanceCollar = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WaterDisturbanceCollar"));
	SetUpVisualOnlyMesh(WaterDisturbanceCollar, BerthRoot);

	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
	UpdateWaterDisturbanceVisual(0.0, true);
}

void AMurimBerthActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	EnsureBasicCylinderMesh(MooringLineAMesh);
	EnsureBasicCylinderMesh(MooringLineBMesh);
	EnsureBasicCylinderMesh(WaterDisturbanceCollar);
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
	UpdateMooringLineVisual(MooringLineAMesh, false, nullptr, true);
	UpdateMooringLineVisual(MooringLineBMesh, true, nullptr, true);
	UpdateWaterDisturbanceVisual(LastPhaseSec, true);
}

void AMurimBerthActor::BeginPlay()
{
	Super::BeginPlay();
	EnsureBasicCylinderMesh(MooringLineAMesh);
	EnsureBasicCylinderMesh(MooringLineBMesh);
	EnsureBasicCylinderMesh(WaterDisturbanceCollar);
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
	UpdateMooringLineVisual(MooringLineAMesh, false, nullptr, true);
	UpdateMooringLineVisual(MooringLineBMesh, true, nullptr, true);
	UpdateWaterDisturbanceVisual(LastPhaseSec, true);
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
	MooringLineCache[0] = FMooringLineVisualCache{};
	MooringLineCache[1] = FMooringLineVisualCache{};
	ScratchSegmentTransforms.Reset();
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
	bHasLastPhase = false;
	bHasAppliedHullPose = false;
	bHasWaterDisturbanceCache = false;
	MooringLineCache[0].bValid = false;
	MooringLineCache[1].bValid = false;

	EnsureBasicCylinderMesh(MooringLineAMesh);
	EnsureBasicCylinderMesh(MooringLineBMesh);
	EnsureBasicCylinderMesh(WaterDisturbanceCollar);
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
	UpdateMooringLineVisual(MooringLineAMesh, false, nullptr, true);
	UpdateMooringLineVisual(MooringLineBMesh, true, nullptr, true);
	UpdateWaterDisturbanceVisual(LastPhaseSec, true);
}

void AMurimBerthActor::AssignHullMesh(UStaticMesh* InHullMesh)
{
	if (HullMeshComponent)
	{
		HullMeshComponent->SetStaticMesh(InHullMesh);
		HullMeshComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HullMeshComponent->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
	}
	bHasLastPhase = false;
	MooringLineCache[0].bValid = false;
	MooringLineCache[1].bValid = false;
	SyncSocketsFromMeshOrOverrides();
	RebuildStationaryEnvelope(BerthDefaultMaxHeaveCm);
}

void AMurimBerthActor::SetExplicitSocketOverrides(
	const FVector& InLineALocalCm,
	const FVector& InLineBLocalCm,
	const FVector& InRigRootLocalCm)
{
	bUseExplicitSocketOverrides = true;
	bHasLastPhase = false;
	MooringLineCache[0].bValid = false;
	MooringLineCache[1].bValid = false;
	LineALocalCm = InLineALocalCm;
	LineBLocalCm = InLineBLocalCm;
	RigRootLocalCm = InRigRootLocalCm;
	SyncSocketsFromMeshOrOverrides();
}

void AMurimBerthActor::ClearExplicitSocketOverrides()
{
	bUseExplicitSocketOverrides = false;
	bHasLastPhase = false;
	MooringLineCache[0].bValid = false;
	MooringLineCache[1].bValid = false;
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

	if (LineASocket && !LineASocket->GetRelativeLocation().Equals(ResolvedLineA, 1e-3))
	{
		LineASocket->SetRelativeLocation(ResolvedLineA);
	}
	if (LineBSocket && !LineBSocket->GetRelativeLocation().Equals(ResolvedLineB, 1e-3))
	{
		LineBSocket->SetRelativeLocation(ResolvedLineB);
	}
	if (RigRoot && !RigRoot->GetRelativeLocation().Equals(ResolvedRigRoot, 1e-3))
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
	if (!StationaryEnvelopeCollision->GetUnscaledBoxExtent().Equals(Extent, 1e-2))
	{
		StationaryEnvelopeCollision->SetBoxExtent(Extent, false);
	}
	if (!StationaryEnvelopeCollision->GetRelativeLocation().Equals(Center, 1e-2))
	{
		StationaryEnvelopeCollision->SetRelativeLocation(Center);
	}
}

void AMurimBerthActor::EnsureMooringLineInstances(UInstancedStaticMeshComponent* LineMesh)
{
	if (!LineMesh)
	{
		return;
	}
	if (LineMesh->GetInstanceCount() == MooringSegmentCount)
	{
		return;
	}
	LineMesh->ClearInstances();
	const FTransform ZeroXform(FQuat::Identity, FVector::ZeroVector, FVector(0.01, 0.01, 0.01));
	for (int32 Seg = 0; Seg < MooringSegmentCount; ++Seg)
	{
		LineMesh->AddInstance(ZeroXform, /*bWorldSpace=*/false);
	}
}

void AMurimBerthActor::RebuildMooringSegmentTransforms(
	bool bLineB,
	const FVector& Start,
	const FVector& End,
	const FMurimMotionModel* MotionModel)
{
	auto EvalPoint = [&](double S) -> FVector
	{
		if (MotionModel)
		{
			return EvaluateMooringLinePoint(bLineB, S, *MotionModel);
		}
		FVector Pt = FMath::Lerp(Start, End, S);
		Pt.Z += -4.0 * S * (1.0 - S) * DefaultMooringMaxSagCm;
		return Pt;
	};

	const double InvCount = 1.0 / static_cast<double>(MooringSegmentCount);
	const double RopeScaleXY = MooringRopeRadiusCm / BasicCylinderRadiusCm;
	ScratchSegmentTransforms.Reset();
	if (ScratchSegmentTransforms.Max() < MooringSegmentCount)
	{
		ScratchSegmentTransforms.Reserve(MooringSegmentCount);
	}
	FVector P0 = EvalPoint(0.0);
	for (int32 Seg = 0; Seg < MooringSegmentCount; ++Seg)
	{
		const FVector P1 = EvalPoint(static_cast<double>(Seg + 1) * InvCount);
		const FVector Delta = P1 - P0;
		const double SegLen = FMath::Max(Delta.Size(), 1.0);
		const FVector Dir = Delta / SegLen;
		const FQuat Rot = FRotationMatrix::MakeFromZ(Dir).ToQuat();
		const FVector Mid = 0.5 * (P0 + P1);
		const FVector Scale(RopeScaleXY, RopeScaleXY, SegLen / (2.0 * BasicCylinderHalfHeightCm));
		ScratchSegmentTransforms.Emplace(Rot, Mid, Scale);
		P0 = P1;
	}
}

void AMurimBerthActor::UpdateMooringLineVisual(
	UInstancedStaticMeshComponent* LineMesh,
	bool bLineB,
	const FMurimMotionModel* MotionModel,
	bool bForceUpdate,
	double DistanceToCameraCm)
{
	if (!LineMesh || ShouldSkipFarUnrenderedMooring(*LineMesh, DistanceToCameraCm, bForceUpdate))
	{
		return;
	}
	FMooringLineVisualCache& Cache = MooringLineCache[bLineB ? 1 : 0];
	const FVector Start = bLineB ? GetLineBSocketWorldLocation() : GetLineASocketWorldLocation();
	const FVector End = bLineB ? ShoreAnchorBWorldCm : ShoreAnchorAWorldCm;
	if (Start.Equals(End, 1.0) || End.IsNearlyZero(1e-3))
	{
		Cache.bValid = false;
		if (LineMesh->IsVisible())
		{
			LineMesh->SetVisibility(false, false);
		}
		return;
	}
	const bool bHasMotionModel = (MotionModel != nullptr);
	const bool bNeedsFullRenderState = NeedsFullMooringRenderState(*LineMesh, bForceUpdate);
	const bool bCacheFresh = !bNeedsFullRenderState && Cache.bValid && Cache.bUsedMotionModel == bHasMotionModel;
	if (bCacheFresh && AreMooringEndpointsWithinDeadband(Start, End, Cache.LastStartWorldCm, Cache.LastEndWorldCm,
	                                                     ResolveMooringDeadbandSqCm(DistanceToCameraCm)))
	{
		return;
	}
	EnsureMooringLineInstances(LineMesh);
	if (!LineMesh->IsVisible())
	{
		LineMesh->SetVisibility(true, false);
	}
	RebuildMooringSegmentTransforms(bLineB, Start, End, MotionModel);
	LineMesh->BatchUpdateInstancesTransforms(
		0, ScratchSegmentTransforms, /*bWorldSpace=*/true, /*bMarkRenderStateDirty=*/bNeedsFullRenderState,
		/*bTeleport=*/true);
	if (!bNeedsFullRenderState)
	{
		LineMesh->MarkRenderInstancesDirty();
	}
	Cache.bValid = true;
	Cache.bUsedMotionModel = bHasMotionModel;
	Cache.LastStartWorldCm = Start;
	Cache.LastEndWorldCm = End;
}

void AMurimBerthActor::UpdateWaterDisturbanceVisual(double PhaseSec, bool bForceUpdate)
{
	if (!WaterDisturbanceCollar)
	{
		return;
	}
	const float SpeedNorm = FMath::Clamp(FMath::Abs(LastVerticalSpeedCmPerSec) / 24.0f, 0.0f, 1.0f);
	const float PhaseRipple = 0.5f + 0.5f * FMath::Sin(static_cast<float>(PhaseSec) * 1.8f);
	LastWaterDisturbanceIntensity = FMath::Clamp(0.25f + 0.55f * SpeedNorm + 0.20f * PhaseRipple, 0.0f, 1.0f);

	const bool bTransformDirty =
	    bForceUpdate || !bHasWaterDisturbanceCache ||
	    FMath::Abs(LastHeaveCm - LastCollarHeaveCm) >= CollarHeaveDeadbandCm ||
	    FMath::Abs(LastWaterDisturbanceIntensity - LastCollarIntensity) >= CollarIntensityDeadband;
	const bool bDataDirty = bTransformDirty || FMath::Abs(PhaseSec - LastCollarPhaseSec) >= CollarPhaseStepSec;
	if (!bDataDirty)
	{
		return;
	}
	if (bTransformDirty)
	{
		const double Pulse = 1.0 + 0.04 * static_cast<double>(LastWaterDisturbanceIntensity);
		const double ScaleX = (static_cast<double>(HalfLengthCm) * 1.12 * Pulse) / BasicCylinderRadiusCm;
		const double ScaleY = (static_cast<double>(HalfBeamCm) * 1.18 * Pulse) / BasicCylinderRadiusCm;
		WaterDisturbanceCollar->SetRelativeTransform(
		    FTransform(FQuat::Identity, FVector(0.0, 0.0, LastHeaveCm * 0.15), FVector(ScaleX, ScaleY, 0.04)));
		LastCollarHeaveCm = LastHeaveCm;
		LastCollarIntensity = LastWaterDisturbanceIntensity;
	}
	WaterDisturbanceCollar->SetCustomPrimitiveDataVector4(
	    0, FVector4(LastWaterDisturbanceIntensity, static_cast<float>(FMath::Fmod(PhaseSec, 60.0)),
	                static_cast<float>(LastHeaveCm), LastVerticalSpeedCmPerSec));
	LastCollarPhaseSec = PhaseSec;
	bHasWaterDisturbanceCache = true;
}

bool AMurimBerthActor::GetMooringLineRenderedEndpoints(
	bool bLineB,
	FVector& OutStartWorldCm,
	FVector& OutEndWorldCm) const
{
	const UInstancedStaticMeshComponent* LineMesh = bLineB ? MooringLineBMesh.Get() : MooringLineAMesh.Get();
	if (!LineMesh || LineMesh->GetInstanceCount() < 1)
	{
		return false;
	}
	FTransform FirstXform;
	FTransform LastXform;
	if (!LineMesh->GetInstanceTransform(0, FirstXform, /*bWorldSpace=*/true)
		|| !LineMesh->GetInstanceTransform(LineMesh->GetInstanceCount() - 1, LastXform, /*bWorldSpace=*/true))
	{
		return false;
	}
	OutStartWorldCm = FirstXform.TransformPosition(FVector(0.0, 0.0, -BasicCylinderHalfHeightCm));
	OutEndWorldCm = LastXform.TransformPosition(FVector(0.0, 0.0, BasicCylinderHalfHeightCm));
	return true;
}

void AMurimBerthActor::ApplyMotionPose(const FMurimMotionModel& MotionModel, double PhaseSec,
                                       double DistanceToCameraCm)
{
	if (bHasLastPhase && FMath::IsNearlyEqual(PhaseSec, LastPhaseSec, 1e-6))
	{
		return;
	}
	const double PrevHeaveCm = LastHeaveCm;
	const FVector RootLoc = GetActorLocation();
	FMurimBerthPlacement Berth;
	Berth.RootXCm = RootLoc.X;
	Berth.RootYCm = RootLoc.Y;
	Berth.YawDeg = static_cast<double>(GetActorRotation().Yaw);
	Berth.HalfLengthCm = static_cast<double>(HalfLengthCm);
	Berth.HalfBeamCm = static_cast<double>(HalfBeamCm);
	Berth.SettingIndex = WaterSettingIndex;
	MotionModel.EvaluateBerthPose(PhaseSec, Berth, LastHeaveCm, LastPitchDeg, LastRollDeg);

	if (bHasLastPhase)
	{
		const double Dt = PhaseSec - LastPhaseSec;
		if (FMath::Abs(Dt) > 1e-4)
		{
			LastVerticalSpeedCmPerSec = static_cast<float>((LastHeaveCm - PrevHeaveCm) / Dt);
		}
	}
	LastPhaseSec = PhaseSec;
	bHasLastPhase = true;

	const bool bHullDirty = !bHasAppliedHullPose ||
	                        FMath::Abs(LastHeaveCm - AppliedHullHeaveCm) >= HullHeaveDeadbandCm ||
	                        FMath::Abs(LastPitchDeg - AppliedHullPitchDeg) >= HullAngleDeadbandDeg ||
	                        FMath::Abs(LastRollDeg - AppliedHullRollDeg) >= HullAngleDeadbandDeg;
	if (HullPivot && bHullDirty)
	{
		HullPivot->SetRelativeLocationAndRotation(
			FVector(0.0, 0.0, LastHeaveCm), FRotator(LastPitchDeg, 0.0, LastRollDeg));
		AppliedHullHeaveCm = LastHeaveCm;
		AppliedHullPitchDeg = LastPitchDeg;
		AppliedHullRollDeg = LastRollDeg;
		bHasAppliedHullPose = true;
	}

	UpdateMooringLineVisual(MooringLineAMesh, false, &MotionModel, false, DistanceToCameraCm);
	UpdateMooringLineVisual(MooringLineBMesh, true, &MotionModel, false, DistanceToCameraCm);
	UpdateWaterDisturbanceVisual(PhaseSec, false);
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
