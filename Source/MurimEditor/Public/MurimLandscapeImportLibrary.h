#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimLandscapeImportLibrary.generated.h"

class ALandscape;
class UWorld;

/**
 * Editor-only Python-to-C++ bridge importing the 2521x2521 16-bit _H16 heightmap
 * and 5 named biome weight layers onto a native WorldPartition ALandscape.
 * Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimLandscapeImportLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Imports a 2521x2521 16-bit grayscale heightmap PNG and 5 named weight-mask PNGs
	 * (Meadow, Bench, Rock, Woodland, Streambed) onto a native ALandscape (100 cm XY/Z,
	 * 20x20 components = 2x2 sections x 63 quads, 4x4 components per WorldPartition proxy).
	 * Callable from UE5.8 Python as unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...).
	 */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|Landscape")
	static ALandscape* ImportHomeValleyLandscape(
		UWorld* World,
		const FString& HeightmapPng,
		const TMap<FString, FString>& LayerMaskMap,
		const FString& MaterialPath,
		const FString& CollisionProfileName = TEXT("MurimTerrain"));
};
