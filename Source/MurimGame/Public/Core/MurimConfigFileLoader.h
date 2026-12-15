#pragma once

#include "CoreMinimal.h"
#include "Core/MurimGameTypes.h"
#include "MurimCoreTypes.h"
#include "MurimMotionModel.h"
#include "UObject/Object.h"
#include "MurimConfigFileLoader.generated.h"

class FJsonObject;

/**
 * Bounded UTF-8 JSON loader for Content/Data/*.json (<= 64 KiB, schemaVersion == 1, finite values).
 * Logs a single structured warning without local paths on error and falls back to compiled defaults.
 */
UCLASS()
class MURIMGAME_API UMurimConfigFileLoader : public UObject
{
	GENERATED_BODY()

public:
	static FString ResolveDataFilePath(const FString& RelativeFilename);

	static bool LoadBoundedJsonFromDisk(const FString& FullPath, const FString& SafeDisplayName,
	                                    TSharedPtr<FJsonObject>& OutObject, FString& OutWarning);

	static bool LoadShuangjinBoundsConfig(FMurimShuangjinBoundsConfig& OutConfig,
	                                      const FString& OverrideFullPath = FString());

	static bool LoadGhostCameraConfig(FMurimGhostCameraConfig& OutConfig, const FString& OverrideFullPath = FString());

	static bool LoadShuangjinDistrictsConfig(FMurimDistrictsConfig& OutConfig,
	                                         const FString& OverrideFullPath = FString());

	static bool LoadShuangjinBuildingsConfig(TArray<FMurimBuildingShelterSpec>& OutBuildings,
	                                         FVector4f& OutShelterBoundsMinMaxCm,
	                                         const FString& OverrideFullPath = FString());

	static bool LoadShuangjinAirLinks(TArray<FMurimAirLinkSpec>& OutAirLinks,
	                                  const FString& OverrideFullPath = FString());

	static bool LoadShuangjinDoorsConfig(TArray<FMurimDoorInstanceSpec>& OutDoors,
	                                     const FString& OverrideFullPath = FString());

	static bool LoadShuangjinMotionConfig(FMurimMotionConfig& OutConfig, const FString& OverrideFullPath = FString());

	static bool LoadShuangjinOpenStorefrontBuildingIds(TSet<FString>& OutBuildingIds,
	                                                   const FString& OverrideFullPath = FString());

	static bool LoadShuangjinConnectivesConfig(TArray<FMurimConnectiveSpec>& OutConnectives,
	                                           const FString& OverrideFullPath = FString());

	static bool LoadShuangjinStallsConfig(TArray<FMurimStallSpec>& OutStalls,
	                                      const FString& OverrideFullPath = FString());

	static bool LoadClockConfig(FMurimClockConfig& OutConfig, const FString& OverrideFullPath = FString());

	static bool LoadWeatherConfig(FMurimWeatherConfig& OutConfig, const FString& OverrideFullPath = FString());
};
