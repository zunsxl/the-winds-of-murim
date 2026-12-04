#pragma once

#include "CoreMinimal.h"
#include "Containers/ArrayView.h"
#include "Sim/MurimSimConfigs.h"
#include "Sim/MurimSimTypes.h"
#include "Sim/MurimWorldSim.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/Function.h"
#include "World/MurimWorldConfigs.h"
#include "MurimWorldSubsystem.generated.h"

class APlayerController;
class UCanvas;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;

DECLARE_MULTICAST_DELEGATE(FOnMurimWorldEvent);

/**
 * Owns the single Murim::FWorldSim instance, drives the simulation and ambient clocks,
 * publishes shared simulation/motion parameters to MPC_World, and broadcasts state changes.
 */
UCLASS()
class MURIMGAME_API UMurimWorldSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void PostInitialize() override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;
    virtual bool IsTickable() const override;

    void TogglePause();
    void SelectSpeed(Murim::EClockSpeed NewSpeed);
    void SetHold(Murim::EHold Hold, bool bOn);

    Murim::FCalendarDate GetDate() const;
    Murim::FWeatherSample GetWeather() const;
    Murim::FSurfaceState GetSurface() const;
    Murim::FSeasonBlend GetSeasonBlend() const;
    int32 GetLeafFallPermille() const;
    bool IsRunning() const;
    bool IsUserPaused() const;
    Murim::EClockSpeed GetSpeed() const;
    Murim::EHold GetHolds() const;
    double GetAmbientSeconds() const;
    int64 GetTick() const;
    int32 GetSeed() const;

    const Murim::FClockConfig& GetClockConfig() const;
    const Murim::FWeatherConfig& GetWeatherConfig() const;
    const FMurimCameraConfig& GetCameraConfig() const;
    const FMurimLookConfig& GetLookConfig() const;
    uint32 GetLookConfigRevision() const
    {
        return LookConfigRevision;
    }

    /** Resolves the launch seed from UTC ticks (and -MurimSeed in non-Shipping builds). */
    static int32 ResolveLaunchSeed(const TCHAR* CommandLineOverride = nullptr);

    FOnMurimWorldEvent OnDateChanged;
    FOnMurimWorldEvent OnWeatherChanged;
    FOnMurimWorldEvent OnClockStateChanged;

#if !UE_BUILD_SHIPPING
    void ReloadLook();
    void SetDebugRigLineProvider(TFunction<FString()> Provider);
    bool DevSetTime(int64 Year, Murim::ESeason Season, int32 Day, int32 TickOfDay);
    bool DevSetWeather(Murim::EWeather Weather);
    void DevSetSurface(int32 WetPpm, int32 SnowPpm);
    bool DevSetClockRate(int32 Multiplier);
    bool DevSetSeasonSpells(Murim::ESeason Season, TConstArrayView<TPair<Murim::EWeather, int32>> Spells,
                            Murim::EWeather PrevWeather);
    void SetDebugHudEnabled(bool bEnabled);
    bool IsDebugHudEnabled() const;
#endif

private:
    void CacheMpcWorld();
    void PushAmbientTimeMpc();
    void PushSimStateMpc();
    void WriteMpcMotionParameters();
    void BroadcastClockChangeIfNeeded(bool bWasRunning, Murim::EClockSpeed PrevSpeed);
    void BroadcastSimChanges(const Murim::FCalendarDate& PrevDate, Murim::EWeather PrevWeather);

#if !UE_BUILD_SHIPPING
    void RegisterDevTools();
    void UnregisterDevTools();
    void HandleCmdSetTime(const TArray<FString>& Args);
    void HandleCmdSetWeather(const TArray<FString>& Args);
    void HandleCmdSetSurface(const TArray<FString>& Args);
    void HandleCmdClockRate(const TArray<FString>& Args);
    void HandleCmdDebugHud(const TArray<FString>& Args);
    void HandleCmdReloadLook(const TArray<FString>& Args);
    void DrawDebugHud(UCanvas* Canvas, APlayerController* PC);
#endif

    Murim::FClockConfig ClockConfig;
    Murim::FWeatherConfig WeatherConfig;
    FMurimCameraConfig CameraConfig;
    FMurimLookConfig LookConfig;

    TUniquePtr<Murim::FWorldSim> Sim;
    double AmbientSeconds = 0.0;
    uint32 LookConfigRevision = 0;
    bool bSimStateDirty = true;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> MpcWorld;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollectionInstance> MpcInstance;

#if !UE_BUILD_SHIPPING
    bool bDebugHudEnabled = false;
    FDelegateHandle DebugDrawHandle;
    TFunction<FString()> DebugRigLineProvider;
#endif
};
