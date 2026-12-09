#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimTimeWeatherSubsystem.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class AMurimCameraRig;
class ASkyLight;
class ULocalFogVolumeComponent;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class UNiagaraComponent;
struct FMurimCameraPose;

DECLARE_MULTICAST_DELEGATE(FOnMurimTimeWeatherChanged);

/**
 * Tickable WorldSubsystem bridging MurimCore Clock & Weather models to
 * MPC_MurimWorldState, Sun/Moon DirectionalLights, HeightFog, and Niagara VFX.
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

	void EnterTitleScreen();
	void StartNewSession(uint64 WorldSeedOverride = 0);

	void TogglePause();
	void SetPaused(bool bInPaused);
	void SetSpeed(EMurimClockSpeed NewSpeed);

	void PauseForSystemMenu();
	void RestoreFromSystemMenu();
	void HandleApplicationFocusLost();

	/** Resolves MPC instance and tagged scene lighting/VFX actors (never called in Tick). */
	void ResolveWorldBindings();

#if !UE_BUILD_SHIPPING
	void SetForcedSeed(uint64 InForcedSeed);
	void ClearForcedSeed();
	void AdvanceTimeTicks(uint64 TicksToAdvance);
	void ForceClockState(int32 Year, EMurimSeason Season, int32 DayOfSeason, int32 TickInDay);
	void ForceWeather(EMurimWeatherState TargetState, bool bImmediate);
#endif

	const FMurimClockModel& GetClockModel() const
	{
		return ClockModel;
	}
	const FMurimWeatherSeasonModel& GetWeatherModel() const
	{
		return WeatherModel;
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
	EMurimClockSpeed GetActiveSpeed() const
	{
		return ClockModel.GetActiveSpeed();
	}
	EMurimClockSpeed GetLastActiveSpeed() const
	{
		return ClockModel.GetLastActiveSpeed();
	}
	EMurimWeatherState GetDisplayWeather() const
	{
		return WeatherModel.GetDisplayWeather();
	}
	bool IsPaused() const
	{
		return ClockModel.IsPaused();
	}
	bool IsTitleScreenMode() const
	{
		return bTitleScreenMode;
	}

	FOnMurimTimeWeatherChanged& OnTimeWeatherChanged()
	{
		return TimeWeatherChangedDelegate;
	}

private:
	void RefreshSnapshotsAndOutputs();
	void BindWorldActor(AActor* Actor);
	void BuildMpcSnapshot();
	void PushSnapshotToMpc();
	void UpdateLightingAndVfx();
	void UpdateVfxLocation(UNiagaraComponent* Comp, const FVector& TargetLoc) const;
	void UpdateNiagaraSystem(UNiagaraComponent* Comp, float SpawnRateScale, float SimSpeed,
	                         const FVector& WindVec) const;
	void DeactivateInactiveWeatherVfx() const;
	AMurimCameraRig* ResolveCameraRigCached();
	void HandleApplicationDeactivated();

	FMurimClockConfig ClockConfig;
	FMurimWeatherConfig WeatherConfig;
	FMurimClockModel ClockModel;
	FMurimWeatherSeasonModel WeatherModel;

	uint64 ActiveWorldSeed = 20260101ULL;
	bool bHasForcedSeed = false;
	uint64 ForcedSeedValue = 20260101ULL;

	bool bTitleScreenMode = true;
	bool bMenuOpen = false;
	bool bPausedBeforeMenu = false;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollection> CachedMpcAsset = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialParameterCollectionInstance> CachedMpcInstance = nullptr;

	TWeakObjectPtr<ADirectionalLight> CachedSunLight;
	TWeakObjectPtr<ADirectionalLight> CachedMoonLight;
	TWeakObjectPtr<ASkyLight> CachedSkyLight;
	TWeakObjectPtr<AExponentialHeightFog> CachedHeightFog;
	TWeakObjectPtr<AMurimCameraRig> CachedCameraRig;
	TWeakObjectPtr<UNiagaraComponent> CachedValleyMistVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedRainVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedSnowVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedAutumnLeavesVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedSpringPetalsVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedWindGustsVfx;
	TWeakObjectPtr<UNiagaraComponent> CachedFirefliesVfx;
	TArray<TWeakObjectPtr<ULocalFogVolumeComponent>> CachedLocalFogVolumes;

	FMurimMpcParameterSnapshot CachedMpcSnapshot;
	FMurimMpcParameterSnapshot LastPushedMpcSnapshot;
	bool bHasPushedMpcSnapshot = false;
	FDelegateHandle FocusDeactivatedHandle;
	FOnMurimTimeWeatherChanged TimeWeatherChangedDelegate;
};
