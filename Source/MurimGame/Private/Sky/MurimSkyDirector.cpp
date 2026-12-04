#include "Sky/MurimSkyDirector.h"

#include "Camera/MurimCameraPawn.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Math/UnrealMathUtility.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "World/MurimWorldSubsystem.h"

namespace
{
struct FWeatherVisualTargets
{
    float CloudCover = 0.15f;
    float CloudFair = 1.0f;
    float CloudDeck = 0.0f;
    float CloudPrecip = 0.0f;
    float MistAmount = 0.0f;
};

constexpr FWeatherVisualTargets WeatherTargetTable[Murim::NumWeatherTypes] = {
    {0.15f, 1.0f, 0.0f, 0.0f, 0.0f}, // Clear
    {0.95f, 0.0f, 1.0f, 0.0f, 0.0f}, // Overcast
    {1.00f, 0.0f, 0.0f, 1.0f, 0.0f}, // Rain
    {0.15f, 1.0f, 0.0f, 0.0f, 1.0f}, // Mist
    {1.00f, 0.0f, 0.0f, 1.0f, 0.0f}, // Snow
};

template <typename TActor> TActor* FindFirstActorIfNull(UWorld* World, TActor* Existing)
{
    if (Existing || !World)
    {
        return Existing;
    }
    for (TActorIterator<TActor> It(World); It; ++It)
    {
        return *It;
    }
    return nullptr;
}

float SmoothAlpha01(float Value)
{
    return FMath::SmoothStep(0.0f, 1.0f, FMath::Clamp(Value, 0.0f, 1.0f));
}

FMurimMoodEntry LerpMoodEntry(const FMurimMoodEntry& From, const FMurimMoodEntry& To, float Alpha)
{
    FMurimMoodEntry Out;
    Out.KeyLux = FMath::Lerp(From.KeyLux, To.KeyLux, Alpha);
    Out.KeyTempK = FMath::Lerp(From.KeyTempK, To.KeyTempK, Alpha);
    Out.FogDensity = FMath::Lerp(From.FogDensity, To.FogDensity, Alpha);
    Out.Saturation = FMath::Lerp(From.Saturation, To.Saturation, Alpha);
    Out.ExposureBias = FMath::Lerp(From.ExposureBias, To.ExposureBias, Alpha);
    return Out;
}

void EvaluateBlendedMoods(const FMurimLookConfig& LookConfig, const Murim::FSeasonBlend& Blend,
                          FMurimMoodEntry (&OutMoods)[FMurimLookConfig::NumDayPhases])
{
    const float SeasonAlpha = SmoothAlpha01(static_cast<float>(Blend.Permille) / 1000.0f);
    for (int32 PhaseIdx = 0; PhaseIdx < FMurimLookConfig::NumDayPhases; ++PhaseIdx)
    {
        const Murim::EDayPhase Phase = static_cast<Murim::EDayPhase>(PhaseIdx);
        const FMurimMoodEntry& FromMood = LookConfig.GetMood(Blend.From, Phase);
        const FMurimMoodEntry& ToMood = LookConfig.GetMood(Blend.To, Phase);
        OutMoods[PhaseIdx] = LerpMoodEntry(FromMood, ToMood, SeasonAlpha);
    }
}

void EvaluateSunMood(const FMurimMoodEntry (&Moods)[FMurimLookConfig::NumDayPhases], double TickOfDay, float& OutLux,
                     float& OutTempK)
{
    const FMurimMoodEntry& Dawn = Moods[static_cast<int32>(Murim::EDayPhase::Dawn)];
    const FMurimMoodEntry& Day = Moods[static_cast<int32>(Murim::EDayPhase::Day)];
    const FMurimMoodEntry& Dusk = Moods[static_cast<int32>(Murim::EDayPhase::Dusk)];

    if (TickOfDay <= 1000.0)
    {
        OutLux = Dawn.KeyLux;
        OutTempK = Dawn.KeyTempK;
        return;
    }
    if (TickOfDay <= 8000.0)
    {
        const float Alpha = SmoothAlpha01(static_cast<float>((TickOfDay - 1000.0) / 7000.0));
        OutLux = FMath::Lerp(Dawn.KeyLux, Day.KeyLux, Alpha);
        OutTempK = FMath::Lerp(Dawn.KeyTempK, Day.KeyTempK, Alpha);
        return;
    }
    if (TickOfDay <= 15000.0)
    {
        const float Alpha = SmoothAlpha01(static_cast<float>((TickOfDay - 8000.0) / 7000.0));
        OutLux = FMath::Lerp(Day.KeyLux, Dusk.KeyLux, Alpha);
        OutTempK = FMath::Lerp(Day.KeyTempK, Dusk.KeyTempK, Alpha);
        return;
    }
    OutLux = Dusk.KeyLux;
    OutTempK = Dusk.KeyTempK;
}

void EvaluateAtmosphereMood(const FMurimMoodEntry (&Moods)[FMurimLookConfig::NumDayPhases], double TickOfDay,
                            float& OutFog, float& OutSat, float& OutExp)
{
    const FMurimMoodEntry& Dawn = Moods[static_cast<int32>(Murim::EDayPhase::Dawn)];
    const FMurimMoodEntry& Day = Moods[static_cast<int32>(Murim::EDayPhase::Day)];
    const FMurimMoodEntry& Dusk = Moods[static_cast<int32>(Murim::EDayPhase::Dusk)];
    const FMurimMoodEntry& Night = Moods[static_cast<int32>(Murim::EDayPhase::Night)];

    FMurimMoodEntry Blended = Night;
    if (TickOfDay < 1000.0)
    {
        Blended = LerpMoodEntry(Night, Dawn, SmoothAlpha01(static_cast<float>((TickOfDay + 1000.0) / 2000.0)));
    }
    else if (TickOfDay < 8000.0)
    {
        Blended = LerpMoodEntry(Dawn, Day, SmoothAlpha01(static_cast<float>((TickOfDay - 1000.0) / 7000.0)));
    }
    else if (TickOfDay < 15000.0)
    {
        Blended = LerpMoodEntry(Day, Dusk, SmoothAlpha01(static_cast<float>((TickOfDay - 8000.0) / 7000.0)));
    }
    else if (TickOfDay < 17000.0)
    {
        Blended = LerpMoodEntry(Dusk, Night, SmoothAlpha01(static_cast<float>((TickOfDay - 15000.0) / 2000.0)));
    }
    else if (TickOfDay > 23000.0)
    {
        Blended = LerpMoodEntry(Night, Dawn, SmoothAlpha01(static_cast<float>((TickOfDay - 23000.0) / 2000.0)));
    }

    OutFog = Blended.FogDensity;
    OutSat = Blended.Saturation;
    OutExp = Blended.ExposureBias;
}

void EvaluateWeatherTargets(const Murim::FWeatherSample& Weather, const FMurimLookConfig& LookConfig,
                            FMurimSkyState& InOutState, FMurimWeatherModifier& OutMod)
{
    const int32 PrevIdx = FMath::Clamp(static_cast<int32>(Weather.Previous), 0, Murim::NumWeatherTypes - 1);
    const int32 CurrIdx = FMath::Clamp(static_cast<int32>(Weather.Current), 0, Murim::NumWeatherTypes - 1);
    const float Alpha = SmoothAlpha01(static_cast<float>(Weather.BlendPermille) / 1000.0f);

    const FWeatherVisualTargets& PrevTargets = WeatherTargetTable[PrevIdx];
    const FWeatherVisualTargets& CurrTargets = WeatherTargetTable[CurrIdx];
    InOutState.CloudCover = FMath::Lerp(PrevTargets.CloudCover, CurrTargets.CloudCover, Alpha);
    InOutState.CloudFair = FMath::Lerp(PrevTargets.CloudFair, CurrTargets.CloudFair, Alpha);
    InOutState.CloudDeck = FMath::Lerp(PrevTargets.CloudDeck, CurrTargets.CloudDeck, Alpha);
    InOutState.CloudPrecip = FMath::Lerp(PrevTargets.CloudPrecip, CurrTargets.CloudPrecip, Alpha);
    InOutState.MistAmount = FMath::Lerp(PrevTargets.MistAmount, CurrTargets.MistAmount, Alpha);

    const FMurimWeatherModifier& PrevMod = LookConfig.GetWeatherModifier(Weather.Previous);
    const FMurimWeatherModifier& CurrMod = LookConfig.GetWeatherModifier(Weather.Current);
    OutMod.KeyLuxScale = FMath::Lerp(PrevMod.KeyLuxScale, CurrMod.KeyLuxScale, Alpha);
    OutMod.FogDensityAdd = FMath::Lerp(PrevMod.FogDensityAdd, CurrMod.FogDensityAdd, Alpha);
    OutMod.SaturationScale = FMath::Lerp(PrevMod.SaturationScale, CurrMod.SaturationScale, Alpha);
    OutMod.ExposureBiasAdd = FMath::Lerp(PrevMod.ExposureBiasAdd, CurrMod.ExposureBiasAdd, Alpha);
}

UDirectionalLightComponent* GetDirLightComponent(const ADirectionalLight* LightActor)
{
    return LightActor ? Cast<UDirectionalLightComponent>(LightActor->GetLightComponent()) : nullptr;
}

void ConfigureDirectionalLightActor(ADirectionalLight* LightActor, int32 AtmosphereIndex)
{
    if (UDirectionalLightComponent* Comp = GetDirLightComponent(LightActor))
    {
        if (Comp->Mobility != EComponentMobility::Movable)
        {
            Comp->SetMobility(EComponentMobility::Movable);
        }
        Comp->SetUseTemperature(true);
        Comp->SetAtmosphereSunLight(true);
        Comp->SetAtmosphereSunLightIndex(AtmosphereIndex);
    }
}

void ConfigureNiagaraComponent(UNiagaraComponent* Comp, UNiagaraSystem* SystemAsset)
{
    if (Comp && SystemAsset && Comp->GetAsset() != SystemAsset)
    {
        Comp->SetAsset(SystemAsset);
    }
}
} // namespace

