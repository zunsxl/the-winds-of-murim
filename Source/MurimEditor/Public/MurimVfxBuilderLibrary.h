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
 * HearthFlame, BeaconFlame) and GPU-batched SJ_* local sites with User.SpawnRateScale,
 * User.SimulationSpeed, User.WindVector, User.UrbanLightWeight, User.SourceLocations/SourceExtents,
 * and CPU+GPU User.ShelterRoofBoxes.
 * Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimVfxBuilderLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|VFX")
	static UNiagaraSystem* BuildWeatherNiagaraSystem(const FString& PackagePath, const FString& SystemKind,
	                                                 UMaterialInterface* PrimaryMaterial,
	                                                 UMaterialInterface* SecondaryMaterial, int32 MaxParticles);

	/** Builds multiple temp/editor Niagara systems and dispatches their compilation concurrently across worker threads. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|VFX")
	static TArray<UNiagaraSystem*> BuildWeatherNiagaraSystemsBatch(const TArray<FString>& PackagePaths,
	                                                               const TArray<FString>& SystemKinds,
	                                                               UMaterialInterface* PrimaryMaterial,
	                                                               UMaterialInterface* SecondaryMaterial,
	                                                               const TArray<int32>& MaxParticlesList);

	/** One bank wall batch. Bake the exact ordered source list for matching the placed actor on load. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|VFX")
	static UNiagaraSystem* BuildCrossingsBankRunoff(UMaterialInterface* Material, const TArray<FVector>& OutletsCm);
};
