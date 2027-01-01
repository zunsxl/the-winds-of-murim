#pragma once

#include "Async/Future.h"
#include "Core/MurimAtmosphereProfile.h"
#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "MurimClockModel.h"
#include "MurimDistrictModel.h"
#include "MurimMotionModel.h"
#include "MurimShelterGrid.h"
#include "MurimWeatherSeasonModel.h"
#include "Subsystems/WorldSubsystem.h"
#include "UObject/ObjectKey.h"
#include "MurimTimeWeatherSubsystem.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class AMurimBerthActor;
class AMurimCityFallbackDataActor;
class AMurimGameMode;
class AMurimGhostCamera;
class UMurimDoorRegistrySubsystem;
class AMurimInteriorShelterVolume;
class APostProcessVolume;
class ASkyLight;
class UInstancedStaticMeshComponent;
class ULevel;
class ULightComponent;
class ULocalFogVolumeComponent;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class UNiagaraComponent;
class USkyAtmosphereComponent;

DECLARE_MULTICAST_DELEGATE(FOnMurimTimeWeatherChanged);

/**
 * Tickable WorldSubsystem bridging MurimCore Clock, Weather, and District models to
 * MPC_MurimWorldState (26 scalar + 5 vector), Sun/Moon DirectionalLights, HeightFog,
 * LocalFog shelter damping, MurimUrbanLight (<= 32 shadow casters), Low-tier interior fills (<= 24),
 * CPU+GPU User.ShelterRoofBoxes (90 Float4), and active AMurimDoorActor stepping.
 */
UCLASS()
class MURIMGAME_API UMurimTimeWeatherSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override
	{
		return true;
	}

	void EnterTitleScreen();
	void StartNewSession(uint64 WorldSeedOverride = 0);

	void TogglePause();
	void SetPaused(bool bInPaused);
	void ExecutePassTime(EMurimPassTimePreset Preset, int32 CustomHours = 1);
	uint64 PreviewPassTimeDeltaTicks(EMurimPassTimePreset Preset, int32 CustomHours = 1) const;

	void PauseForSystemMenu();
	void RestoreFromSystemMenu();
	void HandleApplicationFocusLost();

	/** Resolves MPC instance, shelter array, doors, and tagged scene lighting/VFX actors (never called in Tick). */
	void ResolveWorldBindings();

	/** Launches background Cover JSON load + FMurimShelterGrid build off the Title boot critical path. */
	void BeginAsyncShelterGridPreload();

	/** Registers/unregisters shelter volumes so Tick evaluates fog suppression without a world actor scan. */
	void RegisterShelterVolume(AMurimInteriorShelterVolume* Volume);
	void UnregisterShelterVolume(AMurimInteriorShelterVolume* Volume);

	/** Registers/unregisters moored berths so Tick updates all berths in one cached batch. */
	void RegisterBerthActor(AMurimBerthActor* Berth);
	void UnregisterBerthActor(AMurimBerthActor* Berth);

	/** Uploads User.SourceLocations + User.SourceExtents to a GPU multi-source SJ_* component (called once on begin
	 * play/init, never in Tick). */
	void UploadBatchedLocalVfxSites(UNiagaraComponent* Comp, const TArray<FVector>& LocationsCm,
	                                const TArray<FVector>& ExtentsCm);

	int32 GetBatchedLocalVfxComponentCount() const
	{
		return CachedLocalVfxComps.Num();
	}
	int32 GetTotalBatchedLocalVfxSiteCount() const;

	bool IsShuangjinCityWorld() const;
	const FMurimMotionModel& GetMotionModel() const
	{
		return MotionModel;
	}
	const FMurimMotionSnapshot& GetMotionSnapshot() const
	{
		return MotionModel.GetSnapshot();
	}
	const FMurimShelterGrid& GetShelterGrid() const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return ShelterGrid;
	}