AMurimSkyDirector::AMurimSkyDirector()
{
    PrimaryActorTick.bCanEverTick = true;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(SceneRoot);

    RainComponent = CreateDefaultSubobject<UNiagaraComponent>(TEXT("RainComponent"));
    RainComponent->SetupAttachment(SceneRoot);

    SnowComponent = CreateDefaultSubobject<UNiagaraComponent>(TEXT("SnowComponent"));
    SnowComponent->SetupAttachment(SceneRoot);

    LeavesComponent = CreateDefaultSubobject<UNiagaraComponent>(TEXT("LeavesComponent"));
    LeavesComponent->SetupAttachment(SceneRoot);
}

void AMurimSkyDirector::BeginPlay()
{
    Super::BeginPlay();

    DiscoverSkyActors();
    ConfigureSkyActors();
    CacheSubsystemAndMpc();

    if (CachedWorldSubsystem.IsValid())
    {
        ClockStateChangedHandle =
            CachedWorldSubsystem->OnClockStateChanged.AddUObject(this, &AMurimSkyDirector::HandleClockStateChanged);
    }
    HandleClockStateChanged();
    TryAttachNiagaraToPawn();
    ApplyCurrentSkyState();
}

void AMurimSkyDirector::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (CachedWorldSubsystem.IsValid() && ClockStateChangedHandle.IsValid())
    {
        CachedWorldSubsystem->OnClockStateChanged.Remove(ClockStateChangedHandle);
        ClockStateChangedHandle.Reset();
    }

    DetachNiagaraFromPawn();
    MpcInstance = nullptr;
    MpcWorld = nullptr;
    CachedWorldSubsystem.Reset();
    CachedPlayerController.Reset();
    bHasLightingKey = false;
    SettledPausedFrames = 0;
    bSkyLightRealTimeCaptureEnabled = false;
    bHasSkyDomeCameraLocation = false;
    bHasLeavesFocusCache = false;

    Super::EndPlay(EndPlayReason);
}

