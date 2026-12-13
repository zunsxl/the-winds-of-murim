#include "World/MurimBerthActor.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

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
	LineASocket->SetRelativeLocation(FVector(-320.0f, 0.0f, 90.0f));

	LineBSocket = CreateDefaultSubobject<USceneComponent>(TEXT("LineB"));
	LineBSocket->SetupAttachment(HullPivot);
	LineBSocket->SetRelativeLocation(FVector(320.0f, 0.0f, 90.0f));

	RebuildStationaryEnvelope(12.0);
}

void AMurimBerthActor::BeginPlay()
{
	Super::BeginPlay();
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

	if (LineASocket)
	{
		LineASocket->SetRelativeLocation(FVector(-HalfLengthCm * 0.80f, 0.0f, FMath::Min(110.0f, HullHeightCm * 0.45f)));
	}
	if (LineBSocket)
	{
		LineBSocket->SetRelativeLocation(FVector(HalfLengthCm * 0.80f, 0.0f, FMath::Min(110.0f, HullHeightCm * 0.45f)));
	}
	RebuildStationaryEnvelope(15.0);
}

void AMurimBerthActor::AssignHullMesh(UStaticMesh* InHullMesh)
{
	if (HullMeshComponent)
	{
		HullMeshComponent->SetStaticMesh(InHullMesh);
		HullMeshComponent->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HullMeshComponent->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
	}
}

void AMurimBerthActor::RebuildStationaryEnvelope(double MaxHeaveCm)
{
	if (!StationaryEnvelopeCollision)
	{
		return;
	}
	const float SinMaxTilt = FMath::Sin(FMath::DegreesToRadians(static_cast<float>(FMurimMotionModel::MaxBerthTiltDeg)));
	const float PadX = HullHeightCm * SinMaxTilt + 8.0f;
	const float PadY = HullHeightCm * SinMaxTilt + 8.0f;
	const float PadZ = static_cast<float>(MaxHeaveCm) + FMath::Max(HalfLengthCm, HalfBeamCm) * SinMaxTilt + 8.0f;
	const float HalfZ = HullHeightCm * 0.5f + PadZ;
	StationaryEnvelopeCollision->SetBoxExtent(FVector(HalfLengthCm + PadX, HalfBeamCm + PadY, HalfZ), true);
	StationaryEnvelopeCollision->SetRelativeLocation(FVector(0.0f, 0.0f, HullHeightCm * 0.5f));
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

FVector AMurimBerthActor::EvaluateMooringLinePoint(bool bLineB, double S01, const FMurimMotionModel& MotionModel) const
{
	const double S = FMath::Clamp(S01, 0.0, 1.0);
	const FVector Start = bLineB ? GetLineBSocketWorldLocation() : GetLineASocketWorldLocation();
	const FVector End = bLineB ? ShoreAnchorBWorldCm : ShoreAnchorAWorldCm;
	FVector Pt = FMath::Lerp(Start, End, S);
	Pt.Z += MotionModel.EvaluateMooringSagCm(S);
	return Pt;
}
