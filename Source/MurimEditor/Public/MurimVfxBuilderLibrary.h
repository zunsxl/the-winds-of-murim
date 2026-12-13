#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimVfxBuilderLibrary.generated.h"

class UMaterialInterface;
class UNiagaraSystem;

/**
 * Editor-only Python-to-C++ bridge constructing deterministic native Niagara
 * weather, ambient living-world, and urban flame systems (Mist, RainWithRipples, Snow,
 * AutumnLeaves2x2SubUV, BlossomPetals2x2SubUV, SunlitMotes, Fireflies, WindGustStreaks,
 * HearthFlame, BeaconFlame) with User.SpawnRateScale, User.SimulationSpeed,
 * User.WindVector, User.UrbanLightWeight, and CPU+GPU User.ShelterRoofBoxes (90 Float4).
 * Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimVfxBuilderLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|VFX")
	static UNiagaraSystem* BuildWeatherNiagaraSystem(
		const FString& PackagePath,
		const FString& SystemKind,
		UMaterialInterface* PrimaryMaterial,
		UMaterialInterface* SecondaryMaterial,
		int32 MaxParticles);
};
