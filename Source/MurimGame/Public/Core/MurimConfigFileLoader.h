#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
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

	static bool LoadBoundedJsonFromDisk(
		const FString& FullPath,
		const FString& SafeDisplayName,
		TSharedPtr<FJsonObject>& OutObject,
		FString& OutWarning);

	static bool LoadValleyBoundsConfig(
		FMurimValleyBoundsConfig& OutConfig,
		const FString& OverrideFullPath = FString());

	static bool LoadCameraConfig(
		FMurimCameraConfig& OutConfig,
		const FString& OverrideFullPath = FString());

	static bool LoadClockConfig(
		FMurimClockConfig& OutConfig,
		const FString& OverrideFullPath = FString());

	static bool LoadWeatherConfig(
		FMurimWeatherConfig& OutConfig,
		const FString& OverrideFullPath = FString());
};