void AMurimSkyDirector::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    TryAttachNiagaraToPawn();
    ApplyCurrentSkyState();
}

FVector AMurimSkyDirector::ComputeCelestialDirection(double AngleDeg, double PeakElevationDeg)
{
    const double AngleRad = FMath::DegreesToRadians(AngleDeg);
    const double ElevRad = FMath::DegreesToRadians(PeakElevationDeg);
    const FVector East(0.0, 1.0, 0.0);
    const FVector South(-1.0, 0.0, 0.0);
    const FVector Up(0.0, 0.0, 1.0);

    const FVector MeridianPlane = South * FMath::Cos(ElevRad) + Up * FMath::Sin(ElevRad);
    const FVector BodyDir = East * FMath::Cos(AngleRad) + MeridianPlane * FMath::Sin(AngleRad);
    return BodyDir.GetSafeNormal();
}

FMurimSkyState AMurimSkyDirector::EvaluateSkyState(const Murim::FCalendarDate& Date,
                                                   const Murim::FSeasonBlend& SeasonBlend,
                                                   const Murim::FWeatherSample& Weather,
                                                   const FMurimLookConfig& LookConfig)
{
    FMurimSkyState State;
    constexpr double LightTicks = static_cast<double>(Murim::DuskEndTick);
    constexpr double NightTicks = static_cast<double>(Murim::TicksPerDay - Murim::DuskEndTick);
    const double Tick = static_cast<double>(FMath::Clamp(Date.TickOfDay, 0, Murim::TicksPerDay));

    const double SunAngleDeg =
        (Tick < LightTicks) ? (180.0 * Tick / LightTicks) : (180.0 + 180.0 * (Tick - LightTicks) / NightTicks);
    const double MoonAngleDeg =
        (Tick >= LightTicks) ? (180.0 * (Tick - LightTicks) / NightTicks) : (180.0 + 180.0 * Tick / LightTicks);

    State.SunDir = ComputeCelestialDirection(SunAngleDeg, static_cast<double>(LookConfig.SunPeakElevationDeg));
    State.MoonDir = ComputeCelestialDirection(MoonAngleDeg, static_cast<double>(LookConfig.MoonPeakElevationDeg));

    const double SunElevDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(State.SunDir.Z, -1.0, 1.0)));
    const double MoonElevDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(State.MoonDir.Z, -1.0, 1.0)));
    State.SunHorizonFade =
        (Tick > 0.0 && Tick < LightTicks) ? static_cast<float>(FMath::Clamp(SunElevDeg / 2.0, 0.0, 1.0)) : 0.0f;
    State.MoonHorizonFade = (Tick > LightTicks && Tick < static_cast<double>(Murim::TicksPerDay))
                                ? static_cast<float>(FMath::Clamp(MoonElevDeg / 2.0, 0.0, 1.0))
                                : 0.0f;
    State.NightAmount = static_cast<float>(FMath::Clamp(-SunElevDeg / 6.0, 0.0, 1.0));

    FMurimMoodEntry BlendedMoods[FMurimLookConfig::NumDayPhases];
    EvaluateBlendedMoods(LookConfig, SeasonBlend, BlendedMoods);

    float SunMoodLux = 0.0f;
    EvaluateSunMood(BlendedMoods, Tick, SunMoodLux, State.SunTempK);
    const FMurimMoodEntry& NightMood = BlendedMoods[static_cast<int32>(Murim::EDayPhase::Night)];
    State.MoonTempK = NightMood.KeyTempK;
    EvaluateAtmosphereMood(BlendedMoods, Tick, State.FogDensity, State.Saturation, State.ExposureBias);

    FMurimWeatherModifier WeatherMod;
    EvaluateWeatherTargets(Weather, LookConfig, State, WeatherMod);

    State.SunLux = SunMoodLux * WeatherMod.KeyLuxScale * State.SunHorizonFade;
    State.MoonLux = NightMood.KeyLux * WeatherMod.KeyLuxScale * State.MoonHorizonFade;
    State.FogDensity += WeatherMod.FogDensityAdd;
    State.Saturation *= WeatherMod.SaturationScale;
    State.ExposureBias += WeatherMod.ExposureBiasAdd;
    return State;
}

