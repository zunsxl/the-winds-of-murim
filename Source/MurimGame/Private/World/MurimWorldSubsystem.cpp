#include "World/MurimWorldSubsystem.h"

#include "Engine/World.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Math/UnrealMathUtility.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/DateTime.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "MurimGameModule.h"
#include "World/MurimConfigLoader.h"

#if !UE_BUILD_SHIPPING
#include "Debug/DebugDrawService.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Misc/SecureHash.h"
#endif

namespace
{
#if !UE_BUILD_SHIPPING
const TCHAR* SeasonToText(Murim::ESeason Season)
{
    static const TCHAR* const Names[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
    const int32 Idx = static_cast<int32>(Season);
    return (Idx >= 0 && Idx < 4) ? Names[Idx] : TEXT("Spring");
}

const TCHAR* PhaseToText(Murim::EDayPhase Phase)
{
    static const TCHAR* const Names[] = {TEXT("Dawn"), TEXT("Day"), TEXT("Dusk"), TEXT("Night")};
    const int32 Idx = static_cast<int32>(Phase);
    return (Idx >= 0 && Idx < 4) ? Names[Idx] : TEXT("Dawn");
}

const TCHAR* WeatherToText(Murim::EWeather Weather)
{
    static const TCHAR* const Names[] = {TEXT("Clear"), TEXT("Overcast"), TEXT("Rain"), TEXT("Mist"), TEXT("Snow")};
    const int32 Idx = static_cast<int32>(Weather);
    return (Idx >= 0 && Idx < 5) ? Names[Idx] : TEXT("Clear");
}

bool TryParseInt32Arg(const FString& Arg, int32 MinVal, int32 MaxVal, int32& OutValue)
{
    int32 Parsed = 0;
    if (!LexTryParseString(Parsed, *Arg) || Parsed < MinVal || Parsed > MaxVal)
    {
        return false;
    }
    OutValue = Parsed;
    return true;
}

bool TryParseInt64Arg(const FString& Arg, int64 MinVal, int64 MaxVal, int64& OutValue)
{
    int64 Parsed = 0;
    if (!LexTryParseString(Parsed, *Arg) || Parsed < MinVal || Parsed > MaxVal)
    {
        return false;
    }
    OutValue = Parsed;
    return true;
}

struct FMurimDevConsoleRegistry
{
    TArray<TWeakObjectPtr<UMurimWorldSubsystem>> ActiveSubsystems;
    TArray<IConsoleObject*> Commands;

    void PruneInvalid()
    {
        ActiveSubsystems.RemoveAll([](const TWeakObjectPtr<UMurimWorldSubsystem>& Ptr) { return !Ptr.IsValid(); });
    }

    UMurimWorldSubsystem* GetActiveTarget()
    {
        PruneInvalid();
        return (ActiveSubsystems.Num() > 0) ? ActiveSubsystems.Last().Get() : nullptr;
    }
};

FMurimDevConsoleRegistry& GetDevConsoleRegistry()
{
    static FMurimDevConsoleRegistry Registry;
    return Registry;
}

template <void (UMurimWorldSubsystem::*Handler)(const TArray<FString>&)>
void RegisterSharedConsoleCmd(TArray<IConsoleObject*>& OutCommands, const TCHAR* Name, const TCHAR* Help)
{
    if (IConsoleManager::Get().FindConsoleObject(Name))
    {
        return;
    }
    FConsoleCommandWithArgsDelegate Delegate = FConsoleCommandWithArgsDelegate::CreateLambda(
        [](const TArray<FString>& Args)
        {
            if (UMurimWorldSubsystem* Target = GetDevConsoleRegistry().GetActiveTarget())
            {
                (Target->*Handler)(Args);
            }
        });
    if (IConsoleObject* Cmd =
            IConsoleManager::Get().RegisterConsoleCommand(Name, Help, MoveTemp(Delegate), ECVF_Default))
    {
        OutCommands.Add(Cmd);
    }
}
#endif
} // namespace

bool UMurimWorldSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    const UWorld* World = Cast<UWorld>(Outer);
    return World != nullptr && World->IsGameWorld();
}

void UMurimWorldSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);

    const FMurimLoadedConfigs Loaded = FMurimConfigLoader::LoadAll();
    ClockConfig = Loaded.Clock;
    WeatherConfig = Loaded.Weather;
    CameraConfig = Loaded.Camera;
    LookConfig = Loaded.Look;

    const int32 Seed = ResolveLaunchSeed();
    Sim = MakeUnique<Murim::FWorldSim>(Seed, ClockConfig, WeatherConfig);
    AmbientSeconds = 0.0;
    LookConfigRevision = 0;
    bSimStateDirty = true;

    FString ProjectVersion = TEXT("0.1.0");
    if (GConfig)
    {
        GConfig->GetString(TEXT("/Script/EngineSettings.GeneralProjectSettings"), TEXT("ProjectVersion"),
                           ProjectVersion, GGameIni);
    }
    UE_LOG(LogMurim, Log, TEXT("MurimWorldSubsystem initialized (Version=%s, Seed=%d)"), *ProjectVersion, Seed);

    CacheMpcWorld();
    WriteMpcMotionParameters();
    PushAmbientTimeMpc();
    PushSimStateMpc();

#if !UE_BUILD_SHIPPING
    RegisterDevTools();
#endif
}

void UMurimWorldSubsystem::PostInitialize()
{
    Super::PostInitialize();

    // Re-bind after UWorld::SetupParameterCollectionInstances() replaces any instance created during Initialize().
    CacheMpcWorld();
    bSimStateDirty = true;
    WriteMpcMotionParameters();
    PushAmbientTimeMpc();
    PushSimStateMpc();
}

void UMurimWorldSubsystem::Deinitialize()
{
#if !UE_BUILD_SHIPPING
    UnregisterDevTools();
#endif

    OnDateChanged.Clear();
    OnWeatherChanged.Clear();
    OnClockStateChanged.Clear();
    MpcInstance = nullptr;
    MpcWorld = nullptr;
    Sim.Reset();

    Super::Deinitialize();
}

void UMurimWorldSubsystem::Tick(float DeltaTime)
{
    if (!Sim.IsValid())
    {
        return;
    }

    const int64 PrevTick = Sim->GetTick();
    const Murim::FCalendarDate PrevDate = Sim->GetDate();
    const Murim::EWeather PrevWeather = Sim->GetWeather().Current;

    Sim->Advance(static_cast<double>(DeltaTime));
    if (Sim->GetTick() != PrevTick)
    {
        bSimStateDirty = true;
    }

    if (Sim->IsRunning() && FMath::IsFinite(DeltaTime) && DeltaTime > 0.0f)
    {
        AmbientSeconds += static_cast<double>(DeltaTime);
        PushAmbientTimeMpc();
    }

    if (bSimStateDirty)
    {
        PushSimStateMpc();
    }
    BroadcastSimChanges(PrevDate, PrevWeather);
}

TStatId UMurimWorldSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimWorldSubsystem, STATGROUP_Tickables);
}

bool UMurimWorldSubsystem::IsTickable() const
{
    return !IsTemplate() && Sim.IsValid();
}

void UMurimWorldSubsystem::TogglePause()
{
    if (!Sim.IsValid())
    {
        return;
    }
    const bool bWasRunning = Sim->IsRunning();
    const Murim::EClockSpeed PrevSpeed = Sim->GetSpeed();
    Sim->TogglePause();
    BroadcastClockChangeIfNeeded(bWasRunning, PrevSpeed);
}

void UMurimWorldSubsystem::SelectSpeed(Murim::EClockSpeed NewSpeed)
{
    if (!Sim.IsValid())
    {
        return;
    }
    const bool bWasRunning = Sim->IsRunning();
    const Murim::EClockSpeed PrevSpeed = Sim->GetSpeed();
    Sim->SelectSpeed(NewSpeed);
    BroadcastClockChangeIfNeeded(bWasRunning, PrevSpeed);
}

void UMurimWorldSubsystem::SetHold(Murim::EHold Hold, bool bOn)
{
    if (!Sim.IsValid())
    {
        return;
    }
    const bool bWasRunning = Sim->IsRunning();
    const Murim::EClockSpeed PrevSpeed = Sim->GetSpeed();
    Sim->SetHold(Hold, bOn);
    BroadcastClockChangeIfNeeded(bWasRunning, PrevSpeed);
}

Murim::FCalendarDate UMurimWorldSubsystem::GetDate() const
{
    return Sim.IsValid() ? Sim->GetDate() : Murim::FCalendarDate();
}

Murim::FWeatherSample UMurimWorldSubsystem::GetWeather() const
{
    return Sim.IsValid() ? Sim->GetWeather() : Murim::FWeatherSample();
}

Murim::FSurfaceState UMurimWorldSubsystem::GetSurface() const
{
    return Sim.IsValid() ? Sim->GetSurface() : Murim::FSurfaceState();
}

Murim::FSeasonBlend UMurimWorldSubsystem::GetSeasonBlend() const
{
    return Sim.IsValid() ? Sim->GetSeasonBlend() : Murim::FSeasonBlend();
}

