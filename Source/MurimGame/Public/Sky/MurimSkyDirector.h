#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Sim/MurimSimTypes.h"
#include "World/MurimWorldConfigs.h"
#include "MurimSkyDirector.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class APawn;
class APlayerController;
class APostProcessVolume;
class ASkyAtmosphere;
class ASkyLight;
class AVolumetricCloud;
class UMaterialParameterCollection;
class UMaterialParameterCollectionInstance;
class UNiagaraComponent;
class UNiagaraSystem;
class USceneComponent;
class UMurimWorldSubsystem;

/** Evaluated sky, lighting, fog, cloud, and post-process values for a single simulation sample. */
struct MURIMGAME_API FMurimSkyState
{
    FVector SunDir = FVector(0.0, 1.0, 0.0);
    FVector MoonDir = FVector(0.0, 1.0, 0.0);
    float SunHorizonFade = 0.0f;
    float MoonHorizonFade = 0.0f;
    float SunLux = 0.0f;
    float SunTempK = 5600.0f;
    float MoonLux = 0.0f;
    float MoonTempK = 8000.0f;
    float FogDensity = 0.008f;
    float MistAmount = 0.0f;
    float Saturation = 1.0f;
    float ExposureBias = 0.0f;
    float CloudCover = 0.15f;
    float CloudFair = 1.0f;
    float CloudDeck = 0.0f;
    float CloudPrecip = 0.0f;
    float NightAmount = 0.0f;
};

/**
 * Translates UMurimWorldSubsystem simulation state into directional lights, atmosphere,
 * fog/mist, post-process exposure/saturation, sky dome placement, Niagara pause state,
 * and sky-owned MPC_World parameters (§3.6).
 */
UCLASS()
class MURIMGAME_API AMurimSkyDirector : public AActor
{
    GENERATED_BODY()

public:
    AMurimSkyDirector();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaTime) override;

    /** Computes the unit vector from the valley toward a celestial body at azimuth-arc angle and peak elevation. */
    static FVector ComputeCelestialDirection(double AngleDeg, double PeakElevationDeg);

    /** Evaluates all sky, lighting, cloud, mist, and post-process values from simulation state and look config. */
    static FMurimSkyState EvaluateSkyState(const Murim::FCalendarDate& Date, const Murim::FSeasonBlend& SeasonBlend,
                                           const Murim::FWeatherSample& Weather, const FMurimLookConfig& LookConfig);

    /** Applies the current subsystem state to scene actors and MPC_World immediately. */
    void ApplyCurrentSkyState();

    const FMurimSkyState& GetLastSkyState() const
    {
        return LastSkyState;
    }
    UNiagaraComponent* GetRainComponent() const
    {
        return RainComponent;
    }
    UNiagaraComponent* GetSnowComponent() const
    {
        return SnowComponent;
    }
    UNiagaraComponent* GetLeavesComponent() const
    {
        return LeavesComponent;
    }

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<ADirectionalLight> SunLight;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<ADirectionalLight> MoonLight;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<ASkyAtmosphere> SkyAtmosphere;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<ASkyLight> SkyLight;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<AVolumetricCloud> VolumetricCloud;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<AExponentialHeightFog> HeightFog;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<APostProcessVolume> PostProcessVolume;

    UPROPERTY(EditAnywhere, Category = "Sky|Actors")
    TObjectPtr<AActor> SkyDomeActor;

    UPROPERTY(EditAnywhere, Category = "Sky|FX")
    TObjectPtr<UNiagaraSystem> RainSystem;

    UPROPERTY(EditAnywhere, Category = "Sky|FX")
    TObjectPtr<UNiagaraSystem> SnowSystem;

    UPROPERTY(EditAnywhere, Category = "Sky|FX")
    TObjectPtr<UNiagaraSystem> LeavesSystem;

protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sky|FX")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sky|FX")
    TObjectPtr<UNiagaraComponent> RainComponent;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sky|FX")
    TObjectPtr<UNiagaraComponent> SnowComponent;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Sky|FX")
    TObjectPtr<UNiagaraComponent> LeavesComponent;

private:
    void DiscoverSkyActors();
    void ConfigureSkyActors();
    void CacheSubsystemAndMpc();
    void HandleClockStateChanged();
    void TryAttachNiagaraToPawn();
    void DetachNiagaraFromPawn();
    bool TryGetActiveCameraLocation(FVector& OutLocation);
    void ApplyDirectionalLight(ADirectionalLight* LightActor, const FVector& BodyDir, float IntensityLux, float TempK);
    void ApplyFogAndPostProcess(const FMurimSkyState& State, const FMurimLookConfig& LookConfig);
    void WriteMpcSkyParameters(const FMurimSkyState& State);
    void UpdateNiagaraParameters(const UMurimWorldSubsystem& Subsystem);

    TWeakObjectPtr<UMurimWorldSubsystem> CachedWorldSubsystem;
    TWeakObjectPtr<APlayerController> CachedPlayerController;
    TWeakObjectPtr<APawn> CachedAttachedPawn;
    FDelegateHandle ClockStateChangedHandle;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollection> MpcWorld;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialParameterCollectionInstance> MpcInstance;

    FMurimSkyState LastSkyState;
};