void AMurimSkyDirector::ApplyCurrentSkyState()
{
    UMurimWorldSubsystem* Subsystem = CachedWorldSubsystem.Get();
    if (!Subsystem)
    {
        return;
    }

    const bool bKeyChanged = UpdateSkyLightingAndAtmosphere(*Subsystem);
    UpdateSkyLightCaptureGate(Subsystem->IsRunning(), bKeyChanged);
    UpdateSkyDomeTransform();
    UpdateLeavesFocusParameters(*Subsystem);
}

void AMurimSkyDirector::DiscoverSkyActors()
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }
    if (!SunLight || !MoonLight)
    {
        for (TActorIterator<ADirectionalLight> It(World); It; ++It)
        {
            ADirectionalLight* Light = *It;
            const UDirectionalLightComponent* Comp = GetDirLightComponent(Light);
            if (!Comp)
            {
                continue;
            }
            if (!SunLight && Comp->AtmosphereSunLightIndex == 0 && Light != MoonLight)
            {
                SunLight = Light;
            }
            else if (!MoonLight && Comp->AtmosphereSunLightIndex == 1 && Light != SunLight)
            {
                MoonLight = Light;
            }
        }
    }
    SkyAtmosphere = FindFirstActorIfNull(World, SkyAtmosphere.Get());
    SkyLight = FindFirstActorIfNull(World, SkyLight.Get());
    VolumetricCloud = FindFirstActorIfNull(World, VolumetricCloud.Get());
    HeightFog = FindFirstActorIfNull(World, HeightFog.Get());
    PostProcessVolume = FindFirstActorIfNull(World, PostProcessVolume.Get());
}