int32 UMurimWorldSubsystem::GetLeafFallPermille() const
{
    return Sim.IsValid() ? Sim->GetLeafFallPermille() : 0;
}

bool UMurimWorldSubsystem::IsRunning() const
{
    return Sim.IsValid() && Sim->IsRunning();
}

bool UMurimWorldSubsystem::IsUserPaused() const
{
    return Sim.IsValid() && Sim->IsUserPaused();
}

Murim::EClockSpeed UMurimWorldSubsystem::GetSpeed() const
{
    return Sim.IsValid() ? Sim->GetSpeed() : Murim::EClockSpeed::Ordinary;
}

Murim::EHold UMurimWorldSubsystem::GetHolds() const
{
    return Sim.IsValid() ? Sim->GetHolds() : Murim::EHold::Loading;
}

double UMurimWorldSubsystem::GetAmbientSeconds() const
{
    return AmbientSeconds;
}

int64 UMurimWorldSubsystem::GetTick() const
{
    return Sim.IsValid() ? Sim->GetTick() : 0;
}

int32 UMurimWorldSubsystem::GetSeed() const
{
    return Sim.IsValid() ? Sim->GetSeed() : 0;
}

const Murim::FClockConfig& UMurimWorldSubsystem::GetClockConfig() const
{
    return ClockConfig;
}

const Murim::FWeatherConfig& UMurimWorldSubsystem::GetWeatherConfig() const
{
    return WeatherConfig;
}

const FMurimCameraConfig& UMurimWorldSubsystem::GetCameraConfig() const
{
    return CameraConfig;
}

const FMurimLookConfig& UMurimWorldSubsystem::GetLookConfig() const
{
    return LookConfig;
}

int32 UMurimWorldSubsystem::ResolveLaunchSeed(const TCHAR* CommandLineOverride)
{
    const int64 UtcTicks = FDateTime::UtcNow().GetTicks();
    int32 Seed = static_cast<int32>(static_cast<uint32>(UtcTicks & 0xFFFFFFFF) ^
                                    static_cast<uint32>((UtcTicks >> 32) & 0xFFFFFFFF));

#if !UE_BUILD_SHIPPING
    const TCHAR* CmdLine = CommandLineOverride ? CommandLineOverride : FCommandLine::Get();
    FString SeedStr;
    if (CmdLine && FParse::Value(CmdLine, TEXT("MurimSeed="), SeedStr))
    {
        int32 ParsedSeed = 0;
        if (LexTryParseString(ParsedSeed, *SeedStr))
        {
            Seed = ParsedSeed;
        }
    }
#else
    (void)CommandLineOverride;
#endif

    return Seed;
}

void UMurimWorldSubsystem::CacheMpcWorld()
{
    static const TCHAR* const MpcAssetPath = TEXT("/Game/World/MPC_World.MPC_World");
    static const TCHAR* const MpcPackagePath = TEXT("/Game/World/MPC_World");

    UMaterialParameterCollection* FoundMpc = FindObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    if (!FoundMpc && FPackageName::DoesPackageExist(MpcPackagePath))
    {
        FoundMpc = LoadObject<UMaterialParameterCollection>(nullptr, MpcAssetPath);
    }

    MpcWorld = FoundMpc;
    if (MpcWorld && GetWorld())
    {
        MpcInstance = GetWorld()->GetParameterCollectionInstance(MpcWorld);
    }
}

void UMurimWorldSubsystem::PushAmbientTimeMpc()
{
    if (!MpcInstance)
    {
        return;
    }

    static const FName AmbientTimeName(TEXT("AmbientTime"));
    MpcInstance->SetScalarParameterValue(AmbientTimeName, static_cast<float>(AmbientSeconds));
}