#if !UE_BUILD_SHIPPING
	void SetForcedSeed(uint64 InForcedSeed);
	void ClearForcedSeed();
	void AdvanceTimeTicks(uint64 TicksToAdvance);
	void ForceClockState(int32 Year, EMurimSeason Season, int32 DayOfSeason, int32 TickInDay);
	void ForceWeather(EMurimWeatherState TargetState, bool bImmediate);
	// Capture controls affect only the material parameter and practical lights, never the simulated day.
	void SetLampTestWeights(TOptional<float> Emission, TOptional<float> Spill);
	bool ReadLampTestWeights(float& Emission, float& Spill) const;
	const ULightComponent* FindUrbanLightAt(const FVector& PositionCm) const;
	void SetForceShuangjinCityModeForTest(TOptional<bool> bForceCityMode);
	bool RebuildShelterGridFromShelters(const TArray<FMurimBuildingShelterSpec>& InShelters);
	UNiagaraComponent* GetBoundVfxComponent(FName SceneTag) const;
	AActor* GetBoundCanopyShaftsActor() const
	{
		return CachedCanopyShaftsActor.Get();
	}
	uint64 GetLocalFogDirtyUpdateCount() const
	{
		return LocalFogDirtyUpdateCount;
	}
	uint64 GetLampShadowRefreshCount() const
	{
		return LampShadowRefreshCount;
	}
	int32 GetShadowCastingUrbanLightCount() const
	{
		return ActiveShadowCastingUrbanLights;
	}
	int32 GetBoundLowTierFillCount() const
	{
		return CachedLowTierFillLights.Num();
	}
	const TArray<FVector4f>& GetShelterRoofBoxesFloat4() const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return ShelterRoofBoxArray;
	}
	const TArray<int32>& GetShelterCellOffsets() const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return ShelterGrid.GetCells();
	}
	const TArray<int32>& GetShelterBoxIndices() const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return ShelterGrid.GetIndices();
	}
	/** Test seam: clears shelter readiness so automation can exercise BeginAsyncShelterGridPreloadForTest() and teardown. */
	void ResetShelterDataForDeferredTest();
	/** Test seam: dispatches the real GThreadPool shelter preload worker even when GIsAutomationTesting is true. */
	void BeginAsyncShelterGridPreloadForTest();
	bool HasPendingShelterBuildForTest() const
	{
		return PendingShelterBuild.IsValid();
	}
	int32 GetRegisteredBerthCount() const
	{
		return CachedBerths.Num();
	}
	int32 GetBoundLocalVfxCount() const
	{
		return CachedLocalVfxComps.Num();
	}
	uint64 GetLocalVfxArrayUploadCount() const
	{
		return LocalVfxArrayUploadCount;
	}
	UNiagaraComponent* GetBoundLocalVfxComponent(int32 Index) const
	{
		return CachedLocalVfxComps.IsValidIndex(Index) ? CachedLocalVfxComps[Index].Comp.Get() : nullptr;
	}