void AMurimSkyDirector::ConfigureSkyActors()
{
    ConfigureDirectionalLightActor(SunLight, 0);
    ConfigureDirectionalLightActor(MoonLight, 1);

    if (SkyLight && SkyLight->GetLightComponent())
    {
        SkyLight->GetLightComponent()->SetRealTimeCapture(true);
        bSkyLightRealTimeCaptureEnabled = true;
    }
    SettledPausedFrames = 0;
    bHasLightingKey = false;
    bHasSkyDomeCameraLocation = false;
    bHasLeavesFocusCache = false;
    if (SkyDomeActor && SkyDomeActor->GetRootComponent() &&
        SkyDomeActor->GetRootComponent()->Mobility != EComponentMobility::Movable)
    {
        SkyDomeActor->GetRootComponent()->SetMobility(EComponentMobility::Movable);
    }
    if (PostProcessVolume)
    {
        PostProcessVolume->bUnbound = true;
    }

    ConfigureNiagaraComponent(RainComponent, RainSystem);
    ConfigureNiagaraComponent(SnowComponent, SnowSystem);
    ConfigureNiagaraComponent(LeavesComponent, LeavesSystem);
}

void AMurimSkyDirector::CacheSubsystemAndMpc()
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }
    CachedWorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>();
    CachedPlayerController = World->GetFirstPlayerController();

    static const TCHAR* const MpcAssetPath = TEXT("/Game/World/MPC_World.MPC_World");
    static const TCHAR* const MpcPackagePath = TEXT("/Game/World/MPC_World");

    UMaterialParameterCollection* FoundMpc = FindObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    if (!FoundMpc && FPackageName::DoesPackageExist(MpcPackagePath))
    {
        FoundMpc = LoadObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    }

    MpcWorld = FoundMpc;
    if (MpcWorld)
    {
        MpcInstance = World->GetParameterCollectionInstance(MpcWorld);
    }
}

void AMurimSkyDirector::HandleClockStateChanged()
{
    const bool bIsRunning = CachedWorldSubsystem.IsValid() && CachedWorldSubsystem->IsRunning();
    const bool bPaused = !bIsRunning;
    if (RainComponent)
    {
        RainComponent->SetPaused(bPaused);
    }
    if (SnowComponent)
    {
        SnowComponent->SetPaused(bPaused);
    }
    if (LeavesComponent)
    {
        LeavesComponent->SetPaused(bPaused);
    }
    if (bIsRunning)
    {
        SettledPausedFrames = 0;
        if (SkyLight && SkyLight->GetLightComponent() && !bSkyLightRealTimeCaptureEnabled)
        {
            SkyLight->GetLightComponent()->SetRealTimeCapture(true);
            bSkyLightRealTimeCaptureEnabled = true;
        }
    }
}