void UMurimWorldSubsystem::PushSimStateMpc()
{
    if (!MpcInstance || !Sim.IsValid())
    {
        return;
    }

    static const FName CloudTimeName(TEXT("CloudTime"));
    static const FName DayFractionName(TEXT("DayFraction"));
    static const FName SeasonFromName(TEXT("SeasonFrom"));
    static const FName SeasonToName(TEXT("SeasonTo"));
    static const FName SeasonAlphaName(TEXT("SeasonAlpha"));
    static const FName WetnessName(TEXT("Wetness"));
    static const FName SnowCoverName(TEXT("SnowCover"));
    static const FName RainAmountName(TEXT("RainAmount"));
    static const FName SnowAmountName(TEXT("SnowAmount"));
    static const FName LeafFallName(TEXT("LeafFall"));

    const Murim::FCalendarDate Date = Sim->GetDate();
    const Murim::FSeasonBlend Blend = Sim->GetSeasonBlend();
    const Murim::FWeatherSample Weather = Sim->GetWeather();
    const Murim::FSurfaceState Surface = Sim->GetSurface();
    const float BlendT = static_cast<float>(Blend.Permille) / 1000.0f;

    MpcInstance->SetScalarParameterValue(CloudTimeName,
                                         static_cast<float>(static_cast<double>(Sim->GetTick()) / 100.0));
    MpcInstance->SetScalarParameterValue(DayFractionName,
                                         static_cast<float>(Date.TickOfDay) / static_cast<float>(Murim::TicksPerDay));
    MpcInstance->SetScalarParameterValue(SeasonFromName, static_cast<float>(static_cast<int32>(Blend.From)));
    MpcInstance->SetScalarParameterValue(SeasonToName, static_cast<float>(static_cast<int32>(Blend.To)));
    MpcInstance->SetScalarParameterValue(SeasonAlphaName, FMath::SmoothStep(0.0f, 1.0f, BlendT));
    MpcInstance->SetScalarParameterValue(WetnessName, static_cast<float>(Surface.WetnessPpm) /
                                                          static_cast<float>(Murim::MaxSurfacePpm));
    MpcInstance->SetScalarParameterValue(SnowCoverName, static_cast<float>(Surface.SnowPpm) /
                                                            static_cast<float>(Murim::MaxSurfacePpm));
    MpcInstance->SetScalarParameterValue(RainAmountName, static_cast<float>(Weather.RainPermille) / 1000.0f);
    MpcInstance->SetScalarParameterValue(SnowAmountName, static_cast<float>(Weather.SnowPermille) / 1000.0f);
    MpcInstance->SetScalarParameterValue(LeafFallName, static_cast<float>(Sim->GetLeafFallPermille()) / 1000.0f);
    bSimStateDirty = false;
}

void UMurimWorldSubsystem::WriteMpcMotionParameters()
{
    if (!MpcInstance)
    {
        return;
    }

    static const FName CloudDriftName(TEXT("CloudDriftCmPerS"));
    static const FName RiverFlowName(TEXT("RiverFlowCmPerS"));
    static const FName StreamFlowName(TEXT("StreamFlowCmPerS"));
    static const FName TreeSwayMaxName(TEXT("TreeSwayMaxCm"));
    static const FName TreeSwayPeriodName(TEXT("TreeSwayPeriodS"));
    static const FName GrassSwayMaxName(TEXT("GrassSwayMaxCm"));
    static const FName GustWavelengthName(TEXT("GustWavelengthCm"));
    static const FName GustSpeedName(TEXT("GustSpeedCmPerS"));
    static const FName GustBrightnessName(TEXT("GustBrightness"));

    const FMurimLookMotionConfig& Motion = LookConfig.Motion;
    MpcInstance->SetScalarParameterValue(CloudDriftName, Motion.CloudDriftCmPerS);
    MpcInstance->SetScalarParameterValue(RiverFlowName, Motion.RiverFlowCmPerS);
    MpcInstance->SetScalarParameterValue(StreamFlowName, Motion.StreamFlowCmPerS);
    MpcInstance->SetScalarParameterValue(TreeSwayMaxName, Motion.TreeSwayMaxCm);
    MpcInstance->SetScalarParameterValue(TreeSwayPeriodName, Motion.TreeSwayPeriodS);
    MpcInstance->SetScalarParameterValue(GrassSwayMaxName, Motion.GrassSwayMaxCm);
    MpcInstance->SetScalarParameterValue(GustWavelengthName, Motion.GustWavelengthCm);
    MpcInstance->SetScalarParameterValue(GustSpeedName, Motion.GustSpeedCmPerS);
    MpcInstance->SetScalarParameterValue(GustBrightnessName, Motion.GustBrightness);
}

void UMurimWorldSubsystem::BroadcastClockChangeIfNeeded(bool bWasRunning, Murim::EClockSpeed PrevSpeed)
{
    if (!Sim.IsValid())
    {
        return;
    }
    if (Sim->IsRunning() != bWasRunning || Sim->GetSpeed() != PrevSpeed)
    {
        bSimStateDirty = true;
        OnClockStateChanged.Broadcast();
    }
}

void UMurimWorldSubsystem::BroadcastSimChanges(const Murim::FCalendarDate& PrevDate, Murim::EWeather PrevWeather)
{
    if (!Sim.IsValid())
    {
        return;
    }
    const Murim::FCalendarDate NewDate = Sim->GetDate();
    if (NewDate.Year != PrevDate.Year || NewDate.Season != PrevDate.Season || NewDate.Day != PrevDate.Day)
    {
        OnDateChanged.Broadcast();
    }
    if (Sim->GetWeather().Current != PrevWeather)
    {
        OnWeatherChanged.Broadcast();
    }
}