#endif

	const FMurimClockModel& GetClockModel() const
	{
		return ClockModel;
	}
	uint64 GetWorldSeed() const
	{
		return ActiveWorldSeed;
	}
	const FMurimWeatherSeasonModel& GetWeatherModel() const
	{
		return WeatherModel;
	}
	const FMurimDistrictModel& GetDistrictModel() const
	{
		return DistrictModel;
	}
	const FMurimWorldEnvironmentSnapshot& GetEnvironmentSnapshot() const
	{
		return WeatherModel.GetSnapshot();
	}
	const FMurimMpcParameterSnapshot& GetMpcParameterSnapshot() const
	{
		return CachedMpcSnapshot;
	}

	int32 GetYear() const
	{
		return ClockModel.GetYear();
	}
	EMurimSeason GetSeason() const
	{
		return ClockModel.GetSeason();
	}
	int32 GetDayOfSeason() const
	{
		return ClockModel.GetDayOfSeason();
	}
	int32 GetTickInDay() const
	{
		return ClockModel.GetTickInDay();
	}
	EMurimDayPhase GetDayPhase() const
	{
		return ClockModel.GetDayPhase();
	}
	EMurimWeatherState GetDisplayWeather() const
	{
		return WeatherModel.GetDisplayWeather();
	}
	EMurimDistrictId GetCurrentDistrict() const
	{
		return ActiveDistrict;
	}
	FString GetCurrentDistrictDisplayName() const
	{
		return DistrictModel.GetDistrictDisplayName(ActiveDistrict);
	}
	bool IsPaused() const
	{
		return ClockModel.IsPaused();
	}
	bool IsTitleScreenMode() const
	{
		return bTitleScreenMode;
	}
	/** A shed is a roof on posts. It keeps the rain off, and neither the light nor the view treats it as a room. */
	bool IsOpenAirBuilding(const FString& BuildingId) const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return OpenAirBuildingIds.Contains(BuildingId);
	}
	bool IsCameraSheltered() const
	{
		return LastCameraShelterAlpha > 0.25f;
	}
	bool IsLowTierIndirectBounceActive() const;
	const FMurimAtmosphereProfile& GetAtmosphereProfile() const
	{
		return AtmosphereProfile;
	}
	/** §2.4: Shuangjin requires a validated complete 4609-entry grid before activation. */
	bool CanActivateCityShelterGrid() const
	{
		if (!bShelterDataReady)
		{
			const_cast<UMurimTimeWeatherSubsystem*>(this)->EnsureShelterDataReady();
		}
		return ShelterGrid.IsValidCompleteGrid() && !ShelterRoofBoxArray.IsEmpty();
	}

#if !UE_BUILD_SHIPPING
	bool ReloadShelterDataFromPathForTest(const FString& OverrideFullPath);
#endif

	FOnMurimTimeWeatherChanged& OnTimeWeatherChanged()
	{
		return TimeWeatherChangedDelegate;
	}