void AMurimSkyDirector::TryAttachNiagaraToPawn()
{
    APlayerController* PC = CachedPlayerController.Get();
    if (!PC && GetWorld())
    {
        PC = GetWorld()->GetFirstPlayerController();
        CachedPlayerController = PC;
    }
    APawn* Pawn = PC ? PC->GetPawn() : nullptr;
    if (!Pawn || !Pawn->GetRootComponent() || Pawn == CachedAttachedPawn.Get())
    {
        return;
    }

    CachedAttachedPawn = Pawn;
    bHasLeavesFocusCache = false;
    USceneComponent* TargetRoot = Pawn->GetRootComponent();
    const FAttachmentTransformRules Rules = FAttachmentTransformRules::SnapToTargetNotIncludingScale;
    if (RainComponent)
    {
        RainComponent->AttachToComponent(TargetRoot, Rules);
    }
    if (SnowComponent)
    {
        SnowComponent->AttachToComponent(TargetRoot, Rules);
    }
    if (LeavesComponent)
    {
        LeavesComponent->AttachToComponent(TargetRoot, Rules);
    }
}

void AMurimSkyDirector::DetachNiagaraFromPawn()
{
    if (!CachedAttachedPawn.IsValid())
    {
        return;
    }
    const FAttachmentTransformRules ReattachRules = FAttachmentTransformRules::KeepRelativeTransform;
    if (RainComponent && SceneRoot)
    {
        RainComponent->AttachToComponent(SceneRoot, ReattachRules);
    }
    if (SnowComponent && SceneRoot)
    {
        SnowComponent->AttachToComponent(SceneRoot, ReattachRules);
    }
    if (LeavesComponent && SceneRoot)
    {
        LeavesComponent->AttachToComponent(SceneRoot, ReattachRules);
    }
    CachedAttachedPawn.Reset();
}

bool AMurimSkyDirector::TryGetActiveCameraLocation(FVector& OutLocation)
{
    APlayerController* PC = CachedPlayerController.Get();
    if (!PC && GetWorld())
    {
        PC = GetWorld()->GetFirstPlayerController();
        CachedPlayerController = PC;
    }
    if (!PC)
    {
        return false;
    }
    if (PC->PlayerCameraManager)
    {
        OutLocation = PC->PlayerCameraManager->GetCameraLocation();
        return true;
    }
    FRotator IgnoredRotation;
    PC->GetPlayerViewPoint(OutLocation, IgnoredRotation);
    return true;
}

void AMurimSkyDirector::ApplyDirectionalLight(ADirectionalLight* LightActor, const FVector& BodyDir, float IntensityLux,
                                              float TempK)
{
    if (!LightActor)
    {
        return;
    }
    LightActor->SetActorRotation((-BodyDir).Rotation());
    if (UDirectionalLightComponent* Comp = GetDirLightComponent(LightActor))
    {
        Comp->SetIntensity(IntensityLux);
        Comp->SetTemperature(TempK);
        Comp->SetCastShadows(IntensityLux > 0.0f);
    }
}

void AMurimSkyDirector::ApplyFogAndPostProcess(const FMurimSkyState& State, const FMurimLookConfig& LookConfig)
{
    if (HeightFog)
    {
        if (UExponentialHeightFogComponent* FogComp = HeightFog->GetComponent())
        {
            FogComp->SetFogDensity(State.FogDensity);
            FogComp->SetSecondFogDensity(0.05f * State.MistAmount);
            FogComp->SetSecondFogHeightFalloff(0.8f);
            FogComp->SetSecondFogHeightOffset(-static_cast<float>(HeightFog->GetActorLocation().Z));
        }
    }
    if (PostProcessVolume)
    {
        PostProcessVolume->bUnbound = true;
        FPostProcessSettings& Settings = PostProcessVolume->Settings;
        Settings.bOverride_AutoExposureMinBrightness = true;
        Settings.bOverride_AutoExposureMaxBrightness = true;
        Settings.bOverride_AutoExposureBias = true;
        Settings.bOverride_ColorSaturation = true;
        Settings.AutoExposureMinBrightness = LookConfig.AutoExposureMinEv;
        Settings.AutoExposureMaxBrightness = LookConfig.AutoExposureMaxEv;
        Settings.AutoExposureBias = State.ExposureBias;
        Settings.ColorSaturation = FVector4(State.Saturation, State.Saturation, State.Saturation, 1.0);
    }
}

