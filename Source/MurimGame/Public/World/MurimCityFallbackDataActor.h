#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimCityFallbackDataActor.generated.h"

USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimCookedCoverBoxRecord
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	FString Id;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	FVector MinCm = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	FVector MaxCm = FVector::ZeroVector;
};

USTRUCT(BlueprintType)
struct MURIMGAME_API FMurimCookedAirLinkRecord
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	FString Id;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	TArray<FVector> PointsCm;
};

/**
 * Non-spatial cooked fallback metadata actor packaged with L_Shuangjin (§3).
 * Supplies immutable cover boxes, air return links, and door fallback metadata
 * if runtime JSON data is missing, malformed, oversized, or revision-mismatched.
 */
UCLASS(NotPlaceable)
class MURIMGAME_API AMurimCityFallbackDataActor : public AActor
{
	GENERATED_BODY()

public:
	AMurimCityFallbackDataActor();

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	int32 DataRevision = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	TArray<FMurimCookedCoverBoxRecord> FallbackCoverBoxes;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Murim|CityFallback")
	TArray<FMurimCookedAirLinkRecord> FallbackAirLinks;

	void ExtractBuildingShelters(TArray<FMurimBuildingShelterSpec>& OutShelters) const;
};
