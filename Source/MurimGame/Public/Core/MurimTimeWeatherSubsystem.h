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
class IConsoleVariable;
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
	UNiagaraComponent* GetBoundVfxComponent(FName SceneTag) const;
	AActor* GetBoundCanopyShaftsActor() const
	{
		return CachedCanopyShaftsActor.Get();
	}
	uint64 GetLocalFogDirtyUpdateCount() const
	{
		return LocalFogDirtyUpdateCount;
	}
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

	void RefreshSnapshotsAndOutputs();
	void ResetCachedSceneBindings(bool bResetDirtyCounter);
	void BindWorldActor(AActor* Actor);
	void BuildMpcSnapshot();
	void PushSnapshotToMpc();
	void DriveBuriedGrassCulling();
	void UpdateLightingAndVfx();
	void DriveLocalFogVolumes(float DayWeight, float DawnWeight, float DuskWeight, float NightWeight);
	void UpdateVfxLocation(UNiagaraComponent* Comp, const FVector& TargetLoc) const;
	void UpdateNiagaraSystem(EVfxSlot Slot, float SpawnRateScale, float SimSpeed, const FVector& WindVec);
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

	struct FLocalFogCacheState
	{
		bool bValid = false;
		float RadialExtinction = 0.0f;
		float HeightExtinction = 0.0f;
		FLinearColor Albedo = FLinearColor::Black;
	};

	struct FVfxPushCache
	{
		bool bValid = false;
		float SpawnRateScale = 0.0f;
		float SimSpeed = 0.0f;
		FVector WindVec = FVector::ZeroVector;
	};

	TWeakObjectPtr<ADirectionalLight> CachedSunLight;
	TWeakObjectPtr<ADirectionalLight> CachedMoonLight;
	TWeakObjectPtr<ASkyLight> CachedSkyLight;
	TWeakObjectPtr<AExponentialHeightFog> CachedHeightFog;
	TWeakObjectPtr<AMurimCameraRig> CachedCameraRig;
	TWeakObjectPtr<AActor> CachedCanopyShaftsActor;
	TWeakObjectPtr<UNiagaraComponent> CachedVfxComps[VfxSlotCount];
	FVfxPushCache CachedVfxState[VfxSlotCount];
	TArray<TWeakObjectPtr<ULocalFogVolumeComponent>> CachedLocalFogVolumes;
	FLocalFogCacheState CachedLocalFogState;
	IConsoleVariable* CachedGrassCullScaleCVar = nullptr;
	float LastPushedGrassCullScale = -1.0f;
	uint64 LocalFogDirtyUpdateCount = 0;

	FMurimMpcParameterSnapshot CachedMpcSnapshot;
	FMurimMpcParameterSnapshot LastPushedMpcSnapshot;
	bool bHasPushedMpcSnapshot = false;
	FDelegateHandle FocusDeactivatedHandle;
	FOnMurimTimeWeatherChanged TimeWeatherChangedDelegate;
};