#if !UE_BUILD_SHIPPING
void UMurimWorldSubsystem::ReloadLook()
{
    LookConfig = FMurimConfigLoader::LoadLookConfig();
    ++LookConfigRevision;
    bSimStateDirty = true;
    WriteMpcMotionParameters();
    PushSimStateMpc();
}

void UMurimWorldSubsystem::SetDebugRigLineProvider(TFunction<FString()> Provider)
{
    DebugRigLineProvider = MoveTemp(Provider);
}

bool UMurimWorldSubsystem::DevSetTime(int64 Year, Murim::ESeason Season, int32 Day, int32 TickOfDay)
{
    if (!Sim.IsValid())
    {
        return false;
    }
    const Murim::FCalendarDate PrevDate = Sim->GetDate();
    const Murim::EWeather PrevWeather = Sim->GetWeather().Current;
    if (!Sim->DevSetTime(Year, Season, Day, TickOfDay))
    {
        return false;
    }
    bSimStateDirty = true;
    PushSimStateMpc();
    BroadcastSimChanges(PrevDate, PrevWeather);
    return true;
}

bool UMurimWorldSubsystem::DevSetWeather(Murim::EWeather Weather)
{
    if (!Sim.IsValid())
    {
        return false;
    }
    const Murim::EWeather PrevWeather = Sim->GetWeather().Current;
    if (!Sim->DevSetWeather(Weather))
    {
        return false;
    }
    bSimStateDirty = true;
    PushSimStateMpc();
    if (Sim->GetWeather().Current != PrevWeather)
    {
        OnWeatherChanged.Broadcast();
    }
    return true;
}

void UMurimWorldSubsystem::DevSetSurface(int32 WetPpm, int32 SnowPpm)
{
    if (!Sim.IsValid())
    {
        return;
    }
    Sim->DevSetSurface(WetPpm, SnowPpm);
    bSimStateDirty = true;
    PushSimStateMpc();
}

bool UMurimWorldSubsystem::DevSetClockRate(int32 Multiplier)
{
    return Sim.IsValid() && Sim->DevSetClockRate(Multiplier);
}

bool UMurimWorldSubsystem::DevSetSeasonSpells(Murim::ESeason Season,
                                              TConstArrayView<TPair<Murim::EWeather, int32>> Spells,
                                              Murim::EWeather PrevWeather)
{
    if (!Sim.IsValid())
    {
        return false;
    }
    const Murim::EWeather OldWeather = Sim->GetWeather().Current;
    if (!Sim->DevSetSeasonSpells(Season, Spells, PrevWeather))
    {
        return false;
    }
    bSimStateDirty = true;
    PushSimStateMpc();
    if (Sim->GetWeather().Current != OldWeather)
    {
        OnWeatherChanged.Broadcast();
    }
    return true;
}

void UMurimWorldSubsystem::SetDebugHudEnabled(bool bEnabled)
{
    bDebugHudEnabled = bEnabled;
}

bool UMurimWorldSubsystem::IsDebugHudEnabled() const
{
    return bDebugHudEnabled;
}