private:
	enum class EVfxSlot : uint8
	{
		ValleyMist = 0,
		Rain,
		Snow,
		AutumnLeaves,
		BlossomPetals,
		SunlitMotes,
		Fireflies,
		WindGust,
		Count
	};
	static constexpr int32 VfxSlotCount = static_cast<int32>(EVfxSlot::Count);

	struct FCachedLightEntry
	{
		TWeakObjectPtr<ULightComponent> LightComp;
		float BaseIntensity = 0.0f;
		float MaxDrawDistanceCm = 0.0f;
		float AttenuationRadiusCm = 0.0f;
		bool bAllowShadow = false;
		bool bShadowAwake = false;
		bool bWithinDrawRange = true;
		bool bRefreshYawToggle = false;
	};

	struct FRoomLampEntry
	{
		FVector LocationCm = FVector::ZeroVector;
		double AttenuationRadiusCm = 1.0;
		FLinearColor ColoredLumens = FLinearColor::Black;
	};

	struct FCachedShelterVolumeEntry
	{
		TWeakObjectPtr<AMurimInteriorShelterVolume> Volume;
		FBox WorldBounds = FBox(ForceInit);
		double RoomAreaSqM = 0.0;
		TArray<FRoomLampEntry> RoomLamps;
	};

	struct FVfxPushCache
	{
		bool bValid = false;
		float SpawnRateScale = 0.0f;
		float SimSpeed = 0.0f;
		FVector WindVec = FVector::ZeroVector;
	};

	struct FFlameVfxEntry
	{
		TWeakObjectPtr<UNiagaraComponent> Comp;
		bool bIsBeacon = false;
		bool bDistanceCulled = false;
		FVfxPushCache Cache;
		float LastUrbanWeight = -1.0f;
	};

	enum class ESJLocalVfxKind : uint8
	{
		Floaters = 0,
		Chimney,
		Cooking,
		Incense,
		Dust,
		Drip,
		Drain,
		Splash
	};

	/** What the city's local effects depend on. They are only updated when it has visibly changed. */
	struct FLocalVfxInputs
	{
		EMurimSeason Season = EMurimSeason::Spring;
		float SimSpeed = -1.0f;
		float Rain = -1.0f;
		float Runoff = -1.0f;
		float Urban = -1.0f;
		float Wind = -1.0f;
		float SunlitMote = -1.0f;
		FVector WindVec = FVector::ZeroVector;

		bool LooksLike(const FLocalVfxInputs& Other) const;
	};

	struct FLocalVfxEntry
	{
		TWeakObjectPtr<UNiagaraComponent> Comp;
		ESJLocalVfxKind Kind = ESJLocalVfxKind::Floaters;
		bool bDistanceCulled = false;
		FVfxPushCache Cache;
		bool bBankRunoffChecked = false;
	};

	struct FAsyncShelterBuildResult
	{
		TArray<FMurimBuildingShelterSpec> BuildingShelters;
		FVector4f ShelterBoundsMinMaxCm = FVector4f(-26400.0f, -28800.0f, 24800.0f, 28800.0f);
		FMurimShelterGrid ShelterGrid;
		TArray<FVector4f> ShelterRoofBoxArray;
		TSet<FString> OpenAirBuildingIds;
		bool bLoadedFromDisk = false;
	};

	struct FStreamedLevelCounts
	{
		int32 UrbanLights = 0;
		int32 WindowLights = 0;
		int32 LowFills = 0;
		int32 FairProps = 0;
		int32 Flames = 0;
		int32 LocalVfx = 0;
		int32 LocalFogs = 0;
		int32 Shelters = 0;
		int32 FoliageCrowns = 0;
		UNiagaraComponent* WeatherComps[VfxSlotCount] = {};
	};

	bool ShouldLoadCrossingsOpenAirIds() const;
	void LoadAndBuildShelterDataSync();
	void EnsureShelterDataReady();
	void DispatchAsyncShelterGridPreload();
	void TryPopulateSheltersFromFallbackActor();
	void BuildShelterRoofBoxesArray();
	void ConfigureTitleScreenModels();
	void HandleUserSettingsChanged();
	void HandleLevelAddedToWorld(ULevel* Level, UWorld* World);
	void CaptureInitialSkyLightIfNeeded();
	void RefreshSnapshotsAndOutputs(bool bForceImmediate = true);
	void RefreshTickOutputs(bool bForceImmediate);
	void ResetCachedSceneBindings(bool bResetDirtyCounter);
	void RefreshShuangjinCityWorldFlag();
	void BindSingleWorldActor(AActor* Actor);
	void BindWorldActor(AActor* Actor);
	void CollectFoliageCrownComponents(AActor* Actor);
	void SyncStreamedVisualActors(const FStreamedLevelCounts& Before, bool& bOutNeedRefresh);
	void ApplyStreamedLevelState(const FStreamedLevelCounts& Before);
	void ResolvePendingBankRunoffBindings();
	bool TryBindTaggedEnvironmentActor(AActor* Actor);
	bool TryBindSceneEnvironmentActor(AActor* Actor);
	bool TryBindLocalVfxActor(AActor* Actor);
	static bool TryResolveLocalVfxKind(const FString& NameStr, ESJLocalVfxKind& OutKind);
	static bool TryResolveLocalVfxKindFromName(FName Name, ESJLocalVfxKind& OutKind);
	void BindTaggedLightActor(AActor* Actor);
	void PushShelterRoofBoxesToVfx(UNiagaraComponent* Comp);
	/** Back to the first district under the open sky. The caller refreshes the outputs. */
	void ResetPlaceAndView();
	void BuildMpcSnapshot();
	void PushSnapshotToMpc();
	void PushMotionSnapshotToMpc();
	void StepMotionModelLive(float DeltaTime);
	void StepRegisteredBerths(bool bForceAll = false);
	void UpdateLightingAndVfx(bool bForceImmediate = false);
	void UpdateWindowLighting(float SunLux);
	void ResetUrbanShadowWakeFlags(bool bUrbanLit, bool bForceImmediate, bool bDuskStagger);
	void ResetUrbanLightDrawRange();
	void ApplyAllUrbanLights(float Weight, bool bUrbanLit, bool bForceImmediate, bool bDuskStagger);
	void UpdateUrbanAndLowTierLighting(float UrbanLightWeight, bool bForceImmediate = false);
	static bool IsUrbanLightOutsideDrawRange(const FCachedLightEntry& Entry, const ULightComponent& Comp,
	                                         const FVector& CamPosCm, double DrawDistScale);
	void UpdateUrbanLightDrawDistanceCulling(bool bForce = false);
	void StepDuskShadowWake();
	void UpdateCameraShelterAndDistrict();
	void UpdateFrustumTrackedVfxLocations();
	void SyncFlameVfxDistanceCulling(float UrbanWeight, float SimSpeed, const FVector& WindVec, double ViewDistScale);
	void SyncLocalVfxDistanceCulling(float SeasonFloat, float SimSpeed, const FVector& WindVec, double ViewDistScale);
	void UpdateVfxDistanceCulling(bool bForce = false);
	/** Applies the map's own air and light profile. Returns false when the map uses the shared drivers. */
	void ApplyAtmosphereLocalFog(float PocketRadial, float PocketHeight, const FLinearColor& Albedo,
	                             bool bForceImmediate);
	bool DriveAtmosphereProfile(bool bForceImmediate = false);
	/** Eases the indoor exposure offset toward the camera's place. Does nothing once it has arrived. */
	void StepIndoorExposure(float DeltaTime);
	void RebuildRoomLampIndex();
	FLinearColor ComputeRoomLampLux(const FCachedShelterVolumeEntry& Room, const FVector& EyeCm);
	void ApplyIndoorLight();
	void UseCityTranslucencyGrid(bool bLumen);
	void UseCitySkyOcclusion(bool bWanted);
	void UseCityShadows(bool bCity);
	void LetSkyThroughLeaves(bool bWanted);
	bool InvalidateOneLampShadow(FCachedLightEntry& Entry);
	void RefreshLampShadowBatch(int32 MaxLamps);
	void StepLampShadowRefresh(float DeltaTime);
	static void TightenLocalVfxBounds(UNiagaraComponent& Comp, ESJLocalVfxKind Kind);
	/** Washing, drying racks and open food are taken in while it rains or snows. */
	void UpdateFairWeatherProps();
	void DriveLocalFogVolumes(float ShelterFogScale, bool bForceImmediate = false);
	void UpdateVfxLocation(UNiagaraComponent* Comp, const FVector& TargetLoc) const;
	void UpdateNiagaraSystem(EVfxSlot Slot, float SpawnRateScale, float SimSpeed, const FVector& WindVec);
	void ApplyCachedVfxParams(UNiagaraComponent* Comp, FVfxPushCache& Cache, float SpawnRateScale, float SimSpeed,
	                          const FVector& WindVec) const;
	void UpdateFlameVfxSystems(float SimSpeed, const FVector& WindVec);
	void UpdateLocalVfxSystems(float SimSpeed, const FVector& WindVec);
	float ComputeLocalVfxSpawnRate(ESJLocalVfxKind Kind) const;
	void DeactivateInactiveWeatherVfx() const;
	AMurimGameMode* ResolveGameModeCached();
	UMurimDoorRegistrySubsystem* ResolveDoorRegistryCached();
	AMurimGhostCamera* ResolveGhostCameraCached();
	/** The view in use. Falls back to the free camera in a world without the game mode. */
	bool ResolveViewPose(FMurimViewPose& OutPose);
	/** Doors make way for whoever is there: the hero's body or the free camera. */
	void StepDoors(UMurimDoorRegistrySubsystem& Doors, float DeltaTime);
	void HandleApplicationDeactivated();
	void SyncWorldPauseState() const;

	FMurimClockConfig ClockConfig;
	FMurimWeatherConfig WeatherConfig;
	FMurimDistrictsConfig DistrictsConfig;
	FMurimShuangjinBoundsConfig BoundsConfig;
	FMurimMotionConfig MotionConfig;
	FMurimClockModel ClockModel;
	FMurimWeatherSeasonModel WeatherModel;
	FMurimDistrictModel DistrictModel;
	FMurimMotionModel MotionModel;
	FMurimShelterGrid ShelterGrid;

	TArray<FMurimBuildingShelterSpec> BuildingShelters;
	FVector4f ShelterBoundsMinMaxCm = FVector4f(-26400.0f, -28800.0f, 24800.0f, 28800.0f);
	TArray<FVector4f> ShelterRoofBoxArray;
	TFuture<FAsyncShelterBuildResult> PendingShelterBuild;
	bool bShelterDataReady = false;
	bool bLoadedBuildingsFromDisk = false;
	bool bCachedIsShuangjinCityWorld = false;
	FMurimAtmosphereProfile AtmosphereProfile;
	bool bCameraInsideBuilding = false;
	float IndoorExposure01 = 0.0f;
	float ProfileExposureBias = 0.0f;
	float ProfileIndoorBias = 0.0f;
	float ProfileSkyIntensity = 1.0f;
	float ProfileLowIndoorSky = 1.0f;
	float ProfileLowIndoorBias = 0.0f;
	FLinearColor ProfileLowIndoorTint = FLinearColor::White;
	FLinearColor ProfileLowLampBounce = FLinearColor::Black;
	TSet<FString> OpenAirBuildingIds; // Sheds: a roof on posts, dry but lit like the street.
	FLinearColor RoomLampLuxTarget = FLinearColor::Black; // Lamp light spread over the room at full lamp weight.
	FLinearColor RoomLampLux = FLinearColor::Black;
	FLinearColor ProfileSkyColor = FLinearColor::White;
	float ProfileEvMin = 0.0f;
	float ProfileIndoorEvMin = 0.0f;
	TArray<TWeakObjectPtr<AActor>> CachedFairWeatherProps;
	TSet<FObjectKey> BoundFairWeatherKeys;
	bool bFairWeatherPropsOut = true;
	bool bCityTranslucencyGrid = false;
	bool bCitySkyOcclusion = false;
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> CachedFoliageCrownComps;
	TSet<FObjectKey> CachedFoliageCrownKeys;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> OpenCrowns;
	int32 CityShadowTier = 0; // 0 leaves the preset alone, 1 Low, 2 Epic.
	bool bCityShadowOverride = false;
	FVector LampShadowEyeCm = FVector(UE_BIG_NUMBER);
	float LampShadowAge = 0.0f;
	int32 LampShadowRefreshes = 0;
	int32 LampShadowCursor = 0;
	int32 LampShadowWaveProgress = 0;
	uint64 LampShadowRefreshCount = 0;
	int32 DuskShadowWakeCursor = 0;
	bool bHasVfxCullCamPos = false;
	FVector LastVfxCullCamPosCm = FVector::ZeroVector;
	double LastVfxViewDistScale = -1.0;
	bool bHasLightCullCamPos = false;
	FVector LastLightCullCamPosCm = FVector::ZeroVector;
	double LastLightCullDistScale = -1.0;
	bool bRoomLampIndexDirty = true;
	bool bHasLastBerthCamLoc = false;
	FVector LastBerthCamLocCm = FVector::ZeroVector;
