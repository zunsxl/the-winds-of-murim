#include "World/MurimInteriorShelterVolume.h"
#include "Components/BoxComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "EngineUtils.h"

AMurimInteriorShelterVolume::AMurimInteriorShelterVolume()
{
	PrimaryActorTick.bCanEverTick = false;

	ShelterBoxComponent = CreateDefaultSubobject<UBoxComponent>(TEXT("ShelterBoxComponent"));
	RootComponent = ShelterBoxComponent;

	ShelterBoxComponent->SetCollisionProfileName(MurimCollisionProfiles::GetInteriorShelterProfileName());
	ShelterBoxComponent->SetGenerateOverlapEvents(false);
	ShelterBoxComponent->CanCharacterStepUpOn = ECB_No;
	ShelterBoxComponent->SetHiddenInGame(true);
	ShelterBoxComponent->SetBoxExtent(FVector(400.0, 400.0, 200.0));
}

void AMurimInteriorShelterVolume::BeginPlay()
{
	Super::BeginPlay();
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TW->RegisterShelterVolume(this);
		}
	}
}

void AMurimInteriorShelterVolume::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TW->UnregisterShelterVolume(this);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AMurimInteriorShelterVolume::ConfigureShelterBox(const FString& InBuildingId, const FVector& BoxCenterCm,
                                                       const FVector& BoxExtentCm, float InFogSuppressionAlpha)
{
	BuildingId = InBuildingId;
	FogSuppressionAlpha = FMath::Clamp(InFogSuppressionAlpha, 0.0f, 1.0f);
	SetActorLocation(BoxCenterCm);
	if (ShelterBoxComponent)
	{
		ShelterBoxComponent->SetBoxExtent(BoxExtentCm.ComponentMax(FVector(10.0, 10.0, 10.0)), false);
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TW->RegisterShelterVolume(this);
		}
	}
}

bool AMurimInteriorShelterVolume::ContainsWorldPoint(const FVector& WorldPointCm) const
{
	if (!ShelterBoxComponent)
	{
		return false;
	}
	const FVector LocalPt = ShelterBoxComponent->GetComponentTransform().InverseTransformPosition(WorldPointCm);
	const FVector Extent = ShelterBoxComponent->GetUnscaledBoxExtent();
	return FMath::Abs(LocalPt.X) <= Extent.X && FMath::Abs(LocalPt.Y) <= Extent.Y &&
	       FMath::Abs(LocalPt.Z) <= Extent.Z;
}

float AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(UWorld* World, const FVector& WorldPointCm)
{
	if (!World)
	{
		return 0.0f;
	}
	float MaxSuppression = 0.0f;
	for (TActorIterator<AMurimInteriorShelterVolume> It(World); It; ++It)
	{
		if (const AMurimInteriorShelterVolume* Volume = *It)
		{
			if (Volume->ContainsWorldPoint(WorldPointCm))
			{
				MaxSuppression = FMath::Max(MaxSuppression, Volume->GetFogSuppressionAlpha());
			}
		}
	}
	return MaxSuppression;
}