FMurimWorldStateSnapshot UMurimWorldSubsystem::GetWorldStateSnapshot() const
{
    FMurimWorldStateSnapshot Snap;
    if (Sim.IsValid())
    {
        Snap.Seed = Sim->GetSeed();
        Snap.Tick = Sim->GetTick();
        Snap.Date = Sim->GetDate();
        Snap.SeasonBlend = Sim->GetSeasonBlend();
        Snap.Weather = Sim->GetWeather();
        Snap.Surface = Sim->GetSurface();
        Snap.LeafFallPermille = Sim->GetLeafFallPermille();
        Snap.bRunning = Sim->IsRunning();
        Snap.bUserPaused = Sim->IsUserPaused();
        Snap.Speed = Sim->GetSpeed();
        Snap.Holds = Sim->GetHolds();
        Snap.AmbientSeconds = AmbientSeconds;
        Snap.CloudTime = static_cast<double>(Snap.Tick) / 100.0;
        Snap.LookConfigRevision = LookConfigRevision;
    }

    if (MpcInstance)
    {
        MpcInstance->GetScalarParameterValue(FName(TEXT("AmbientTime")), Snap.MpcAmbientTime);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudTime")), Snap.MpcCloudTime);
        MpcInstance->GetScalarParameterValue(FName(TEXT("DayFraction")), Snap.MpcDayFraction);
        MpcInstance->GetScalarParameterValue(FName(TEXT("SeasonFrom")), Snap.MpcSeasonFrom);
        MpcInstance->GetScalarParameterValue(FName(TEXT("SeasonTo")), Snap.MpcSeasonTo);
        MpcInstance->GetScalarParameterValue(FName(TEXT("SeasonAlpha")), Snap.MpcSeasonAlpha);
        MpcInstance->GetScalarParameterValue(FName(TEXT("Wetness")), Snap.MpcWetness);
        MpcInstance->GetScalarParameterValue(FName(TEXT("SnowCover")), Snap.MpcSnowCover);
        MpcInstance->GetScalarParameterValue(FName(TEXT("RainAmount")), Snap.MpcRainAmount);
        MpcInstance->GetScalarParameterValue(FName(TEXT("SnowAmount")), Snap.MpcSnowAmount);
        MpcInstance->GetScalarParameterValue(FName(TEXT("MistAmount")), Snap.MpcMistAmount);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudCover")), Snap.MpcCloudCover);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudFair")), Snap.MpcCloudFair);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudDeck")), Snap.MpcCloudDeck);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudPrecip")), Snap.MpcCloudPrecip);
        MpcInstance->GetScalarParameterValue(FName(TEXT("LeafFall")), Snap.MpcLeafFall);
        MpcInstance->GetScalarParameterValue(FName(TEXT("NightAmount")), Snap.MpcNightAmount);
        MpcInstance->GetScalarParameterValue(FName(TEXT("TreeSwayMaxCm")), Snap.MpcTreeSwayMaxCm);
        MpcInstance->GetScalarParameterValue(FName(TEXT("GrassSwayMaxCm")), Snap.MpcGrassSwayMaxCm);
        MpcInstance->GetScalarParameterValue(FName(TEXT("RiverFlowCmPerS")), Snap.MpcRiverFlowCmPerS);
        MpcInstance->GetScalarParameterValue(FName(TEXT("StreamFlowCmPerS")), Snap.MpcStreamFlowCmPerS);
        MpcInstance->GetScalarParameterValue(FName(TEXT("CloudDriftCmPerS")), Snap.MpcCloudDriftCmPerS);

        FLinearColor VecVal = FLinearColor::Black;
        if (MpcInstance->GetVectorParameterValue(FName(TEXT("MoonDir")), VecVal))
        {
            Snap.MpcMoonDir = FVector(VecVal.R, VecVal.G, VecVal.B);
        }
        if (MpcInstance->GetVectorParameterValue(FName(TEXT("SightStart")), VecVal))
        {
            Snap.MpcSightStart = FVector(VecVal.R, VecVal.G, VecVal.B);
        }
        if (MpcInstance->GetVectorParameterValue(FName(TEXT("SightEnd")), VecVal))
        {
            Snap.MpcSightEnd = FVector(VecVal.R, VecVal.G, VecVal.B);
        }
    }

    return Snap;
}

void UMurimWorldSubsystem::SetUserPausedForTest(bool bPaused)
{
    if (!Sim.IsValid() || Sim->IsUserPaused() == bPaused)
    {
        return;
    }
    TogglePause();
}

bool UMurimWorldSubsystem::SetDeterministicWorldState(int64 Year, Murim::ESeason Season, int32 Day, int32 TickOfDay,
                                                      Murim::EWeather Weather, int32 WetPpm, int32 SnowPpm,
                                                      bool bPauseClock, bool bImmediateWeather)
{
    if (!Sim.IsValid())
    {
        return false;
    }

    if (!DevSetTime(Year, Season, Day, TickOfDay))
    {
        return false;
    }

    bool bWeatherOk = false;
    if (bImmediateWeather)
    {
        const int32 SeasonTicks = ClockConfig.DaysPerSeason * Murim::TicksPerDay;
        const TPair<Murim::EWeather, int32> SingleSpell[] = {TPair<Murim::EWeather, int32>(Weather, SeasonTicks)};
        bWeatherOk = DevSetSeasonSpells(Season, SingleSpell, Weather);
    }
    if (!bWeatherOk)
    {
        bWeatherOk = DevSetWeather(Weather);
    }
    if (!bWeatherOk)
    {
        return false;
    }

    DevSetSurface(WetPpm, SnowPpm);
    SetUserPausedForTest(bPauseClock);
    return true;
}