#if !UE_BUILD_SHIPPING
	TOptional<bool> ForcedShuangjinCityMode;
	TOptional<float> LampTestEmission;
	TOptional<float> LampTestSpill;
#endif

	uint64 ActiveWorldSeed = 20260101ULL;
	bool bHasForcedSeed = false;
	uint64 ForcedSeedValue = 20260101ULL;

	bool bTitleScreenMode = true;
	bool bMenuOpen = false;
	bool bPausedBeforeMenu = false;
	EMurimDistrictId ActiveDistrict = EMurimDistrictId::D1_TwinFordWharves;
	float LastCameraShelterAlpha = 0.0f;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> CachedMpcAsset = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollectionInstance> CachedMpcInstance = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> CachedSJMotionMpcAsset = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollectionInstance> CachedSJMotionMpcInstance = nullptr;

	TArray<TWeakObjectPtr<AMurimBerthActor>> CachedBerths;
	TSet<FObjectKey> CachedBerthKeys;

	struct FLocalFogCacheState
	{
		bool bValid = false;
		float RadialExtinction = 0.0f;
		float HeightExtinction = 0.0f;
		FLinearColor Albedo = FLinearColor::Black;
	};

	float EvaluateCachedShelterSuppression(const FVector& WorldPointCm);

	TWeakObjectPtr<ADirectionalLight> CachedSunLight;
	TWeakObjectPtr<ADirectionalLight> CachedMoonLight;
	TWeakObjectPtr<ASkyLight> CachedSkyLight;
	TWeakObjectPtr<APostProcessVolume> CachedPostProcessVolume;
	TWeakObjectPtr<AExponentialHeightFog> CachedHeightFog;
	TWeakObjectPtr<USkyAtmosphereComponent> CachedSkyAtmosphere;
	TWeakObjectPtr<AMurimGameMode> CachedGameMode;
	TWeakObjectPtr<UMurimDoorRegistrySubsystem> CachedDoorRegistry;
	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	TWeakObjectPtr<AMurimCityFallbackDataActor> CachedFallbackDataActor;
	TWeakObjectPtr<AActor> CachedCanopyShaftsActor;
	TWeakObjectPtr<UNiagaraComponent> CachedVfxComps[VfxSlotCount];
	FVfxPushCache CachedVfxState[VfxSlotCount];
	bool bVfxShelterPushed[VfxSlotCount] = {};
	TArray<FFlameVfxEntry> CachedFlameVfxComps;
	TArray<FLocalVfxEntry> CachedLocalVfxComps;
	TArray<FCachedShelterVolumeEntry> CachedShelterVolumes;
	TSet<FObjectKey> CachedShelterVolumeKeys;
	TArray<TWeakObjectPtr<ULocalFogVolumeComponent>> CachedLocalFogVolumes;
	TArray<FCachedLightEntry> CachedUrbanLights;
	TArray<int32> ShadowUrbanLightIndices;
	TArray<FCachedLightEntry> CachedWindowLights;
	float LastWindowLightScale = -1.0f;
	TArray<FCachedLightEntry> CachedLowTierFillLights;
	TSet<FObjectKey> BoundLightKeys;
	int32 ActiveShadowCastingUrbanLights = 0;

	FLocalFogCacheState CachedLocalFogState;
	uint64 LocalFogDirtyUpdateCount = 0;
	uint64 LocalVfxArrayUploadCount = 0;

	FMurimMpcParameterSnapshot CachedMpcSnapshot;
	FMurimMpcParameterSnapshot LastPushedMpcSnapshot;
	bool bHasPushedMpcSnapshot = false;
	bool bHasPushedMotionConfigToMpc = false;
	float LastPushedMotionPhaseSec = -1.0f;
	float LastPushedMotionRunoff01 = -1.0f;
	FLinearColor LastPushedMotionGust012 = FLinearColor(-1.0f, -1.0f, -1.0f, 0.0f);
	bool bHasCheckedCameraShelter = false;
	FVector LastCheckedCameraPosCm = FVector::ZeroVector;
	bool bHasVfxTrackPose = false;
	FVector LastVfxTrackCamLoc = FVector::ZeroVector;
	double LastVfxTrackYawDeg = 0.0;
	bool bHasAppliedUrbanLighting = false;
	float LastAppliedUrbanLightWeight = -1.0f;
	bool bLastAppliedLowTierBounce = false;
	bool bHasAppliedFlameVfx = false;
	float LastFlameSimSpeed = -1.0f;
	float LastFlameUrbanWeight = -1.0f;
	FVector LastFlameWindVec = FVector::ZeroVector;
	bool bHasAppliedLocalVfx = false;
	FLocalVfxInputs LastLocalVfxInputs;
	uint32 BerthStepCounter = 0;
	bool bOutputsUpToDate = false;
	bool bWorldBindingsResolved = false;
	bool bDeferInitialOutputPush = false;
	bool bInitialSkyCaptured = false;
	FDelegateHandle FocusDeactivatedHandle;
	FDelegateHandle SettingsChangedHandle;
	FDelegateHandle LevelAddedHandle;
	FOnMurimTimeWeatherChanged TimeWeatherChangedDelegate;
};
