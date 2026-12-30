#pragma once

#include "CoreMinimal.h"
#include "Core/MurimGameTypes.h"
#include "MurimCoreTypes.h"
#include "MurimCrossingsValidator.h"
#include "MurimCultivationTypes.h"
#include "MurimHeroTypes.h"
#include "MurimMotionModel.h"
#include "UObject/Object.h"
#include "MurimConfigFileLoader.generated.h"

class FJsonObject;
class UWorld;

/** Which Shuangjin the city files describe. The v0.2.20 inspection city stays loadable for comparison. */
enum class EMurimCityData : uint8
{
	Crossings,     // Content/Data/Crossings, the two-crossing city on L_ShuangjinCrossings
	InspectionCity // Content/Data, the v0.2.20 city on L_Shuangjin and the shared Home Valley defaults
};

/**
 * Bounded UTF-8 JSON loader for Content/Data JSON files (<= 64 KiB, schemaVersion == 1, finite values).
 * Logs a single structured warning without local paths on error and falls back to compiled defaults.
 */
UCLASS()
class MURIMGAME_API UMurimConfigFileLoader : public UObject
{
	GENERATED_BODY()

public:
	/** Maps city file names into the active city's folder. Shared files (clock, weather, theme) stay in Content/Data. */
	static FString ResolveDataFilePath(const FString& RelativeFilename);

	static EMurimCityData GetActiveCityData();
	static void SetActiveCityData(EMurimCityData CityData);
	/** Follows the map being entered. A world that is not one of the shipped maps keeps the current choice. */
	static void SelectCityDataForWorld(const UWorld* World);

	/** Lowercase SHA-256 of one bounded config page, or empty for invalid size. */
	static FString PageSha256(TConstArrayView<uint8> Bytes);

	/** If supplied, ExpectedSha256 must match the raw file bytes, in lowercase hex. */
	static bool LoadBoundedJsonFromDisk(const FString& FullPath, const FString& SafeDisplayName,
	                                    TSharedPtr<FJsonObject>& OutObject, FString& OutWarning,
	                                    const FString* ExpectedSha256 = nullptr);

	static bool LoadShuangjinBoundsConfig(FMurimShuangjinBoundsConfig& OutConfig,
	                                      const FString& OverrideFullPath = FString());

	static bool LoadGhostCameraConfig(FMurimGhostCameraConfig& OutConfig, const FString& OverrideFullPath = FString());

	/** The playable hero on foot and the shoulder camera (v0.3.0). Shared by every city. */
	static bool LoadHeroMovementConfig(FMurimHeroMovementConfig& OutConfig, const FString& OverrideFullPath = FString());
	static bool LoadHeroCameraConfig(FMurimHeroCameraConfig& OutConfig, const FString& OverrideFullPath = FString());

	static bool LoadCultivationConfig(FMurimCultivationConfig& OutConfig, const FString& OverrideFullPath = FString());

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

	/** Footprints of the two-crossing city, for its validator and tests. */
	static bool LoadCrossingsLots(TArray<FMurimCrossingsLot>& OutLots, const FString& OverrideFullPath = FString());

	static bool LoadClockConfig(FMurimClockConfig& OutConfig, const FString& OverrideFullPath = FString());

	static bool LoadWeatherConfig(FMurimWeatherConfig& OutConfig, const FString& OverrideFullPath = FString());
};
