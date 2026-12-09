#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimVfxBuilderLibrary.generated.h"

class UMaterialInterface;
class UNiagaraSystem;

/**
 * Editor-only Python-to-C++ bridge constructing deterministic native Niagara
 * weather and ambient living-world systems (Mist, RainWithRipples, Snow,
 * AutumnLeaves2x2SubUV, BlossomPetals2x2SubUV, SunlitMotes, Fireflies, WindGustStreaks)
 * with runtime User parameters (User.SpawnRateScale, User.SimulationSpeed, User.WindVector).
 * Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimVfxBuilderLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Deterministically builds a native Niagara system at PackagePath for SystemKind in
	 * {"Mist", "RainWithRipples", "Snow", "AutumnLeaves2x2SubUV",
	 *  "BlossomPetals2x2SubUV", "SunlitMotes", "Fireflies", "WindGustStreaks"},
	 * binding PrimaryMaterial (and SecondaryMaterial for RainWithRipples splash ripples)
	 * and capping emission to MaxParticles.
	 * Callable from UE5.8 Python as unreal.MurimVfxBuilderLibrary.build_weather_niagara_system(...).
	 */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|VFX")
	static UNiagaraSystem* BuildWeatherNiagaraSystem(
		const FString& PackagePath,
		const FString& SystemKind,
		UMaterialInterface* PrimaryMaterial,
		UMaterialInterface* SecondaryMaterial,
		int32 MaxParticles);
};
