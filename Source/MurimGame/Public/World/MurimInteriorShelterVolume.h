#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimInteriorShelterVolume.generated.h"

class UBoxComponent;

/**
 * Interior shelter volume placed per enterable building / room in Shuangjin (EC-14, AC-019).
 * Suppresses outdoor height/local fog inside enclosed interiors while overlapping ECC_MurimGhostCamera only.
 */
UCLASS()
class MURIMGAME_API AMurimInteriorShelterVolume : public AActor
{
	GENERATED_BODY()

public:
	AMurimInteriorShelterVolume();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	void ConfigureShelterBox(const FString& InBuildingId, const FVector& BoxCenterCm, const FVector& BoxExtentCm,
	                         float InFogSuppressionAlpha = 0.85f);

	bool ContainsWorldPoint(const FVector& WorldPointCm) const;

	const FString& GetBuildingId() const { return BuildingId; }
	float GetFogSuppressionAlpha() const { return FogSuppressionAlpha; }
	UBoxComponent* GetShelterBoxComponent() const { return ShelterBoxComponent; }

	/** Evaluates max fog suppression at WorldPointCm across all shelter volumes in World. */
	static float EvaluateFogSuppressionAtLocation(UWorld* World, const FVector& WorldPointCm);

private:
	UPROPERTY(VisibleAnywhere, Category = "Murim|Shelter")
	TObjectPtr<UBoxComponent> ShelterBoxComponent = nullptr;

	UPROPERTY(EditAnywhere, Category = "Murim|Shelter")
	FString BuildingId;

	UPROPERTY(EditAnywhere, Category = "Murim|Shelter", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float FogSuppressionAlpha = 0.85f;
};