void AMurimSkyDirector::WriteMpcSkyParameters(const FMurimSkyState& State)
{
    if (!MpcInstance)
    {
        return;
    }

    static const FName MistAmountName(TEXT("MistAmount"));
    static const FName CloudCoverName(TEXT("CloudCover"));
    static const FName CloudFairName(TEXT("CloudFair"));
    static const FName CloudDeckName(TEXT("CloudDeck"));
    static const FName CloudPrecipName(TEXT("CloudPrecip"));
    static const FName NightAmountName(TEXT("NightAmount"));
    static const FName MoonDirName(TEXT("MoonDir"));

    MpcInstance->SetScalarParameterValue(MistAmountName, State.MistAmount);
    MpcInstance->SetScalarParameterValue(CloudCoverName, State.CloudCover);
    MpcInstance->SetScalarParameterValue(CloudFairName, State.CloudFair);
    MpcInstance->SetScalarParameterValue(CloudDeckName, State.CloudDeck);
    MpcInstance->SetScalarParameterValue(CloudPrecipName, State.CloudPrecip);
    MpcInstance->SetScalarParameterValue(NightAmountName, State.NightAmount);
    MpcInstance->SetVectorParameterValue(MoonDirName, FLinearColor(static_cast<float>(State.MoonDir.X),
                                                                   static_cast<float>(State.MoonDir.Y),
                                                                   static_cast<float>(State.MoonDir.Z), 0.0f));
}

void AMurimSkyDirector::UpdateNiagaraWeatherParameters(const UMurimWorldSubsystem& Subsystem)
{
    const Murim::FWeatherSample Weather = Subsystem.GetWeather();
    const float RainAmount = static_cast<float>(Weather.RainPermille) / 1000.0f;
    const float SnowAmount = static_cast<float>(Weather.SnowPermille) / 1000.0f;
    const float LeafFall = static_cast<float>(Subsystem.GetLeafFallPermille()) / 1000.0f;

    static const FName RainAmountParam(TEXT("User.RainAmount"));
    static const FName SnowAmountParam(TEXT("User.SnowAmount"));
    static const FName LeafFallParam(TEXT("User.LeafFall"));

    if (RainComponent && RainComponent->GetAsset())
    {
        RainComponent->SetVariableFloat(RainAmountParam, RainAmount);
    }
    if (SnowComponent && SnowComponent->GetAsset())
    {
        SnowComponent->SetVariableFloat(SnowAmountParam, SnowAmount);
    }
    if (LeavesComponent && LeavesComponent->GetAsset())
    {
        LeavesComponent->SetVariableFloat(LeafFallParam, LeafFall);
    }
}

void AMurimSkyDirector::UpdateSkyDomeTransform()
{
    FVector CameraLocation = FVector::ZeroVector;
    if (!SkyDomeActor || !TryGetActiveCameraLocation(CameraLocation))
    {
        return;
    }

    constexpr double MoveThresholdSq = 1.0 * 1.0;
    if (!bHasSkyDomeCameraLocation || FVector::DistSquared(CameraLocation, LastSkyDomeCameraLocation) > MoveThresholdSq)
    {
        SkyDomeActor->SetActorLocationAndRotation(CameraLocation, FQuat::Identity);
        LastSkyDomeCameraLocation = CameraLocation;
        bHasSkyDomeCameraLocation = true;
    }
}

