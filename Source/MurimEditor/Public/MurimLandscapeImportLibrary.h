#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimLandscapeImportLibrary.generated.h"

class ALandscape;
class UWorld;

/**
 * Editor-only Python-to-C++ bridge importing deterministic 16-bit _H16 heightmaps
 * and named biome/district weight layers onto native WorldPartition ALandscape actors.
 * Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimLandscapeImportLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Imports Home Valley's 2521x2521 16-bit grayscale heightmap PNG and 5 named weight-mask PNGs
	 * onto a native ALandscape (100 cm XY/Z, 20x20 components = 2x2 sections x 63 quads, 5x5 proxies).
	 */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|Landscape")
	static ALandscape* ImportHomeValleyLandscape(
		UWorld* World,
		const FString& HeightmapPng,
		const TMap<FString, FString>& LayerMaskMap,
		const FString& MaterialPath,
		const FString& CollisionProfileName = TEXT("MurimTerrain"));

	/**
	 * Imports Shuangjin's 1009x1009 16-bit grayscale heightmap PNG and 6 named district ground weight-mask PNGs
	 * (WharfTimber, CanalFlagstone, HillStone, TerraceEarth, ShrineMoss, CoastalSand) onto a native ALandscape
	 * (100 cm XY/Z, 8x8 components = 2x2 sections x 63 quads, 2x2 WorldPartition proxies of 4x4 components).
	 */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|Landscape")
	static ALandscape* ImportShuangjinLandscape(
		UWorld* World,
		const FString& HeightmapPng,
		const TMap<FString, FString>& LayerMaskMap,
		const FString& MaterialPath,
		const FString& CollisionProfileName = TEXT("MurimTerrain"));
};