FString UMurimWorldSubsystem::Compute30DayWeatherScheduleHash(TArray<FString>* OutSpellSummaries) const
{
    if (OutSpellSummaries)
    {
        OutSpellSummaries->Reset();
    }
    if (!Sim.IsValid())
    {
        return FString();
    }

    Murim::FWorldSim TempSim(Sim->GetSeed(), ClockConfig, WeatherConfig);
    TempSim.SetHold(Murim::EHold::Loading, false);

    const int64 TargetTicks = 30LL * static_cast<int64>(Murim::TicksPerDay);
    const int64 SeasonTicks =
        static_cast<int64>(ClockConfig.DaysPerSeason) * static_cast<int64>(Murim::TicksPerDay);
    if (SeasonTicks <= 0)
    {
        return FString();
    }

    FSHA1 Hasher;
    int64 SeasonStartTick = 0;
    while (SeasonStartTick < TargetTicks)
    {
        const int32 SpellCount = TempSim.GetCurrentSpellCount();
        for (int32 Idx = 0; Idx < SpellCount; ++Idx)
        {
            const Murim::FWeatherSpell Spell = TempSim.GetSpell(Idx);
            const int64 SpellAbsStart = SeasonStartTick + Spell.StartTickInSeason;
            if (SpellAbsStart >= TargetTicks)
            {
                break;
            }
            const FString Entry = FString::Printf(TEXT("%lld:%s:%lld:%d"), SeasonStartTick,
                                                  WeatherToText(Spell.Weather), Spell.StartTickInSeason,
                                                  Spell.LengthTicks);
            auto AnsiEntry = StringCast<ANSICHAR>(*Entry);
            Hasher.Update(reinterpret_cast<const uint8*>(AnsiEntry.Get()), AnsiEntry.Length());
            if (OutSpellSummaries)
            {
                OutSpellSummaries->Add(Entry);
            }
        }
        SeasonStartTick += SeasonTicks;
        if (SeasonStartTick < TargetTicks)
        {
            TempSim.AdvanceTicks(SeasonTicks);
        }
    }

    Hasher.Final();
    FSHAHash Digest;
    Hasher.GetHash(Digest.Hash);
    return Digest.ToString();
}

void UMurimWorldSubsystem::RegisterDevTools()
{
    FMurimDevConsoleRegistry& Registry = GetDevConsoleRegistry();
    Registry.PruneInvalid();
    Registry.ActiveSubsystems.AddUnique(this);

    if (Registry.Commands.Num() == 0)
    {
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdSetTime>(
            Registry.Commands, TEXT("Murim.SetTime"),
            TEXT("Usage: Murim.SetTime <year> <season 0-3> <day> <tickOfDay>"));
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdSetWeather>(
            Registry.Commands, TEXT("Murim.SetWeather"), TEXT("Usage: Murim.SetWeather <0-4>"));
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdSetSurface>(
            Registry.Commands, TEXT("Murim.SetSurface"), TEXT("Usage: Murim.SetSurface <wetPpm> <snowPpm>"));
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdClockRate>(Registry.Commands, TEXT("Murim.ClockRate"),
                                                                            TEXT("Usage: Murim.ClockRate <1-64>"));
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdDebugHud>(Registry.Commands, TEXT("Murim.DebugHud"),
                                                                           TEXT("Usage: Murim.DebugHud <0|1>"));
        RegisterSharedConsoleCmd<&UMurimWorldSubsystem::HandleCmdReloadLook>(
            Registry.Commands, TEXT("Murim.ReloadLook"), TEXT("Usage: Murim.ReloadLook"));
    }

    DebugDrawHandle = UDebugDrawService::Register(
        TEXT("Game"), FDebugDrawDelegate::CreateUObject(this, &UMurimWorldSubsystem::DrawDebugHud));
}

void UMurimWorldSubsystem::UnregisterDevTools()
{
    FMurimDevConsoleRegistry& Registry = GetDevConsoleRegistry();
    Registry.ActiveSubsystems.Remove(this);
    Registry.PruneInvalid();

    if (Registry.ActiveSubsystems.Num() == 0)
    {
        for (IConsoleObject* Cmd : Registry.Commands)
        {
            if (Cmd)
            {
                IConsoleManager::Get().UnregisterConsoleObject(Cmd, false);
            }
        }
        Registry.Commands.Reset();
    }

    if (DebugDrawHandle.IsValid())
    {
        UDebugDrawService::Unregister(DebugDrawHandle);
        DebugDrawHandle.Reset();
    }
    DebugRigLineProvider = nullptr;
    bDebugHudEnabled = false;
}