void AMurimSkyDirector::UpdateLeavesFocusParameters(const UMurimWorldSubsystem& Subsystem)
{
    if (!LeavesComponent || !LeavesComponent->GetAsset())
    {
        return;
    }

    const AMurimCameraPawn* CameraPawn = Cast<AMurimCameraPawn>(CachedAttachedPawn.Get());
    if (!CameraPawn)
    {
        return;
    }

    if (bHasLeavesFocusCache && !Subsystem.IsRunning())
    {
        return;
    }

    const FMurimCameraRig& Rig = CameraPawn->GetRig();
    const FVector FocusPoint = Rig.GetFocusPoint();
    const double ArmCm = Rig.GetArmCm();

    constexpr double DeltaThreshold = 1.0;
    constexpr double DeltaThresholdSq = DeltaThreshold * DeltaThreshold;
    if (bHasLeavesFocusCache && FVector::DistSquared(FocusPoint, LastLeavesFocusPoint) <= DeltaThresholdSq &&
        FMath::Abs(ArmCm - LastLeavesArmCm) <= DeltaThreshold)
    {
        return;
    }

    static const FName FocusPointParam(TEXT("User.FocusPoint"));
    static const FName LeafDiscRadiusParam(TEXT("User.LeafDiscRadius"));
    LeavesComponent->SetVariableVec3(FocusPointParam, FocusPoint);
    LeavesComponent->SetVariableFloat(LeafDiscRadiusParam,
                                      FMath::Max(3000.0f, 0.5f * static_cast<float>(ArmCm)));

    LastLeavesFocusPoint = FocusPoint;
    LastLeavesArmCm = ArmCm;
    bHasLeavesFocusCache = true;
}

bool AMurimSkyDirector::UpdateSkyLightingAndAtmosphere(const UMurimWorldSubsystem& Subsystem)
{
    const Murim::FWeatherSample Weather = Subsystem.GetWeather();
    const FSkyLightingStateKey CurrentKey{
        Subsystem.GetTick(),
        Weather.Current,
        Weather.Previous,
        Weather.BlendPermille,
        Subsystem.GetLookConfigRevision(),
    };

    if (bHasLightingKey && CurrentKey == LastLightingKey)
    {
        return false;
    }

    const FMurimLookConfig& LookConfig = Subsystem.GetLookConfig();
    LastSkyState = EvaluateSkyState(Subsystem.GetDate(), Subsystem.GetSeasonBlend(), Weather, LookConfig);

    ApplyDirectionalLight(SunLight, LastSkyState.SunDir, LastSkyState.SunLux, LastSkyState.SunTempK);
    ApplyDirectionalLight(MoonLight, LastSkyState.MoonDir, LastSkyState.MoonLux, LastSkyState.MoonTempK);
    ApplyFogAndPostProcess(LastSkyState, LookConfig);
    WriteMpcSkyParameters(LastSkyState);
    UpdateNiagaraWeatherParameters(Subsystem);

    LastLightingKey = CurrentKey;
    bHasLightingKey = true;
    return true;
}

void AMurimSkyDirector::UpdateSkyLightCaptureGate(bool bIsRunning, bool bKeyChanged)
{
    // UE 5.8 time-sliced real-time SkyLight capture spans ~9-12 frames; keep capture enabled
    // across a full 12-frame cycle after pause or discrete lighting changes before idling.
    constexpr int32 SettledPausedSkyLightFrames = 12;

    if (bIsRunning || bKeyChanged)
    {
        SettledPausedFrames = 0;
    }
    else if (SettledPausedFrames < SettledPausedSkyLightFrames)
    {
        ++SettledPausedFrames;
    }

    const bool bShouldCapture = bIsRunning || bKeyChanged || (SettledPausedFrames < SettledPausedSkyLightFrames);
    if (SkyLight)
    {
        if (USkyLightComponent* SkyLightComp = SkyLight->GetLightComponent())
        {
            if (bShouldCapture != bSkyLightRealTimeCaptureEnabled)
            {
                SkyLightComp->SetRealTimeCapture(bShouldCapture);
                bSkyLightRealTimeCaptureEnabled = bShouldCapture;
            }
        }
    }
}