void UMurimWorldSubsystem::HandleCmdSetTime(const TArray<FString>& Args)
{
    int64 Year = 0;
    int32 Season = 0;
    int32 Day = 0;
    int32 TickOfDay = 0;
    if (Args.Num() != 4 || !TryParseInt64Arg(Args[0], 1, MAX_int64, Year) ||
        !TryParseInt32Arg(Args[1], 0, Murim::NumSeasons - 1, Season) ||
        !TryParseInt32Arg(Args[2], 1, ClockConfig.DaysPerSeason, Day) ||
        !TryParseInt32Arg(Args[3], 0, Murim::TicksPerDay - 1, TickOfDay) ||
        !DevSetTime(Year, static_cast<Murim::ESeason>(Season), Day, TickOfDay))
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.SetTime <year> <season 0-3> <day> <tickOfDay>"));
    }
}

void UMurimWorldSubsystem::HandleCmdSetWeather(const TArray<FString>& Args)
{
    int32 Weather = 0;
    if (Args.Num() != 1 || !TryParseInt32Arg(Args[0], 0, Murim::NumWeatherTypes - 1, Weather) ||
        !DevSetWeather(static_cast<Murim::EWeather>(Weather)))
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.SetWeather <0-4> (Snow=4 only in Winter)"));
    }
}

void UMurimWorldSubsystem::HandleCmdSetSurface(const TArray<FString>& Args)
{
    int32 WetPpm = 0;
    int32 SnowPpm = 0;
    if (Args.Num() != 2 || !TryParseInt32Arg(Args[0], 0, Murim::MaxSurfacePpm, WetPpm) ||
        !TryParseInt32Arg(Args[1], 0, Murim::MaxSurfacePpm, SnowPpm))
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.SetSurface <wetPpm 0-1000000> <snowPpm 0-1000000>"));
        return;
    }
    DevSetSurface(WetPpm, SnowPpm);
}

void UMurimWorldSubsystem::HandleCmdClockRate(const TArray<FString>& Args)
{
    int32 Rate = 1;
    if (Args.Num() != 1 || !TryParseInt32Arg(Args[0], 1, 64, Rate) || !DevSetClockRate(Rate))
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.ClockRate <1-64>"));
    }
}

void UMurimWorldSubsystem::HandleCmdDebugHud(const TArray<FString>& Args)
{
    int32 Flag = 0;
    if (Args.Num() != 1 || !TryParseInt32Arg(Args[0], 0, 1, Flag))
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.DebugHud <0|1>"));
        return;
    }
    SetDebugHudEnabled(Flag == 1);
}

void UMurimWorldSubsystem::HandleCmdReloadLook(const TArray<FString>& Args)
{
    if (Args.Num() != 0)
    {
        UE_LOG(LogMurim, Warning, TEXT("Usage: Murim.ReloadLook"));
        return;
    }
    ReloadLook();
}

void UMurimWorldSubsystem::DrawDebugHud(UCanvas* Canvas, APlayerController* PC)
{
    (void)PC;
    if (!bDebugHudEnabled || !Canvas || !Sim.IsValid() || !GEngine || !GEngine->GetSmallFont())
    {
        return;
    }

    const Murim::FCalendarDate Date = Sim->GetDate();
    const Murim::FWeatherSample Weather = Sim->GetWeather();
    const Murim::FSurfaceState Surface = Sim->GetSurface();
    const double FrameMs = FApp::GetDeltaTime() * 1000.0;

    UFont* Font = GEngine->GetSmallFont();
    Canvas->SetDrawColor(FColor::White);
    float Y = 150.0f;
    constexpr float X = 16.0f;
    constexpr float LineStep = 16.0f;

    const FString Lines[] = {
        FString::Printf(TEXT("Seed: %d  Tick: %lld"), Sim->GetSeed(), Sim->GetTick()),
        FString::Printf(TEXT("Date: Year %lld | %s | Day %d | TickOfDay %d (%s)"), Date.Year, SeasonToText(Date.Season),
                        Date.Day, Date.TickOfDay, PhaseToText(Date.Phase)),
        FString::Printf(TEXT("Weather: %s (prev %s, blend %d permille, spell %d/%d)"), WeatherToText(Weather.Current),
                        WeatherToText(Weather.Previous), Weather.BlendPermille, Sim->GetCurrentSpellIndex() + 1,
                        Sim->GetCurrentSpellCount()),
        FString::Printf(TEXT("Surface: Wet %d ppm  Snow %d ppm"), Surface.WetnessPpm, Surface.SnowPpm),
        FString::Printf(TEXT("Frame: %.2f ms"), FrameMs),
    };
    for (const FString& Line : Lines)
    {
        Canvas->DrawText(Font, Line, X, Y);
        Y += LineStep;
    }
    if (DebugRigLineProvider)
    {
        Canvas->DrawText(Font, DebugRigLineProvider(), X, Y);
    }
}
#endif
